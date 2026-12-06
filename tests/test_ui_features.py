"""Window-level tests for the usability features, offscreen with no microphone or engine."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")


@pytest.fixture
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(tmp_path, monkeypatch, app):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("LVDICT_HOME", str(tmp_path / "install"))
    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller
    from latvian_dictationapp.ui.main_window import MainWindow
    s = config.Settings()
    s.hotkey = "<f24>"
    ctl = Controller(s)
    ctl.recorder.start = lambda: None
    ctl.recorder.stop = lambda: None
    w = MainWindow(ctl)
    w.show()
    yield w
    w.quit()


def test_editor_minimal_updates_keep_tints(app):
    from latvian_dictationapp.ui.editor import DictationEditor
    ed = DictationEditor()
    ed.apply_text("Cista kreisajā nierē.", 21)
    ed.add_marks([(0, 5, 2)])
    ed.apply_text("Cista kreisajā nierē. Sirds normāla.", 36)
    assert ed.marks() == [(0, 5, 2)]
    assert ed.textCursor().position() == 36
    ed.apply_text("Jā. Cista kreisajā nierē. Sirds normāla.", 3)   # text added in front: tint moves along
    assert ed.marks() == [(4, 9, 2)]
    ed.set_marks_visible(False)
    assert ed.extraSelections() == []
    ed.set_marks_visible(True)
    assert len(ed.extraSelections()) == 1


def test_editing_a_tinted_word_removes_the_tint(app):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextCursor
    from PySide6.QtTest import QTest

    from latvian_dictationapp.ui.editor import DictationEditor
    ed = DictationEditor()
    ed.apply_text("Cista nierē.")
    ed.add_marks([(0, 5, 1), (6, 11, 2)])
    c = ed.textCursor()
    c.setPosition(11)
    ed.setTextCursor(c)
    QTest.keyClick(ed, Qt.Key_Backspace)
    assert ed.marks() == [(0, 5, 1)]
    c.setPosition(0)
    c.setPosition(5, QTextCursor.KeepAnchor)
    ed.setTextCursor(c)
    QTest.keyClicks(ed, "Ciste")
    assert ed.marks() == []


def test_typing_over_a_selection_reports_the_replacement(app):
    from PySide6.QtGui import QTextCursor
    from PySide6.QtTest import QTest

    from latvian_dictationapp.ui.editor import DictationEditor
    ed = DictationEditor()
    got = []
    ed.replaced_by_typing.connect(lambda a, b: got.append((a, b)))
    ed.apply_text("Abi sveno dobumi.")
    c = ed.textCursor()
    c.setPosition(4)
    c.setPosition(9, QTextCursor.KeepAnchor)
    ed.setTextCursor(c)
    QTest.keyClicks(ed, "sfeno")
    ed._finish_typing()   # what the 1.5 s pause or moving away does
    assert ed.toPlainText() == "Abi sfeno dobumi."
    assert got == [("sveno", "sfeno")]


def test_remember_bar_saves_a_correction(win):
    from latvian_dictationapp.textproc import load_corrections
    win._offer_remember("sveno", "sfeno")
    assert win.remember.isVisible() and win.remember.corr_btn.isVisible()
    win.remember.corr_btn.click()
    assert not win.remember.isVisible()
    assert ("sveno", "sfeno") in load_corrections(win.ctl.corr_path)
    assert win.ctl.proc.apply("abi sveno dobumi") .lower().startswith("abi sfeno")
    win._offer_remember("kreisā", "labā")     # change of meaning: no question
    assert not win.remember.isVisible()


def test_dictating_into_a_selection_in_the_window(win, app):
    from PySide6.QtGui import QTextCursor
    win.editor.setPlainText("Plaušu lauki bez izmaiņām.")
    c = win.editor.textCursor()
    c.setPosition(7)
    c.setPosition(12, QTextCursor.KeepAnchor)
    win.editor.setTextCursor(c)
    win.ctl.start(source="test")
    win.ctl._apply_raw(win.ctl.session_id, 1, "lauka laukumi.", True, False, True,
                       [("lauka", 0.9), ("laukumi", 0.1)])
    win.ctl.stop("test")
    win.ctl._apply_raw(win.ctl.session_id, 2, "", True, True, None)
    app.processEvents()
    assert win.editor.toPlainText() == "Plaušu lauka laukumi bez izmaiņām."
    assert [(win.editor.toPlainText()[s:e], lv) for s, e, lv in win.editor.marks()] == [("laukumi", 2)]
    assert win.editor.textCursor().position() == len("Plaušu lauka laukumi")


def test_level_meter_zones(app):
    from latvian_dictationapp.ui.widgets import LevelMeter
    m = LevelMeter()
    warned = []
    m.too_quiet.connect(lambda: warned.append(1))
    m.set_level(0.1, 0.4, True)
    assert m.zone == "good"
    for _ in range(60):
        m.set_level(0.005, 0.02, True)
    assert m.zone == "quiet" and warned == [1]
    m.set_level(0.3, 1.0, True)
    assert m.zone == "loud"
    m.reset()
    noisy, texts = [], []
    m.too_noisy.connect(lambda: noisy.append(1))
    m.quality.connect(texts.append)
    for _ in range(60):
        m.set_level(0.1, 0.3, True, 0.02)     # good voice, loud background (-34 dBFS)
    assert noisy == [1] and texts[-1] == "Mikrofons: trokšņains fons"
    m.reset()
    assert m.zone == "idle" and m.value == 0


def test_view_switches_are_saved(win):
    from latvian_dictationapp import config
    win.view_meter.setChecked(False)
    win.view_marks.setChecked(False)
    win.view_recent.setChecked(True)
    s = config.Settings.load()
    assert (s.show_level_meter, s.confidence_highlight, s.show_recent_panel) == (False, False, True)
    assert not win.meter.isVisibleTo(win) and win.recent.isVisibleTo(win) and win.recent_btn.isChecked()


def test_recent_panel_open_save_delete(win, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    ctl = win.ctl
    for t in ("Pirmais.", "Otrais."):
        ctl.user_edited(t)
        win.new_dictation()
    assert win.recent.recent.count() == 2
    win.editor.setPlainText("Pašreizējais.")
    first = ctl.journal.items(pinned=False)[1]
    win._open_recent(first.id)
    assert win.editor.toPlainText() == "Pirmais."
    assert [i.text for i in ctl.journal.items(pinned=False)] == ["Pašreizējais.", "Otrais."]
    other = ctl.journal.items(pinned=False)[1]
    win._pin_recent(other.id, True)
    assert win.recent.saved.count() == 1
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    win._delete_recent(other.id)
    assert win.recent.saved.count() == 0
    win._clear_recent()
    assert win.recent.recent.count() == 0


def test_word_list_editor(tmp_path, monkeypatch, app):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path))
    from latvian_dictationapp import config, wordlist
    from latvian_dictationapp.controller import Controller
    from latvian_dictationapp.ui.dialogs import VocabularyDialog
    ctl = Controller(config.Settings())
    d = VocabularyDialog(ctl.vocab_path, ctl.corr_path, ctl.cmd_path, ctl.templates_path)
    d.terms.entry.setText("processus uncinatus")
    d.terms.add()
    d.terms.entry.setText("Processus Uncinatus")   # duplicate: not added twice
    d.terms.add()
    d.corr.add_row("sveno*", "sfeno*")
    d.corr.add_row("", "")                          # empty row is ignored
    d._save()
    assert wordlist.read_terms(ctl.vocab_path)[-1] == (False, "processus uncinatus")
    assert ctl.vocab_path.read_text(encoding="utf-8").startswith("# Mana vārdnīca")
    assert wordlist.read_corrections(ctl.corr_path)[-1] == ("sveno*", "sfeno*")
    ctl.reload_text_rules()
    assert ctl.proc.apply("svenoidālie").lower() == "sfenoidālie"
    ctl.shutdown()
