from latvian_dictationapp.journal import Journal


def test_crash_recovery_and_finish(tmp_path):
    j = Journal(tmp_path / "j.sqlite3", tmp_path / "audio")
    sid = j.start_session("")
    j.save_text(sid, "Šķembains lūzums.")
    j.add_chunk(sid, 1, b"\x00\x01" * 1600)
    j.add_chunk(sid, 2, b"\x00\x01" * 1600)
    j.chunk_done(sid, 1, "teksts")
    j.close()  # "crash"

    j = Journal(tmp_path / "j.sqlite3", tmp_path / "audio")
    items = j.unfinished()
    assert len(items) == 1
    assert items[0].text == "Šķembains lūzums."
    assert [p.name for p in items[0].pending_audio] == ["00002.wav"]

    j.finish(sid, "Šķembains lūzums. Beigas.")
    assert j.unfinished() == []
    assert not (tmp_path / "audio" / str(sid)).exists()
    assert j.history()[0][1] == "Šķembains lūzums. Beigas."


def test_empty_sessions_are_dropped(tmp_path):
    j = Journal(tmp_path / "j.sqlite3", tmp_path / "audio")
    j.start_session("")
    assert j.unfinished() == []


def test_no_audio_kept_when_disabled(tmp_path):
    j = Journal(tmp_path / "j.sqlite3", tmp_path / "audio", keep_audio=False)
    sid = j.start_session("x")
    assert j.add_chunk(sid, 1, b"\x00" * 100) is None
    assert not (tmp_path / "audio").exists()


def test_auto_threads(monkeypatch):
    from latvian_dictationapp import config
    assert config.auto_threads(3) == 3
    monkeypatch.setattr(config.os, "cpu_count", lambda: 4)
    assert config.auto_threads(0) == 4
    monkeypatch.setattr(config.os, "cpu_count", lambda: 16)
    assert config.auto_threads(0) == 8


def test_recent_keep_count_saved_items_and_age(tmp_path, monkeypatch):
    import time as _time

    from latvian_dictationapp import journal as jmod
    j = Journal(tmp_path / "j.sqlite3", tmp_path / "audio", history_limit=2, max_days=7)
    for t in ("A", "B", "C"):
        j.finish(j.start_session(""), t)
    assert [i.text for i in j.items(pinned=False)] == ["C", "B"]
    j.set_pinned(j.items(pinned=False)[1].id, True)        # save "B"
    j.finish(j.start_session(""), "D")
    j.finish(j.start_session(""), "E")
    assert [i.text for i in j.items(pinned=False)] == ["E", "D"]
    assert [i.text for i in j.items(pinned=True)] == ["B"]
    # 8 days later the recent ones are gone, the saved one stays
    now = _time.time()
    monkeypatch.setattr(jmod.time, "time", lambda: now + 8 * 86400)
    j.trim()
    assert j.items(pinned=False) == [] and [i.text for i in j.items(pinned=True)] == ["B"]
    j.clear_history()
    assert j.items(pinned=True) == []


def test_old_database_is_upgraded(tmp_path):
    import sqlite3
    db = sqlite3.connect(tmp_path / "j.sqlite3")
    db.executescript("CREATE TABLE history (id INTEGER PRIMARY KEY AUTOINCREMENT, finished REAL NOT NULL, "
                     "text TEXT NOT NULL); INSERT INTO history(finished, text) VALUES (1e9, 'vecs');")
    db.commit()
    db.close()
    j = Journal(tmp_path / "j.sqlite3", tmp_path / "audio", history_limit=5)
    assert [(i.text, i.pinned) for i in j.items(pinned=False)] == [("vecs", False)]
