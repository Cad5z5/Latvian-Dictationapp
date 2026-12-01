"""Starts the real window offscreen with a fake engine and pushes text through it."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")


def test_window_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path))
    from PySide6.QtWidgets import QApplication

    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller
    from latvian_dictationapp.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    s = config.Settings()
    s.hotkey = "<f24>"
    ctl = Controller(s)
    win = MainWindow(ctl)
    win.show()
    # simulate recognized chunks arriving from the engine thread
    ctl.session_id = ctl.journal.start_session("")
    ctl._apply_raw(ctl.session_id, 1, "plaušu lauki bez svaigām infiltratīvām izmaiņām punkts", True, False)
    ctl._apply_raw(ctl.session_id, 2, "sirds ēna normas robežās punkts", True, False)
    app.processEvents()
    assert win.editor.toPlainText() == ("Plaušu lauki bez svaigām infiltratīvām izmaiņām. "
                                        "Sirds ēna normas robežās.")
    # user edits are kept and dictation continues after them
    win.editor.setPlainText(win.editor.toPlainText() + " Secinājums")
    ctl._apply_raw(ctl.session_id, 3, "kols norma", True, False)
    app.processEvents()
    assert win.editor.toPlainText().endswith("Secinājums: norma")
    ctl._save()
    assert ctl.journal.unfinished()[0].text.endswith("Secinājums: norma")
    win.new_dictation()
    assert win.editor.toPlainText() == ""
    assert ctl.journal.history()[0][1].endswith("Secinājums: norma")
    win.quit()


def test_selftest_dialog_quick_run(tmp_path, monkeypatch):
    """Runs the in-app system check against a real whisper-server if one is configured."""
    server, model = os.environ.get("LVDICT_TEST_SERVER"), os.environ.get("LVDICT_TEST_MODEL")
    if not (server and model):
        pytest.skip("LVDICT_TEST_SERVER/MODEL not set")
    import shutil
    import time

    home = tmp_path / "home"
    (home / "models").mkdir(parents=True)
    shutil.copy(model, home / "models" / "ggml-model-q8_0.bin")
    monkeypatch.setenv("LVDICT_HOME", str(home))
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("LVDICT_WHISPER_SERVER", server)
    from PySide6.QtWidgets import QApplication

    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller
    from latvian_dictationapp.ui.dialogs import SelfTestDialog

    app = QApplication.instance() or QApplication([])
    ctl = Controller(config.Settings())
    d = SelfTestDialog(ctl)
    d._start(voice=False)
    deadline = time.time() + 60
    while d._running and time.time() < deadline:
        app.processEvents()
        time.sleep(0.05)
    report = d.out.toPlainText()
    assert "RESULT : PASS" in report, report
    assert d.copy_btn.isEnabled()
    d._copy()
    assert QApplication.clipboard().text() == report or QApplication.platformName() == "offscreen"
    ctl.shutdown()


def test_vocabulary_dialog_saves_templates(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path))
    from PySide6.QtWidgets import QApplication

    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller
    from latvian_dictationapp.ui.dialogs import VocabularyDialog

    app = QApplication.instance() or QApplication([])  # noqa: F841
    ctl = Controller(config.Settings())
    d = VocabularyDialog(ctl.vocab_path, ctl.corr_path, ctl.cmd_path, ctl.templates_path)
    d.tpl.setPlainText("## veidne tests\nTesta teksts.\n")
    d._save()
    ctl.reload_text_rules()
    assert ctl.proc.apply("veidne tests") == "Testa teksts."
    ctl.shutdown()


def test_import_model_makes_it_findable(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("LVDICT_HOME", str(tmp_path / "install"))
    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller

    src = tmp_path / "dl" / "ggml-model-q8_0.bin"
    src.parent.mkdir()
    src.write_bytes(b"x" * 1024)
    assert config.find_model("q8_0") is None
    ctl = Controller(config.Settings())
    dst = ctl.import_model(src)
    assert config.find_model("q8_0") == dst
    ctl.shutdown()


def test_live_preview_is_replaced_by_final_text(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("LVDICT_HOME", str(tmp_path / "install"))
    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller

    ctl = Controller(config.Settings())
    shown = []
    ctl.text_changed.connect(shown.append)
    ctl.recording = True  # as if the microphone were on
    ctl._apply_partial(0, 1, "Deguna starpsiena bez")
    assert shown[-1] == "Deguna starpsiena bez"
    assert ctl.text == ""                      # not committed yet
    ctl.user_edited(shown[-1])                 # the editor echoing the preview is not a user edit
    assert ctl.text == ""
    ctl._apply_raw(0, 1, "Deguna starpsiena bez būtiskas deviācijas.", True, False)
    assert ctl.text == shown[-1] == "Deguna starpsiena bez būtiskas deviācijas."
    ctl._apply_partial(0, 1, "stale preview of an old chunk")
    assert shown[-1] == "Deguna starpsiena bez būtiskas deviācijas."
    ctl.recording = False
    ctl.shutdown()


def test_settings_and_diagnostics_zip(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    import zipfile

    import numpy as np
    from PySide6.QtWidgets import QApplication

    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller
    from latvian_dictationapp.ui.dialogs import SettingsDialog

    app = QApplication.instance() or QApplication([])  # noqa: F841
    s = config.Settings()
    ctl = Controller(s)
    d = SettingsDialog(s, ["Mic"])
    d.preview.setChecked(False)
    d.short.setChecked(False)
    d.apply()
    ctl.apply_audio_settings()
    assert ctl.segmenter.on_partial is None and ctl.segmenter.short_after_frames > 10**6
    assert config.Settings.load().short_pauses is False

    ctl.recorder.last_audio = np.zeros(16000, np.float32)
    ctl._chunk_log = ["chunk 1: 1.0 s", "text  1: 'x'"]
    out = ctl.save_diagnostics(tmp_path / "diag.zip")
    names = zipfile.ZipFile(out).namelist()
    assert "last-recording.wav" in names and "last-recording.txt" in names
    assert any(n.startswith("logs/") for n in names) or not list((config.user_dir() / "logs").glob("*"))
    ctl.shutdown()


def test_gpu_leaves_cpu_for_audio():
    from latvian_dictationapp import config
    assert config.auto_threads(0, gpu=True) <= max(1, (__import__("os").cpu_count() or 4) // 2)
    assert config.auto_threads(3, gpu=True) == 3
