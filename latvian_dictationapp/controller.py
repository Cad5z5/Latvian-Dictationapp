"""Glue between audio, engine, text processing, autosave and the UI.

Threads:
  * audio callback  -> Recorder queue -> Segmenter (recorder thread) -> chunk queue
  * transcription worker thread: chunk -> whisper-server -> raw text  (emits Qt signal)
  * GUI thread: applies text processing to the editor text, autosaves, pastes
"""
from __future__ import annotations

import logging
import queue
import re
import threading
import time
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from latvian_dictationapp import APP_NAME, __version__, confidence, config
from latvian_dictationapp.audio import Chunk, Recorder, Segmenter, normalize_pcm16
from latvian_dictationapp.engine import EngineError, WhisperServerEngine
from latvian_dictationapp.journal import Journal, Unfinished
from latvian_dictationapp.textproc import TextProcessor, build_prompt, load_vocabularies

log = logging.getLogger(__name__)


def implausible(raw: str, seconds: float) -> bool:
    """Whisper invents whole sentences from a click or a breath. Nobody says five words in under
    a second: on short chunks, more than ~6 words per second means made-up text."""
    words = len(raw.split())
    return seconds < 2.0 and words >= 4 and words / max(seconds, 0.1) > 6.0


def join_tail(body: str, suffix: str) -> tuple[str, int]:
    """Join dictated text `body` to the text after the insertion point.

    Returns the joined text and the position right after the dictated part (the new cursor).
    Whisper ends every utterance with a full stop; when the text after the cursor continues the
    sentence (a lower-case word or a comma), that full stop is dropped.
    """
    if not suffix:
        return body, len(body)
    nxt = suffix.lstrip(" ")
    b = body
    if nxt[:1].islower() or nxt[:1] in (",", ".", ";", ":", "?", "!", ")"):
        t = b.rstrip(" ")
        if t.endswith(".") and not t.endswith(".."):
            b = t[:-1]
    if not b:
        return nxt, 0
    if b.endswith((" ", "\n")) or nxt.startswith("\n"):
        b = b.rstrip(" ") if nxt.startswith("\n") else b
        return b + nxt, len(b)
    if nxt[:1] in (",", ".", ";", ":", "?", "!", ")", ""):
        return b + nxt, len(b)
    return b + " " + nxt, len(b)


_EDGE_PUNCT = re.compile(r"^[\s.,;:?!]+|[\s.,;:?!]+$")


@dataclass
class _Job:
    session: int
    seq: int
    pcm16: bytes
    final: bool = False


class Controller(QObject):
    engine_state = Signal(str, bool)        # message, ready
    model_missing = Signal()
    recording_changed = Signal(bool)
    text_changed = Signal(str)              # full editor text
    busy_changed = Signal(int)              # chunks waiting for recognition
    level = Signal(float, float, bool, float)  # loudest frame RMS, peak, voice detected, noise (level meter)
    error = Signal(str)
    session_done = Signal(str, bool)        # text added in this session, external (hotkey) session
    marks_added = Signal(list)              # [(start, end, level)] confidence tints in the current text
    correction_offer = Signal(str, str)     # replaced text, dictated replacement ("Remember this?")
    history_changed = Signal()              # recent/saved dictations changed
    _raw_ready = Signal(int, int, str, bool, bool, bool, object)  # session, seq, raw, ok, final, had audio, words
    _partial_ready = Signal(int, int, str)          # session, seq, raw of the chunk still being spoken

    def __init__(self, settings: config.Settings) -> None:
        super().__init__()
        self.settings = settings
        self.engine: WhisperServerEngine | None = None
        self.engine_ready = False
        self._preview_ok = True    # turned off when this PC is too slow for live preview
        self._queued_audio = 0     # chunks with audio waiting for the transcriber
        self._behind_warned = False
        self._engine_thread: threading.Thread | None = None
        self._engine_requests: queue.Queue[bool] = queue.Queue()
        ud = config.user_dir()
        self.journal = Journal(ud / "journal.sqlite3", ud / "recovery", keep_audio=settings.keep_audio_until_done,
                               history_limit=settings.recent_keep, max_days=settings.recent_max_days)
        self.vocab_path = config.user_file("medical_terms_lv.txt")
        self.corr_path = config.user_file("corrections_lv.txt")
        self.cmd_path = config.user_file("voice_commands_lv.json")
        self.templates_path = config.user_file("templates_lv.txt")
        self.reload_text_rules()

        self.text = ""            # whole editor text
        self._prefix = ""         # editor text that is not part of the session text
        self._session_text = ""   # text the processor appends to
        self._session_start = ""  # session text when recording started
        self._suffix = ""         # editor text after the insertion point (dictating mid-text)
        self._replacing = ""      # selected text that the dictation replaces
        self.cursor = 0           # where the editor cursor belongs after the last dictated update
        # set by the window: returns the editor selection (start, end); start == end = plain cursor
        self.selection_provider: Callable[[], tuple[int, int]] | None = None
        self.session_id: int | None = None
        self.external = False     # started by hotkey while another app was focused
        self.recording = False
        self._pending = 0

        self.segmenter = Segmenter(settings.silence_ms, settings.max_chunk_s, on_chunk=self._on_chunk,
                                   on_partial=self._on_partial if settings.live_preview else None,
                                   short_pause_after_s=5.0 if settings.short_pauses else 1e9)
        self._partial: _Job | None = None   # newest unfinished-chunk audio, replaced, never queued
        self._partial_lock = threading.Lock()
        self._done_seq = 0                  # highest chunk whose final text is in the editor
        self._shown = ""                    # editor text including the live preview
        self.recorder = Recorder(self.segmenter, settings.input_device or None,
                                 keep_last=settings.save_last_recording, auto_gain=settings.auto_gain,
                                 noise_filter=settings.noise_filter)
        self._chunk_log: list[str] = []     # chunk lengths and raw text of the last recording
        self._jobs: queue.Queue[_Job | None] = queue.Queue()
        self._worker = threading.Thread(target=self._work, daemon=True, name="transcriber")
        self._worker.start()
        self._raw_ready.connect(self._apply_raw)
        self._partial_ready.connect(self._apply_partial)

        self._autosave = QTimer(self)
        self._autosave.setInterval(2000)
        self._autosave.timeout.connect(self._save)
        self._autosave.start()
        self._dirty = False
        self._level_timer = QTimer(self)
        self._level_timer.setInterval(60)
        self._level_timer.timeout.connect(
            lambda: self.level.emit(*self.segmenter.take_meter()) if self.recording else None)
        self._level_timer.start()

    # ---------------------------------------------------------------- rules
    def reload_text_rules(self) -> None:
        packs = config.vocab_packs()
        files = [self.vocab_path] + [packs[n] for n in self.settings.vocab_packs if n in packs]
        # a pack may ship its own corrections next to it: <pack>.corrections.txt
        pack_corr = [packs[n].with_suffix(".corrections.txt") for n in self.settings.vocab_packs if n in packs]
        self.vocab = load_vocabularies(files)
        self.proc = TextProcessor.from_files(
            self.cmd_path, [self.corr_path] + pack_corr, files, self.templates_path,
            punctuation_mode=self.settings.punctuation_mode, commands_enabled=self.settings.voice_commands,
            numbers_to_digits=self.settings.numbers_to_digits)

    # ---------------------------------------------------------------- engine
    def start_engine(self) -> None:
        self.engine_ready = False
        if self._engine_thread is None:
            # One long-lived thread starts the engine. On Linux the server is tied to the thread that
            # started it (PR_SET_PDEATHSIG fires when that *thread* exits), so a short-lived starter
            # thread got the server killed ~1 s after it was ready.
            self._engine_thread = threading.Thread(target=self._engine_loop, daemon=True, name="engine")
            self._engine_thread.start()
        self._engine_requests.put(True)

    def _engine_loop(self) -> None:
        while self._engine_requests.get():
            try:
                self._start_engine()
            except Exception as e:  # noqa: BLE001 - keep the thread alive for the next start
                log.exception("engine start failed")
                self.engine_state.emit(f"Runas dzinējs nestartēja: {e}", False)

    def _start_engine(self) -> None:
        s = self.settings
        server = config.find_server_binary()
        model = config.find_model(s.model) or config.find_model("q5_0" if s.model == "q8_0" else "q8_0")
        if not server:
            self.engine_state.emit("Nav atrasts whisper-server (whisper.cpp). Pārinstalējiet programmu.", False)
            return
        if not model:
            self.engine_state.emit("Nav atrasts runas modelis (ggml-model-q8_0.bin).", False)
            self.model_missing.emit()
            return
        self.engine_state.emit(f"Ielādē modeli {model.name}…", False)
        try:
            if self.engine:
                self.engine.stop()
            self.engine = WhisperServerEngine(server, model, use_gpu=s.use_gpu, threads=config.auto_threads(s.threads),
                                              gpu_threads=config.auto_threads(s.threads, gpu=True),
                                              beam_size=s.beam_size, log_dir=config.user_dir() / "logs")
            device = self.engine.start()
            self._warm_up()
            self.engine_ready = True
            slow = "" if self._preview_ok else " · lēns dators: teksts parādīsies pēc katras frāzes"
            self.engine_state.emit(f"Gatavs · {device} · {model.name}{slow}", True)
        except (EngineError, OSError) as e:
            log.exception("engine start failed")
            self.engine_state.emit(f"Runas dzinējs nestartēja: {e}", False)

    def _warm_up(self) -> None:
        """One short recognition right after loading: the first request on a GPU is slow (kernels are
        prepared), and its time shows whether this PC is fast enough to show words while speaking."""
        assert self.engine is not None
        if not self.engine.device.startswith("GPU"):
            self._preview_ok = False  # on the CPU a pass takes seconds; no previews, no need to measure
            return
        import numpy as np
        t = np.arange(16000 * 3) / 16000
        pcm = (0.02 * np.sin(2 * np.pi * 200 * t) * 32767).astype("<i2").tobytes()
        try:
            for i in (1, 2):
                t0 = time.monotonic()
                self.engine.transcribe(pcm, "", beam_size=1, fallback=False, timeout=120, restart_on_timeout=False)
                took = time.monotonic() - t0
                log.info("warm-up %d: %.2f s", i, took)
        except EngineError:
            log.warning("warm-up failed", exc_info=True)
            took = 99.0
        # a preview costs one full pass; if that is over 1.5 s here, previews would delay the real text
        self._preview_ok = took < 1.5 and self.engine.device.startswith("GPU")
        if not self._preview_ok:
            log.warning("engine is slow (%.2f s for a short pass): live preview off", took)

    def import_model(self, src: Path) -> Path:
        """Copy a model file chosen by the user into the user's models folder."""
        import shutil
        name = src.name if src.name in config.MODELS.values() else config.MODELS["q8_0"]
        dst_dir = config.user_dir() / "models"
        dst_dir.mkdir(parents=True, exist_ok=True)
        tmp = dst_dir / (name + ".part")
        shutil.copyfile(src, tmp)
        tmp.replace(dst_dir / name)
        return dst_dir / name

    def shutdown(self) -> None:
        if self.recording:
            self.recorder.stop()
        self._jobs.put(None)
        self._engine_requests.put(False)
        if self.session_id is not None:
            self.journal.finish(self.session_id, self.text)
            self.session_id = None
        if self.engine:
            self.engine.stop()
        self.journal.close()

    # ---------------------------------------------------------------- recording
    def toggle(self, external: bool = False, source: str = "") -> None:
        if self.recording:
            self.stop(source)
        else:
            self.start(external, source)

    def start(self, external: bool = False, source: str = "") -> None:
        if self.recording:
            return
        log.info("recording start (%s), device=%r", source or "app", self.settings.input_device or "default")
        self._behind_warned = False
        self.external = external
        self._suffix = self._replacing = ""
        if external:
            # hotkey dictation into another app: a fresh text, shown below the editor content
            self._prefix = self.text + ("\n\n" if self.text.strip() else "")
            self._session_text = ""
        else:
            self._prefix = ""
            sel = self.selection_provider() if self.selection_provider else (len(self.text), len(self.text))
            a, b = sorted(max(0, min(len(self.text), x)) for x in sel)
            # dictate at the cursor; a selection is replaced by what is said
            self._session_text = self.text[:a]
            self._replacing = self.text[a:b]
            self._suffix = self.text[b:]
        self._session_start = self._session_text
        self.proc.reset_history()
        if self.session_id is None:
            self.session_id = self.journal.start_session(self.text)
        try:
            self.recorder.device = self.settings.input_device or None
            self._chunk_log = []
            self.recorder.start()
        except Exception as e:
            log.exception("microphone")
            self.error.emit(f"Neizdevās atvērt mikrofonu: {e}")
            return
        self.recording = True
        self.recording_changed.emit(True)

    def stop(self, source: str = "") -> None:
        if not self.recording:
            return
        log.info("recording stop (%s)", source or "app")
        self.recording = False
        self.recorder.stop()  # flushes the segmenter -> final job
        self.recording_changed.emit(False)

    def _on_partial(self, seq: int, pcm16: bytes) -> None:  # recorder thread
        if not self._preview_ok or not self.engine_ready or not (self.engine and self.engine.device.startswith("GPU")):
            return  # on CPU or a slow GPU a preview would delay the real recognition
        if self.settings.normalize_chunks:
            pcm16 = normalize_pcm16(pcm16)
        with self._partial_lock:
            self._partial = _Job(self.session_id or 0, seq, pcm16)

    def _on_chunk(self, chunk: Chunk) -> None:  # recorder thread
        sid = self.session_id if self.session_id is not None else 0
        if chunk.pcm16:
            log.info("chunk %d: %.1f s", chunk.seq, chunk.seconds)
            self._chunk_log.append(f"chunk {chunk.seq}: {chunk.seconds:.1f} s")
        with self._partial_lock:
            self._partial = None
        if chunk.pcm16 and self.settings.normalize_chunks:
            chunk.pcm16 = normalize_pcm16(chunk.pcm16)
        if chunk.pcm16:
            try:
                self.journal.add_chunk(sid, chunk.seq, chunk.pcm16)
            except OSError:
                log.exception("could not save chunk audio")
        self._pending += 1 if chunk.pcm16 else 0
        self.busy_changed.emit(self._pending)
        if chunk.pcm16:
            with self._partial_lock:
                self._queued_audio += 1
        self._jobs.put(_Job(sid, chunk.seq, chunk.pcm16, chunk.final))

    def _work(self) -> None:  # transcriber thread
        """Recognises finished chunks in order. Previews of the chunk still being spoken run only
        when nothing else waits. If chunks pile up (a slow PC), the waiting ones are recognised in
        fast mode so the text catches up with the speech instead of falling further behind."""
        while True:
            try:
                job = self._jobs.get(timeout=0.05)
            except queue.Empty:
                with self._partial_lock:
                    part, self._partial = self._partial, None
                if part is not None and self._preview_ok and self.engine_ready and self.engine is not None:
                    t0 = time.monotonic()
                    try:
                        raw = self.engine.transcribe(part.pcm16, build_prompt(self.vocab, context=self._session_text),
                                                     beam_size=1, fallback=False, timeout=30,
                                                     restart_on_timeout=False)
                        self._partial_ready.emit(part.session, part.seq, raw)
                    except EngineError:
                        log.debug("preview failed", exc_info=True)
                    took = time.monotonic() - t0
                    if took > 2.5:
                        self._preview_ok = False
                        log.warning("preview took %.1f s for %.1f s of audio: live preview off", took,
                                    len(part.pcm16) / 32000)
                continue
            if job is None:
                return
            if not job.pcm16:
                self._raw_ready.emit(job.session, job.seq, "", True, job.final, False, None)
                continue
            while not self.engine_ready:
                time.sleep(0.2)  # recorded before the model finished loading
            seconds = len(job.pcm16) / 32000
            with self._partial_lock:
                self._queued_audio -= 1
                waiting = self._queued_audio
            fast = waiting >= 1  # the next chunk is already here: catch up
            prompt = build_prompt(self.vocab, context=self._session_text)
            t0 = time.monotonic()
            words: list = []
            try:
                assert self.engine is not None
                if fast:
                    tr = self.engine.transcribe_detailed(job.pcm16, prompt, beam_size=1, fallback=False)
                else:
                    tr = self.engine.transcribe_detailed(job.pcm16, prompt)
                raw, words, ok = tr.text, tr.words, True
                if implausible(raw, seconds):
                    log.info("chunk %d: dropped %d words (too many for %.1f s of audio)",
                             job.seq, len(raw.split()), seconds)
                    raw, words = "", []
            except (EngineError, AssertionError) as e:
                log.exception("transcription failed")
                self.error.emit(f"Atpazīšanas kļūda: {e}")
                raw, ok = "", False
            took = time.monotonic() - t0
            log.info("chunk %d recognised: %.1f s audio in %.1f s%s, %d waiting, %d chars", job.seq, seconds, took,
                     " (fast mode)" if fast else "", waiting, len(raw))
            if took > max(5.0, seconds) or waiting >= 2:
                self._too_slow(took, seconds, waiting)
            self._raw_ready.emit(job.session, job.seq, raw, ok, job.final, True, words)

    def _too_slow(self, took: float, seconds: float, waiting: int) -> None:
        if self._preview_ok:
            self._preview_ok = False
            log.warning("recognition slower than speech: live preview off")
        from latvian_dictationapp.engine import gpu_status
        log.warning("slow: %.1f s for %.1f s of audio, %d chunks waiting; gpu: %s", took, seconds, waiting,
                    gpu_status() or "-")
        if not self._behind_warned:
            self._behind_warned = True
            self.error.emit("Dators atpazīst runu lēnāk, nekā jūs runājat, tāpēc teksts kavējas. Teksts netiks "
                            "zaudēts. Ieteikums: aizveriet citas smagas programmas un runājiet ar īsām pauzēm.")

    def _apply_partial(self, session: int, seq: int, raw: str) -> None:  # GUI thread
        if not self.recording or seq <= self._done_seq or not raw.strip():
            return
        preview = self.proc.preview(raw, self._session_text, capitalize_start=self.settings.capitalize_start)
        self._shown, self.cursor = self._compose(preview)
        self.text_changed.emit(self._shown)

    def _compose(self, body: str) -> tuple[str, int]:
        """Whole editor text for session text `body`, and the cursor position after the dictated part."""
        if body == self._session_start:  # nothing dictated yet: the text stays exactly as it was
            pos = len(self._prefix) + len(body) + len(self._replacing)
            return self._prefix + body + self._replacing + self._suffix, pos
        joined, pos = join_tail(body, self._suffix)
        return self._prefix + joined, len(self._prefix) + pos

    def _apply_raw(self, session: int, seq: int, raw: str, ok: bool, final: bool,
                   had_audio: bool | None = None, words: list | None = None) -> None:  # GUI thread
        if raw is not None and seq < 90000:
            self._done_seq = max(self._done_seq, seq)
        if had_audio if had_audio is not None else (raw or not final):
            self._pending = max(0, self._pending - 1)
            self.busy_changed.emit(self._pending)
        if session and raw is not None:
            self.journal.chunk_done(session, seq, raw, ok)
        if seq < 90000:
            self._chunk_log.append(f"text  {seq}: {raw!r}")
        if raw:
            log.debug("raw: %s", raw)
            old = self._session_text
            self._session_text = self.proc.apply(raw, old, capitalize_start=self.settings.capitalize_start)
            text, self.cursor = self._compose(self._session_text)
            self._set_text(text)
            if words:
                # the newly added part of the session text, from the first changed character
                new = self._session_text
                k = next((i for i, (x, y) in enumerate(zip(old, new)) if x != y), min(len(old), len(new)))
                start = len(self._prefix) + k
                end = min(len(self._prefix) + len(new), self.cursor)
                s = self.settings
                tints = confidence.marks(text, start, end, words, s.confidence_low, s.confidence_bad)
                if tints:
                    self.marks_added.emit(tints)
        elif self._shown and self._shown != self.text:
            self._set_text(self.text)  # a preview of audio that held no words: take it back
        if final and not self.recording:
            added = self._session_text.removeprefix(self._session_start)
            if self._replacing.strip() and added.strip() and not self.external:
                self.correction_offer.emit(_EDGE_PUNCT.sub("", self._replacing), _EDGE_PUNCT.sub("", added))
            self._replacing = ""
            self.session_done.emit(added.strip(), self.external)
            self.external = False

    def _set_text(self, text: str) -> None:
        self.text = text
        self._shown = text
        self._dirty = True
        self.text_changed.emit(text)

    def apply_audio_settings(self) -> None:
        """Settings that the segmenter and recorder read; takes effect from the next recording."""
        s = self.settings
        self.segmenter.silence_frames = max(1, s.silence_ms // 30)
        self.segmenter.on_partial = self._on_partial if s.live_preview else None
        self.segmenter.short_after_frames = int((5.0 if s.short_pauses else 1e9) * 1000 / 30)
        self.recorder.keep_last = s.save_last_recording
        self.recorder.noise_filter = s.noise_filter
        from latvian_dictationapp.audio import AutoGain
        if s.auto_gain and self.recorder.agc is None:
            self.recorder.agc = AutoGain()
        elif not s.auto_gain:
            self.recorder.agc = None

    def save_diagnostics(self, dest: Path) -> Path:
        """A zip with the log files, the last recording and its chunk list, for sending to a helper."""
        import zipfile
        logs = config.user_dir() / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(logs.glob("*.log*")) + sorted(logs.glob("selftest-*.txt"))[-3:] + \
                    sorted(logs.glob("hang-stacks.txt")):
                z.write(f, f"logs/{f.name}")
            wav = logs / "last-recording.wav"
            if self.recorder.save_last(wav):
                z.write(wav, "last-recording.wav")
                wav.unlink(missing_ok=True)
            info = [f"{APP_NAME} {__version__}", f"microphone: {self.recorder.info}",
                    f"lost audio blocks: {self.recorder.overflows}",
                    f"auto gain: x{self.recorder.agc.gain:.1f}" if self.recorder.agc else "auto gain: off",
                    f"engine: {self.engine.device if self.engine else '-'}",
                    (f"settings: live_preview={self.settings.live_preview} short_pauses={self.settings.short_pauses} "
                     f"auto_gain={self.settings.auto_gain} normalize={self.settings.normalize_chunks} "
                     f"threads={self.settings.threads} beam={self.settings.beam_size} model={self.settings.model}"),
                    "", *self._chunk_log]
            z.writestr("last-recording.txt", "\n".join(info))
        return dest

    # ---------------------------------------------------------------- editor
    def user_edited(self, text: str, cursor: int | None = None) -> None:
        """The user typed in the editor (cursor = editor cursor position, if known)."""
        if text == self.text or text == self._shown:
            return
        self.text = text
        self._dirty = True
        if not self.recording or not self.external:
            self._prefix = ""
            if self.recording and cursor is not None and 0 <= cursor <= len(text):
                # typing while dictating: dictation continues where the user is typing
                self._session_text, self._suffix = text[:cursor], text[cursor:]
            else:
                self._session_text, self._suffix = text, ""
            self._replacing = ""
            self._session_start = self._session_text if not self.recording else self._session_start
        if self.session_id is None and text.strip():
            self.session_id = self.journal.start_session(text)

    def clear(self) -> None:
        if self.session_id is not None:
            self.journal.finish(self.session_id, self.text)
            self.session_id = None
            self.history_changed.emit()
        self._prefix = self._session_text = self._session_start = self._suffix = self._replacing = ""
        self.proc.reset_history()
        self.cursor = 0
        self._set_text("")

    def _save(self) -> None:
        if self._dirty and self.session_id is not None:
            self._dirty = False
            self.journal.save_text(self.session_id, self.text)

    # ---------------------------------------------------------------- recovery
    def unfinished(self) -> list[Unfinished]:
        return self.journal.unfinished()

    def recover(self, item: Unfinished) -> None:
        self.session_id = item.id
        self._prefix = self._suffix = self._replacing = ""
        self._session_text = self._session_start = item.text
        self.cursor = len(item.text)
        self._set_text(item.text)
        for i, path in enumerate(item.pending_audio):
            try:
                with wave.open(str(path), "rb") as w:
                    pcm = w.readframes(w.getnframes())
            except (OSError, wave.Error):
                continue
            seq = int(Path(path).stem) if Path(path).stem.isdigit() else 90000 + i
            self._pending += 1
            with self._partial_lock:
                self._queued_audio += 1
            self._jobs.put(_Job(item.id, seq, pcm))
        self.busy_changed.emit(self._pending)

    def discard(self, item: Unfinished) -> None:
        """Recovery declined: keep the text in the recent dictations, drop the audio."""
        self.journal.finish(item.id, item.text)
        self.history_changed.emit()

    # ---------------------------------------------------------------- recent dictations

    def open_item(self, item_id: int) -> bool:
        """Continue a recent or saved dictation. The current text goes to the recent list first.
        A recent one leaves the list while it is open (it returns when finished); a saved one stays saved."""
        item = self.journal.get(item_id)
        if item is None:
            return False
        if self.recording:
            self.stop("open recent")
        self.clear()
        if not item.pinned:
            self.journal.delete_item(item.id)
        self._session_text = self._session_start = item.text
        self.cursor = len(item.text)
        self.session_id = self.journal.start_session(item.text)
        self._set_text(item.text)
        self.history_changed.emit()
        return True

    def apply_history_settings(self) -> None:
        self.journal.history_limit = self.settings.recent_keep
        self.journal.max_days = self.settings.recent_max_days
        self.journal.trim()
        self.history_changed.emit()
