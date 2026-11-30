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
