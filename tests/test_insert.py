"""Dictating into the middle of the text and replacing a selection (controller, no window)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from latvian_dictationapp.controller import join_tail  # noqa: E402


def test_join_tail():
    assert join_tail("Plaušu lauki bez izmaiņām.", " Sirds normāla.") == ("Plaušu lauki bez izmaiņām. Sirds normāla.", 26)
    # the model's closing full stop is dropped when the sentence continues
    assert join_tail("Plaušu lauki abpusēji.", " bez izmaiņām.")[0] == "Plaušu lauki abpusēji bez izmaiņām."
    assert join_tail("Plaušu lauki.", ", bez izmaiņām")[0] == "Plaušu lauki, bez izmaiņām"
    assert join_tail("Atradne ", "bez izmaiņām")[0] == "Atradne bez izmaiņām"
    assert join_tail("Atradne", "\nSecinājums")[0] == "Atradne\nSecinājums"
    assert join_tail("x", "") == ("x", 1)


@pytest.fixture
def ctl(tmp_path, monkeypatch):
    monkeypatch.setenv("LVDICT_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("LVDICT_HOME", str(tmp_path / "install"))
    from PySide6.QtWidgets import QApplication

    from latvian_dictationapp import config
    from latvian_dictationapp.controller import Controller
    QApplication.instance() or QApplication([])
    c = Controller(config.Settings())
    c.recorder.start = lambda: None   # no microphone in tests
    c.recorder.stop = lambda: None
    yield c
    c.shutdown()


def _dictate(ctl, sel, raw, words=None):
    ctl.selection_provider = lambda: sel
    ctl.start(source="test")
    ctl._apply_raw(ctl.session_id, 1, raw, True, False, True, words)
    ctl.stop("test")
    ctl._apply_raw(ctl.session_id, 2, "", True, True, False)


def test_insert_in_the_middle(ctl):
    ctl.user_edited("Plaušu lauki bez izmaiņām. Secinājums: norma.")
    pos = len("Plaušu lauki bez izmaiņām.")
    _dictate(ctl, (pos, pos), "Sirds ēna normas robežās.")
    assert ctl.text == "Plaušu lauki bez izmaiņām. Sirds ēna normas robežās. Secinājums: norma."
    assert ctl.cursor == len("Plaušu lauki bez izmaiņām. Sirds ēna normas robežās.")


def test_replace_selected_word_and_offer_to_remember(ctl):
    offers = []
    ctl.correction_offer.connect(lambda a, b: offers.append((a, b)))
    ctl.user_edited("Abas sveno idālās dobumi bez izmaiņām.")
    a = len("Abas ")
    b = a + len("sveno idālās")
    _dictate(ctl, (a, b), "Sfenoidālās.")
    assert ctl.text == "Abas sfenoidālās dobumi bez izmaiņām."
    assert offers == [("sveno idālās", "sfenoidālās")]


def test_selection_kept_when_nothing_is_said(ctl):
    ctl.user_edited("Abas dobumi.")
    ctl.selection_provider = lambda: (5, 11)
    ctl.start(source="test")
    ctl.stop("test")
    ctl._apply_raw(ctl.session_id, 2, "", True, True, False)
    assert ctl.text == "Abas dobumi."


def test_tints_for_unsure_words(ctl):
    got = []
    ctl.marks_added.connect(got.append)
    ctl.user_edited("Atradne: ")
    _dictate(ctl, (9, 9), "cista kreisajā nierē", [("cista", 0.1), ("kreisajā", 0.9), ("nierē", 0.3)])
    assert ctl.text == "Atradne: cista kreisajā nierē"
    assert [(ctl.text[s:e], lv) for s, e, lv in got[0]] == [("cista", 2), ("nierē", 1)]


def test_open_recent_continues_it(ctl):
    ctl.user_edited("Pirmais diktāts.")
    ctl.clear()
    item = ctl.journal.items(pinned=False)[0]
    ctl.user_edited("Otrais.")
    assert ctl.open_item(item.id)
    assert ctl.text == "Pirmais diktāts."
    assert [i.text for i in ctl.journal.items(pinned=False)] == ["Otrais."]
    _dictate(ctl, (len(ctl.text), len(ctl.text)), "Papildinājums.")
    assert ctl.text == "Pirmais diktāts. Papildinājums."
