"""Microphone capture and pause-based chunking.

Audio is captured at 16 kHz mono. The Segmenter cuts the stream into chunks at
natural pauses so text appears while the doctor is still talking, and so each
chunk stays well inside Whisper's 30 s window.
"""
from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
FRAME = 480  # 30 ms


@dataclass
class Chunk:
    seq: int
    pcm16: bytes
    seconds: float
    final: bool = False


class Segmenter:
    """Energy-based voice activity detection with an adaptive noise floor."""

    def __init__(self, silence_ms: int = 700, max_chunk_s: float = 25.0, min_speech_ms: int = 300,
                 preroll_ms: int = 300, on_chunk: Callable[[Chunk], None] | None = None,
                 short_pause_ms: int = 240, short_pause_after_s: float = 5.0,
                 on_partial: Callable[[int, bytes], None] | None = None, partial_every_s: float = 1.0,
                 relative_silence: float = 0.15) -> None:
        self.silence_frames = max(1, silence_ms // 30)
        self.max_frames = int(max_chunk_s * 1000 / 30)
        self.min_speech_frames = max(1, min_speech_ms // 30)
        self.preroll_frames = max(0, preroll_ms // 30)
        # people reading continuously rarely pause for 700 ms: once a chunk is long,
        # a short pause is enough to end it
        self.short_pause_frames = max(1, short_pause_ms // 30)
        self.short_after_frames = int(short_pause_after_s * 1000 / 30)
        self.relative_silence = relative_silence  # 0 = only the absolute noise threshold counts
        self.on_chunk = on_chunk or (lambda c: None)
        # called with (seq of the chunk in progress, its audio so far) for live preview
        self.on_partial = on_partial
        self.partial_frames = max(1, int(partial_every_s * 1000 / 30))
        self._seq = 0  # keeps counting across recordings, so chunk numbers stay unique in a session
        self.reset()

    def reset(self) -> None:
        self._pending = np.zeros(0, dtype=np.float32)
        self._frames: list[np.ndarray] = []
        self._preroll: list[np.ndarray] = []
        self._speech_frames = 0
        self._silence_run = 0
        self._in_speech = False
        self._noise = 0.003
        self._speech_level = 0.0
        self._since_partial = 0
        self.level = 0.0

    def _is_speech(self, rms: float) -> bool:
        # Threshold: 3x the background noise, but never above 0.4x the speaking voice. On a quiet
        # microphone (USB headset with a noise gate, speech rms ~0.02) soft speech frames used to raise
        # the noise floor until the threshold was above the voice itself and 70% of the speech was lost.
        thr = max(0.004, self._noise * 3.0)
        if self._speech_level:
            thr = max(0.004, min(thr, 0.4 * self._speech_level))
        if rms < thr:
            # the noise floor follows quiet frames down quickly, but rises only slowly
            k = 0.05 if rms < self._noise else 0.002
            self._noise = (1 - k) * self._noise + k * rms
            return False
        if self._in_speech and rms < self.relative_silence * self._speech_level:
            # far quieter than the voice: a pause between words, even if the room is noisy
            return False
        # average loudness of speech frames (not the peak: with a peak, quiet consonants such as
        # "s", "f" or "š" counted as pauses and words were cut in half)
        self._speech_level = (0.95 * self._speech_level + 0.05 * rms) if self._speech_level else rms
        return True

    def feed(self, samples: np.ndarray) -> None:
        """samples: float32 mono in [-1, 1] at 16 kHz."""
        data = np.concatenate([self._pending, samples.astype(np.float32, copy=False)])
        n = len(data) // FRAME
        self._pending = data[n * FRAME:]
        for i in range(n):
            frame = data[i * FRAME:(i + 1) * FRAME]
            rms = float(np.sqrt(np.mean(frame * frame)) + 1e-12)
            self.level = rms
            speech = self._is_speech(rms)
            if not self._in_speech:
                self._preroll.append(frame)
                if len(self._preroll) > self.preroll_frames + 1:
                    self._preroll.pop(0)
                if speech:
                    self._in_speech = True
                    self._frames = list(self._preroll)
                    self._preroll = []
                    self._speech_frames = 1
                    self._silence_run = 0
                continue
            self._frames.append(frame)
            if speech:
                self._speech_frames += 1
                self._silence_run = 0
            else:
                self._silence_run += 1
            long_chunk = len(self._frames) >= self.short_after_frames
            if self._silence_run >= self.silence_frames or \
                    (long_chunk and self._silence_run >= self.short_pause_frames):
                self._emit(trim=max(0, self._silence_run - 3))
            elif len(self._frames) >= self.max_frames:
                self._emit_split()
            elif self.on_partial is not None:
                self._since_partial += 1
                if self._since_partial >= self.partial_frames and speech:
                    self._since_partial = 0
                    audio = np.concatenate(self._frames)
                    self.on_partial(self._seq + 1, (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())

    def _emit(self, trim: int = 0, final: bool = False) -> None:
        frames = self._frames[:len(self._frames) - trim] if trim > 0 else self._frames
        if self._speech_frames >= self.min_speech_frames and frames:
            audio = np.concatenate(frames)
            pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
            self._seq += 1
            self.on_chunk(Chunk(self._seq, pcm, len(audio) / SAMPLE_RATE, final))
        self._frames = []
        self._speech_frames = 0
        self._silence_run = 0
        self._since_partial = 0
        self._in_speech = False

    def _emit_split(self) -> None:
        """Chunk too long: cut at the quietest frame in the last 3 s."""
        look = min(len(self._frames) - 1, 100)
        tail = self._frames[-look:]
        energies = [float(np.mean(f * f)) for f in tail]
        cut = len(self._frames) - look + int(np.argmin(energies)) + 1
        rest = self._frames[cut:]
        self._frames = self._frames[:cut]
        self._emit()
        if rest:
            self._in_speech = True
            self._frames = rest
            self._speech_frames = len(rest)

    def flush(self) -> None:
        """Called on Stop: emit whatever speech is buffered."""
        if self._pending.size and self._in_speech:
            self._frames.append(self._pending)
        self._pending = np.zeros(0, dtype=np.float32)
        if self._in_speech:
            self._emit(final=True)
        else:
            self._frames = []
        # always notify the end of the recording
        self.on_chunk(Chunk(self._seq + 1, b"", 0.0, final=True))
        self._seq += 1


class AutoGain:
    """Slow automatic gain for quiet microphones, applied before pause detection.

    Measured on a real quiet USB headset: without it, at half or a quarter of her level most of the
    speech was taken for silence (WER 10% and 60%); with it, the same recording was recognised
    word-perfectly at all three levels. Gain follows the 90th-percentile level of the last ~3 s
    towards `target`, rises slowly (only while there is sound, never on silence, so room noise is not
    pumped up to speech level), falls at once if a sound would clip, and stays between x1 and x`max_gain`."""

    def __init__(self, target: float = 0.05, max_gain: float = 16.0, history_s: float = 3.0,
                 block: int = FRAME * 2, min_level: float = 0.002, rate: float = 0.03) -> None:
        self.target, self.max_gain, self.min_level, self.rate = target, max_gain, min_level, rate
        self._levels = np.zeros(max(1, int(history_s * SAMPLE_RATE / block)), np.float32)
        self._i = 0
        self.gain = 1.0

    def reset(self) -> None:
        self._levels[:] = 0
        self._i = 0  # the gain itself is kept: the same microphone is used next time

    def process(self, x: np.ndarray) -> np.ndarray:
        if not len(x):
            return x
        self._levels[self._i % len(self._levels)] = float(np.sqrt(np.mean(x * x)))
        self._i += 1
        p90 = float(np.partition(self._levels, int(0.9 * (len(self._levels) - 1)))[int(0.9 * (len(self._levels) - 1))])
        if p90 >= self.min_level:
            want = min(self.max_gain, max(1.0, self.target / p90))
            if want > self.gain:
                self.gain += self.rate * (want - self.gain)
            elif want < self.gain:
                self.gain += 4 * self.rate * (want - self.gain)
        peak = float(np.max(np.abs(x)))
        if peak * self.gain > 0.95:
            self.gain = max(1.0, 0.95 / peak)
        return x if self.gain == 1.0 else x * self.gain


def normalize_pcm16(pcm16: bytes, target_rms: float = 0.1, peak: float = 0.95) -> bytes:
    """Brings a chunk to about -20 dBFS (rms 0.1) for the speech engine, limited so no peak clips.
    Costs ~1 ms per minute of audio; makes recognition independent of the microphone level."""
    a = np.frombuffer(pcm16, dtype="<i2").astype(np.float32) / 32768
    if not len(a):
        return pcm16
    rms = float(np.sqrt(np.mean(a * a)))
    top = float(np.max(np.abs(a)))
    if rms < 1e-5 or top < 1e-5:
        return pcm16
    g = min(target_rms / rms, peak / top, 64.0)
    return (np.clip(a * g, -1, 1) * 32767).astype("<i2").tobytes()


class Recorder:
    """Wraps a sounddevice input stream; audio is handed to the Segmenter on a worker thread.

    It also counts lost audio blocks (input overflows) and, if `keep_last` is set, keeps the
    whole recording in memory so it can be saved for diagnostics (see `save_last`)."""

    def __init__(self, segmenter: Segmenter, device: str | int | None = None, keep_last: bool = True,
                 auto_gain: bool = True) -> None:
        self.segmenter = segmenter
        self.agc = AutoGain() if auto_gain else None
        self.device = device or None
        self.keep_last = keep_last
        self._q: queue.Queue[np.ndarray | None] = queue.Queue()
        self._stream = None
        self._thread: threading.Thread | None = None
        self._blocks: list[np.ndarray] = []
        self.last_audio: np.ndarray | None = None
        self.overflows = 0
        self.info = ""

    @staticmethod
    def input_devices() -> list[str]:
        import sounddevice as sd
        out = []
        for d in sd.query_devices():
            if d.get("max_input_channels", 0) > 0 and d["name"] not in out:
                out.append(d["name"])
        return out

    def start(self) -> None:
        import sounddevice as sd
        self.segmenter.reset()
        if self.agc:
            self.agc.reset()
        self._q = queue.Queue()
        self._blocks = []
        self.overflows = 0
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

        def cb(indata, frames, t, status):
            if status:
                if status.input_overflow:
                    self.overflows += 1
                log.debug("audio status: %s", status)
            self._q.put(indata[:, 0].copy())

        # "high" latency gives the sound driver a bigger buffer, so audio is not lost when the
        # speech engine keeps the processor busy
        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                                      blocksize=FRAME * 2, device=self.device, callback=cb, latency="high")
        try:
            dev = sd.query_devices(self._stream.device)
            api = sd.query_hostapis(dev["hostapi"])["name"]
            self.info = (f"{dev['name']} [{api}], native {dev['default_samplerate']:.0f} Hz, "
                         f"latency {self._stream.latency * 1000:.0f} ms")
        except Exception:  # noqa: BLE001
            self.info = str(self.device or "default")
        log.info("microphone: %s", self.info)
        self._stream.start()

    def _run(self) -> None:
        while True:
            item = self._q.get()
            if item is None:
                break
            if self.keep_last:
                self._blocks.append(item)  # the raw microphone sound, for diagnostics
            self.segmenter.feed(self.agc.process(item) if self.agc else item)
        self.segmenter.flush()

    def stop(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        self._q.put(None)
        if self._thread:
            self._thread.join(5)
            self._thread = None
        if self._blocks:
            self.last_audio = np.concatenate(self._blocks)
            self._blocks = []
        n = 0 if self.last_audio is None else len(self.last_audio)
        a = self.last_audio if self.last_audio is not None else np.zeros(1, np.float32)
        log.info("recording: %.1f s, peak %.3f, rms %.4f, auto gain x%.1f, lost blocks (overflow) %d",
                 n / SAMPLE_RATE, float(np.max(np.abs(a))), float(np.sqrt(np.mean(a * a))),
                 self.agc.gain if self.agc else 1.0, self.overflows)
        if self.overflows:
            log.warning("audio was lost %d times during recording (processor too busy?)", self.overflows)

    def save_last(self, path) -> bool:
        """Writes the last recording as a 16 kHz mono WAV file. False if there is none."""
        if self.last_audio is None or not len(self.last_audio):
            return False
        import wave
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes((np.clip(self.last_audio, -1, 1) * 32767).astype("<i2").tobytes())
        return True

    @property
    def active(self) -> bool:
        return self._stream is not None
