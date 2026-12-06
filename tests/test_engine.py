"""Runs the real whisper.cpp server if one is available.

Set LVDICT_TEST_SERVER=/path/to/whisper-server and LVDICT_TEST_MODEL=/path/to/model.bin
(the tiny random-weight model `models/for-tests-ggml-tiny.bin` from whisper.cpp is enough
to test start-up, the HTTP protocol, CPU fallback and shutdown).
"""
import os
from pathlib import Path

import numpy as np
import pytest

from latvian_dictationapp.engine import EngineError, WhisperServerEngine, _multipart, pcm16_to_wav

SERVER = os.environ.get("LVDICT_TEST_SERVER")
MODEL = os.environ.get("LVDICT_TEST_MODEL")
needs_server = pytest.mark.skipif(not (SERVER and MODEL), reason="LVDICT_TEST_SERVER/MODEL not set")


def test_wav_and_multipart():
    wav = pcm16_to_wav(b"\x00\x00" * 160)
    assert wav[:4] == b"RIFF" and len(wav) == 44 + 320
    body, ctype = _multipart({"prompt": "šķembains lūzums"}, wav)
    assert ctype.startswith("multipart/form-data; boundary=")
    assert "šķembains lūzums".encode() in body and b'filename="chunk.wav"' in body


def test_missing_files_raise(tmp_path):
    with pytest.raises(EngineError):
        WhisperServerEngine(tmp_path / "nope", tmp_path / "m.bin").start()


@needs_server
def test_real_server_roundtrip(tmp_path):
    eng = WhisperServerEngine(Path(SERVER), Path(MODEL), use_gpu=True, threads=2, beam_size=1,
                              log_dir=tmp_path, startup_timeout=60)
    try:
        device = eng.start()
        assert device == "CPU" or device.startswith("GPU")  # CPU fallback when there is no GPU
        assert eng.running
        pcm = (np.sin(np.arange(16000) / 5) * 3000).astype("<i2").tobytes()
        text = eng.transcribe(pcm, prompt="šķembains lūzums")
        assert isinstance(text, str)
        # crash recovery: kill the server, the next request restarts it
        eng.proc.kill()
        eng.proc.wait()
        assert isinstance(eng.transcribe(pcm), str)
        assert eng.running
    finally:
        eng.stop()
    assert not eng.running
    assert (tmp_path / "whisper-server.log").exists()


@needs_server
def test_engine_started_by_controller_stays_alive(tmp_path, monkeypatch):
    # regression: the server was started from a short-lived thread and died with it (PR_SET_PDEATHSIG)
    import time

    from PySide6.QtWidgets import QApplication

    models = tmp_path / "install" / "models"
    models.mkdir(parents=True)
    (models / "ggml-model-q8_0.bin").symlink_to(Path(MODEL).resolve())
    monkeypatch.setenv("LVDICT_HOME", str(tmp_path / "install"))
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("LVDICT_WHISPER_SERVER", str(Path(SERVER).resolve()))
    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller

    app = QApplication.instance() or QApplication([])
    s = config.Settings()
    s.use_gpu, s.beam_size = False, 1
    ctl = Controller(s)
    try:
        ctl.start_engine()
        t0 = time.time()
        while not ctl.engine_ready and time.time() - t0 < 60:
            app.processEvents()
            time.sleep(0.1)
        assert ctl.engine_ready
        time.sleep(2.5)
        assert ctl.engine.running
    finally:
        ctl.shutdown()
