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
