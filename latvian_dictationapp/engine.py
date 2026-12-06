"""Speech engine: runs whisper.cpp's `whisper-server` as a private child process.

Why a child process instead of Python bindings:
  * the official prebuilt Windows CUDA release can be used as-is (no compiling)
  * a GPU driver crash cannot take the app (and the unsaved dictation) down with it
  * GPU -> CPU fallback is just a restart with `--no-gpu`
The server listens on 127.0.0.1 only, on a random free port. Nothing leaves the PC.
"""
from __future__ import annotations

import io
import json
import logging
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import wave
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000


class EngineError(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    # (word, probability 0..1) as the model produced them; empty if the server sent no token data
    words: list[tuple[str, float]] = field(default_factory=list)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pcm16_to_wav(pcm: bytes, rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def _multipart(fields: dict[str, str], file_bytes: bytes) -> tuple[bytes, str]:
    boundary = "----lvdict" + uuid.uuid4().hex
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode())
        out.write(str(v).encode("utf-8"))
        out.write(b"\r\n")
    out.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"chunk.wav\"\r\n"
              "Content-Type: audio/wav\r\n\r\n".encode())
    out.write(file_bytes)
    out.write(f"\r\n--{boundary}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={boundary}"


# ------------------------------------------------------------------ child process hygiene
class _WinJob:
    """Windows job object with KILL_ON_JOB_CLOSE: if the app dies, the server dies too
    (otherwise an orphaned server would keep holding ~2.5 GB of VRAM)."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._k32 = k32
        self.handle = k32.CreateJobObjectW(None, None)

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class EXT(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        info = EXT()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info))

    def add(self, proc: subprocess.Popen) -> None:
        self._k32.AssignProcessToJobObject(self.handle, int(proc._handle))


def _linux_pdeathsig() -> None:  # runs in the child before exec
    # Fires when the *thread* that started the child exits, not only the process:
    # start the engine from a thread that lives as long as the app (see Controller.start_engine).
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------------ engine
class WhisperServerEngine:
    def __init__(self, server_bin: Path, model_path: Path, *, use_gpu: bool = True, threads: int = 4,
                 gpu_threads: int | None = None, language: str = "lv", beam_size: int = 5, log_dir: Path | None = None,
                 startup_timeout: float = 180.0, extra_args: list[str] | None = None) -> None:
        self.server_bin = Path(server_bin)
        self.model_path = Path(model_path)
        self.want_gpu = use_gpu
        self.threads = threads                     # CPU threads when running on the CPU
        self.gpu_threads = gpu_threads or threads  # fewer are needed when the GPU does the work
        self.language = language
        self.beam_size = beam_size
        self.log_dir = log_dir
        self.startup_timeout = startup_timeout
        self.extra_args = extra_args or []
        self.proc: subprocess.Popen | None = None
        self.port = 0
        self.device = "?"          # "GPU (NVIDIA GeForce GTX 1660 Ti)" / "CPU"
        self.last_seconds = 0.0    # how long the last successful request took
        self.gpu_name = ""
        self._log_tail: deque[str] = deque(maxlen=400)
        self._lock = threading.Lock()
        self._job = None
        if sys.platform == "win32":
            try:
                self._job = _WinJob()
            except Exception:
                log.exception("could not create job object")

    # ---------------------------------------------------------------- lifecycle
    def start(self) -> str:
        """Start the server, falling back to CPU if the GPU start fails. Returns device text."""
        if not self.server_bin.exists():
            raise EngineError(f"whisper-server not found: {self.server_bin}")
        if not self.model_path.exists():
            raise EngineError(f"model not found: {self.model_path}")
        if self.want_gpu:
            try:
                self._start(gpu=True)
                return self.device
            except EngineError as e:
                log.warning("GPU start failed (%s); falling back to CPU", e)
                self.stop()
        self._start(gpu=False)
        return self.device

    def _start(self, gpu: bool) -> None:
        self.port = _free_port()
        cmd = [str(self.server_bin), "-m", str(self.model_path), "--host", "127.0.0.1",
               "--port", str(self.port), "-l", self.language,
               "-t", str(self.gpu_threads if gpu else self.threads),
               "-bs", str(self.beam_size), "-nt", *self.extra_args]
        if not gpu:
            cmd.append("-ng")
        log.info("starting engine: %s", " ".join(cmd))
        kw: dict = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                        cwd=str(self.server_bin.parent))
        if sys.platform == "win32":
            # CREATE_NO_WINDOW. Normal priority: at below-normal, other busy programs (a DICOM
            # viewer, Word) starved the engine and recognition fell minutes behind the speech.
            kw["creationflags"] = 0x08000000
        else:
            kw["preexec_fn"] = _linux_pdeathsig
        self._log_tail.clear()
        proc = self.proc = subprocess.Popen(cmd, **kw)
        if self._job:
            try:
                self._job.add(proc)
            except Exception:
                log.exception("could not add server to job object")
        threading.Thread(target=self._pump, args=(proc,), daemon=True).start()

        deadline = time.monotonic() + self.startup_timeout
        while time.monotonic() < deadline:
            if self.proc is not proc:
                raise EngineError("engine was stopped while starting")
            if proc.poll() is not None:
                raise EngineError(f"server exited with code {proc.returncode}: {self.last_log(8)}")
            if self._healthy():
                break
            time.sleep(0.25)
        else:
            raise EngineError("server did not become ready in time")

        time.sleep(0.3)  # let the log pump catch up
        text = "\n".join(self._log_tail)
        m = re.search(r"whisper_backend_init_gpu: using (\S+) backend", text)
        on_gpu = gpu and bool(m) and "failed to initialize" not in text
        dev = re.search(r"Device \d+: ([^,\n]+)", text)
        self.gpu_name = dev.group(1).strip() if dev else (m.group(1) if m else "")
        if gpu and not on_gpu:
            raise EngineError("server started but no GPU backend was used")
        self.device = f"GPU ({self.gpu_name})" if on_gpu and self.gpu_name else ("GPU" if on_gpu else "CPU")
        log.info("engine ready on port %s, device %s, threads %s", self.port, self.device,
                 self.gpu_threads if on_gpu else self.threads)
        if on_gpu:
            log.info("gpu: %s", gpu_status())

    def _pump(self, proc: subprocess.Popen) -> None:
        logf = None
        if self.log_dir:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            logf = open(self.log_dir / "whisper-server.log", "a", encoding="utf-8", errors="replace")  # noqa: SIM115
        try:
            assert proc.stdout is not None
            for raw in proc.stdout:
                line = raw.decode("utf-8", errors="replace").rstrip()
                self._log_tail.append(line)
                if logf:
                    logf.write(line + "\n")
                    logf.flush()
        finally:
            if logf:
                logf.close()

    def last_log(self, n: int = 20) -> str:
        return "\n".join(list(self._log_tail)[-n:])

    def _healthy(self) -> bool:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=1) as r:
                return r.status == 200 and b"ok" in r.read()
        except (urllib.error.URLError, OSError, ValueError):
            return False

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    @property
    def pid(self) -> int | None:
        return self.proc.pid if self.proc else None

    def stop(self) -> None:
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()

    # ---------------------------------------------------------------- inference
    def transcribe(self, pcm16: bytes, prompt: str = "", timeout: float | None = None, **kw) -> str:
        return self.transcribe_detailed(pcm16, prompt, timeout, **kw).text

    def transcribe_detailed(self, pcm16: bytes, prompt: str = "", timeout: float | None = None, *,
                            beam_size: int | None = None, fallback: bool = True,
                            restart_on_timeout: bool = True) -> Transcript:
        """Recognise 16 kHz mono PCM: text plus per-word probabilities (confidence highlighting).
        `beam_size=1, fallback=False` is the fast mode (one pass, no retries at higher temperatures).
        The timeout grows with the audio length. If the engine does not answer in time it is stuck:
        it is restarted and the audio is tried once more in fast mode."""
        seconds = len(pcm16) / 32000
        if timeout is None:
            timeout = max(45.0, 6.0 * seconds)
        beam = self.beam_size if beam_size is None else beam_size
        with self._lock:
            for attempt in (1, 2):
                if not self.running:
                    log.warning("engine not running, restarting")
                    self.start()
                t0 = time.monotonic()
                try:
                    text = self._request(pcm16, prompt, timeout, beam, fallback)
                    self.last_seconds = time.monotonic() - t0
                    return text
                except TimeoutError as e:
                    log.warning("engine did not answer in %.0f s (%.1f s of audio, beam %d)", timeout, seconds, beam)
                    if attempt == 2 or not restart_on_timeout:
                        raise EngineError(f"engine too slow (no answer in {timeout:.0f} s)") from e
                    log.warning("restarting the stuck engine; last log:\n%s", self.last_log(8))
                    self.stop()
                    beam, fallback = 1, False
                except (urllib.error.URLError, OSError, ConnectionError) as e:
                    if isinstance(getattr(e, "reason", None), TimeoutError):
                        log.warning("engine did not answer in %.0f s", timeout)
                        if attempt == 2 or not restart_on_timeout:
                            raise EngineError(f"engine too slow (no answer in {timeout:.0f} s)") from e
                        self.stop()
                        beam, fallback = 1, False
                        continue
                    if attempt == 2 or self.running:
                        raise EngineError(f"transcription failed: {e}") from e
                    log.warning("engine crashed during request; restarting: %s", self.last_log(8))
            raise EngineError("unreachable")

    def _request(self, pcm16: bytes, prompt: str, timeout: float, beam: int, fallback: bool) -> Transcript:
        # verbose_json = the same text as "json" plus every token with its probability.
        # no_language_probabilities: without it the server runs an extra language-detection pass
        # (a second encoder run) for every request.
        fields = {"language": self.language, "response_format": "verbose_json", "no_language_probabilities": "true",
                  "temperature": "0.0", "temperature_inc": "0.2" if fallback else "0.0", "no_timestamps": "true",
                  "beam_size": str(beam)}
        if prompt:
            fields["prompt"] = prompt
        body, ctype = _multipart(fields, pcm16_to_wav(pcm16))
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/inference", data=body,
                                     headers={"Content-Type": ctype}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        return parse_response(data)


def parse_response(data: dict) -> Transcript:
    if "error" in data:
        raise EngineError(str(data["error"]))
    from latvian_dictationapp.confidence import words_from_response
    try:
        words = words_from_response(data)
    except (TypeError, AttributeError, ValueError):
        log.warning("could not read token probabilities", exc_info=True)
        words = []
    return Transcript(str(data.get("text", "")).strip(), words)


def gpu_status() -> str:
    """One line from nvidia-smi (memory used/total, load) for the log, or "" without NVIDIA tools."""
    import shutil
    exe = shutil.which("nvidia-smi")
    if not exe:
        return ""
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu",
                              "--format=csv,noheader"], capture_output=True, text=True, timeout=5, check=False,
                             creationflags=0x08000000 if sys.platform == "win32" else 0)
        return out.stdout.strip().splitlines()[0]
    except (OSError, IndexError, subprocess.SubprocessError):
        return ""
