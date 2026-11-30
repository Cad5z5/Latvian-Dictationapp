"""`Latvian-Dictationapp --selftest [audio.wav]`

Loads the model through the same engine the app uses, transcribes a file (or
10 s of synthetic audio), and reports speed plus peak GPU memory and RAM, and
checks them against the project limits (6 GB VRAM, 12 GB RAM).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

import numpy as np

from latvian_dictationapp import config
from latvian_dictationapp.engine import WhisperServerEngine
from latvian_dictationapp.textproc import TextProcessor, build_prompt, load_vocabularies

VRAM_LIMIT_MB = 6 * 1024
RAM_LIMIT_MB = 12 * 1024


def _gpu_used_mb() -> int | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5,
                             creationflags=0x08000000 if sys.platform == "win32" else 0)
        return int(out.stdout.strip().splitlines()[0])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def _rss_mb(pid: int | None) -> float:
    try:
        import psutil
        procs = [psutil.Process()] + ([psutil.Process(pid)] if pid else [])
        return sum(p.memory_info().rss for p in procs) / 2**20
    except Exception:  # noqa: BLE001
        return 0.0


def _load_audio(path: Path | None) -> tuple[bytes, float]:
    if path is None:
        t = np.arange(16000 * 10) / 16000
        sig = 0.05 * np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 0.5 * t) > 0)
        pcm = (sig * 32767).astype("<i2").tobytes()
        return pcm, 10.0
    with wave.open(str(path), "rb") as w:
        if w.getframerate() != 16000 or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise SystemExit("WAV must be 16 kHz mono 16-bit (ffmpeg -i in.mp3 -ar 16000 -ac 1 out.wav)")
        pcm = w.readframes(w.getnframes())
        return pcm, w.getnframes() / 16000


def run(argv: list[str]) -> int:
    s = config.Settings.load()
    quant = s.model
    use_gpu = s.use_gpu
    wav = None
    for a in argv:
        if a in ("--q5", "--q5_0"):
            quant = "q5_0"
        elif a in ("--q8", "--q8_0"):
            quant = "q8_0"
        elif a == "--cpu":
            use_gpu = False
        elif not a.startswith("-"):
            wav = Path(a)
    server, model = config.find_server_binary(), config.find_model(quant)
    if not server or not model:
        print(f"missing: server={server} model={model}")
        return 2
    print(f"server : {server}\nmodel  : {model} ({model.stat().st_size / 2**30:.2f} GiB)")
    pcm, seconds = _load_audio(wav)

    base_vram = _gpu_used_mb()
    peak = {"vram": base_vram or 0, "ram": 0.0}
    stop = threading.Event()
    eng = WhisperServerEngine(server, model, use_gpu=use_gpu, threads=s.threads, beam_size=s.beam_size,
                              log_dir=config.user_dir() / "logs")

    def sample() -> None:
        while not stop.is_set():
            v = _gpu_used_mb()
            if v is not None:
                peak["vram"] = max(peak["vram"], v)
            peak["ram"] = max(peak["ram"], _rss_mb(eng.pid))
            time.sleep(0.2)

    threading.Thread(target=sample, daemon=True).start()
    t0 = time.perf_counter()
    try:
        device = eng.start()
        t_load = time.perf_counter() - t0
        packs = config.vocab_packs()
        vocab_files = [config.user_file("medical_terms_lv.txt")] + [packs[n] for n in s.vocab_packs if n in packs]
        vocab = load_vocabularies(vocab_files)
        prompt = build_prompt(vocab)
        times = []
        raw = ""
        for _ in range(2):  # first run includes warm-up
            t1 = time.perf_counter()
            raw = eng.transcribe(pcm, prompt)
            times.append(time.perf_counter() - t1)
        time.sleep(0.5)
    finally:
        stop.set()
        eng.stop()

    tp = TextProcessor.from_files(config.user_file("voice_commands_lv.json"),
                                  config.user_file("corrections_lv.txt"), vocab_files)
    vram = (peak["vram"] - base_vram) if base_vram is not None else None
    print(f"device : {device}")
    print(f"load   : {t_load:.1f} s")
    print(f"audio  : {seconds:.1f} s   transcribe: {times[0]:.2f} s (cold), {times[1]:.2f} s (warm)"
          f"  -> {seconds / max(times[1], 1e-3):.1f}x real time")
    print(f"raw    : {raw}")
    print(f"text   : {tp.apply(raw)}")
    ok = True
    if vram is not None:
        flag = "OK" if vram < VRAM_LIMIT_MB else "OVER LIMIT"
        ok &= vram < VRAM_LIMIT_MB
        print(f"VRAM   : {vram} MiB used by the engine (peak {peak['vram']} MiB total on GPU) "
              f"limit {VRAM_LIMIT_MB} MiB  [{flag}]")
    else:
        print("VRAM   : nvidia-smi not available, not measured")
    flag = "OK" if peak["ram"] < RAM_LIMIT_MB else "OVER LIMIT"
    ok &= peak["ram"] < RAM_LIMIT_MB
    print(f"RAM    : {peak['ram']:.0f} MiB peak (app + engine)  limit {RAM_LIMIT_MB} MiB  [{flag}]")
    return 0 if ok else 1
