"""The doctor's PC: recognition slower than speech must never stall the text."""
import time

import pytest

from latvian_dictationapp.engine import EngineError, Transcript, WhisperServerEngine


class SlowEngine:
    """Stands in for whisper-server: full mode takes `slow` seconds, fast mode `fast`."""

    device = "GPU (test)"
    running = True

    def __init__(self, slow=0.4, fast=0.05):
        self.slow, self.fast, self.calls = slow, fast, []

    def transcribe(self, pcm16, prompt="", timeout=None, *, beam_size=None, fallback=True, restart_on_timeout=True):
        fast = beam_size == 1 and not fallback
        self.calls.append("fast" if fast else "full")
        time.sleep(self.fast if fast else self.slow)
        return f"vārds{len(self.calls)}"

    def transcribe_detailed(self, *a, **kw):
        return Transcript(self.transcribe(*a, **kw))

    def stop(self):
        pass


def _wait(app, cond, limit=10.0):
    end = time.monotonic() + limit
    while time.monotonic() < end and not cond():
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()


def test_backlog_is_caught_up_in_fast_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    from PySide6.QtWidgets import QApplication

    from latvian_dictationapp import config
    from latvian_dictationapp.audio import Chunk
    from latvian_dictationapp.controller import Controller

    app = QApplication.instance() or QApplication([])
    ctl = Controller(config.Settings())
    eng = SlowEngine()
    ctl.engine, ctl.engine_ready = eng, True
    errors = []
    ctl.error.connect(errors.append)
    ctl.recording = True
    pcm = b"\0\0" * 16000 * 3
    for i in range(1, 6):  # five phrases arrive while the first is still being recognised
        ctl._on_chunk(Chunk(i, pcm, 3.0))
    ctl._on_chunk(Chunk(6, b"", 0.0, final=True))
    _wait(app, lambda: ctl._pending == 0 and len(eng.calls) >= 5)
    assert eng.calls[0] == "full"
    assert eng.calls[1:4] == ["fast"] * 3      # waiting chunks are caught up quickly
    assert eng.calls[4] == "full"              # nothing waits behind the last one
    assert all(f"vārds{n}".capitalize() in ctl.text or f"vārds{n}" in ctl.text for n in range(1, 6)), ctl.text
    assert ctl._pending == 0                   # "Apstrādā…" goes away
    assert not ctl._preview_ok and errors     # live preview turned off, user told why
    ctl.recording = False
    ctl.shutdown()


def test_empty_final_chunk_clears_busy(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    from PySide6.QtWidgets import QApplication

    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller

    QApplication.instance() or QApplication([])
    ctl = Controller(config.Settings())
    ctl._pending = 1
    ctl._apply_raw(0, 1, "", True, True, True)   # last chunk held no words
    assert ctl._pending == 0
    ctl.shutdown()


def test_stuck_engine_is_restarted_and_retried_fast(tmp_path):
    eng = WhisperServerEngine(tmp_path / "server", tmp_path / "model")
    calls, events = [], []
    eng.proc = type("P", (), {"poll": lambda self: None, "pid": 1})()

    def request(pcm16, prompt, timeout, beam, fallback):
        calls.append((beam, fallback))
        if len(calls) == 1:
            raise TimeoutError("timed out")
        return Transcript("teksts")

    eng._request = request
    eng.stop = lambda: (events.append("stop"), setattr(eng, "proc", None))
    eng.start = lambda: (events.append("start"),
                         setattr(eng, "proc", type("P", (), {"poll": lambda self: None, "pid": 2})()))
    assert eng.transcribe(b"\0\0" * 16000) == "teksts"
    assert events == ["stop", "start"]
    assert calls == [(5, True), (1, False)]

    calls.clear()
    eng._request = lambda *a: (_ for _ in ()).throw(TimeoutError("timed out"))
    with pytest.raises(EngineError):
        eng.transcribe(b"\0\0" * 16000, restart_on_timeout=False)
