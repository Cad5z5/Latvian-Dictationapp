"""Autosave and crash recovery.

Every dictation is a "session" in a local SQLite file. The editor text is
saved every couple of seconds, and each audio chunk is written to disk before
it is sent to the engine. If the app or PC crashes, the next start finds the
unfinished session, restores the text and re-transcribes chunks that never got
a result. Audio files are deleted as soon as the session finishes normally.

Finished texts go to the "recent dictations" list (the last few, see
Settings.recent_keep) and are deleted after Settings.recent_max_days. The doctor
can "save" (pin) one so it is kept until deleted. Everything stays in this one
local file; deleted rows are overwritten (SQLite secure_delete).
"""
from __future__ import annotations

import shutil
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from latvian_dictationapp.engine import pcm16_to_wav

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started REAL NOT NULL,
    updated REAL NOT NULL,
    state TEXT NOT NULL DEFAULT 'active',
    text TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS chunks (
    session_id INTEGER NOT NULL,
    seq INTEGER NOT NULL,
    path TEXT,
    raw TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    PRIMARY KEY (session_id, seq)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finished REAL NOT NULL,
    text TEXT NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0
);
"""


@dataclass
class HistoryItem:
    id: int
    finished: float
    text: str
    pinned: bool = False


@dataclass
class Unfinished:
    id: int
    started: float
    text: str
    pending_audio: list[Path] = field(default_factory=list)


class Journal:
    def __init__(self, db_path: Path, audio_dir: Path, keep_audio: bool = True, history_limit: int = 5,
                 max_days: int = 0):
        self.db_path = Path(db_path)
        self.audio_dir = Path(audio_dir)
        self.keep_audio = keep_audio
        self.history_limit = history_limit  # recent (not saved) dictations kept
        self.max_days = max_days            # recent dictations older than this are deleted; 0 = never
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(self.db_path), check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute("PRAGMA secure_delete=ON")  # deleted patient text is overwritten in the file
        self._db.executescript(SCHEMA)
        cols = {r[1] for r in self._db.execute("PRAGMA table_info(history)")}
        if "pinned" not in cols:  # database from 0.1.x
            self._db.execute("ALTER TABLE history ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")
        self.trim()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _x(self, sql: str, args: tuple = ()):
        with self._lock:
            return self._db.execute(sql, args)

    # ------------------------------------------------------------- sessions
    def start_session(self, text: str = "") -> int:
        now = time.time()
        cur = self._x("INSERT INTO sessions(started, updated, text) VALUES (?,?,?)", (now, now, text))
        return int(cur.lastrowid)

    def save_text(self, session_id: int, text: str) -> None:
        self._x("UPDATE sessions SET text=?, updated=? WHERE id=?", (text, time.time(), session_id))

    def add_chunk(self, session_id: int, seq: int, pcm16: bytes) -> Path | None:
        path = None
        if self.keep_audio and pcm16:
            d = self.audio_dir / str(session_id)
            d.mkdir(parents=True, exist_ok=True)
            path = d / f"{seq:05d}.wav"
            path.write_bytes(pcm16_to_wav(pcm16))
        self._x("INSERT OR REPLACE INTO chunks(session_id, seq, path, status) VALUES (?,?,?, 'pending')",
                (session_id, seq, str(path) if path else None))
        return path

    def chunk_done(self, session_id: int, seq: int, raw: str, ok: bool = True) -> None:
        self._x("UPDATE chunks SET raw=?, status=? WHERE session_id=? AND seq=?",
                (raw, "done" if ok else "failed", session_id, seq))
        if ok:
            p = self.audio_dir / str(session_id) / f"{seq:05d}.wav"
            p.unlink(missing_ok=True)

    def finish(self, session_id: int, text: str) -> None:
        self._x("UPDATE sessions SET text=?, state='done', updated=? WHERE id=?", (text, time.time(), session_id))
        self._x("DELETE FROM chunks WHERE session_id=?", (session_id,))
        shutil.rmtree(self.audio_dir / str(session_id), ignore_errors=True)
        if text.strip():
            self._x("INSERT INTO history(finished, text) VALUES (?,?)", (time.time(), text))
        self.trim()
        self._x("DELETE FROM sessions WHERE state='done' AND id<>?", (session_id,))

    def discard(self, session_id: int) -> None:
        self._x("DELETE FROM chunks WHERE session_id=?", (session_id,))
        self._x("DELETE FROM sessions WHERE id=?", (session_id,))
        shutil.rmtree(self.audio_dir / str(session_id), ignore_errors=True)

    def unfinished(self) -> list[Unfinished]:
        rows = self._x("SELECT id, started, text FROM sessions WHERE state='active' ORDER BY id").fetchall()
        out = []
        for sid, started, text in rows:
            paths = [Path(p) for (p,) in self._x(
                "SELECT path FROM chunks WHERE session_id=? AND status<>'done' AND path IS NOT NULL ORDER BY seq",
                (sid,)).fetchall() if Path(p).exists()]
            if text.strip() or paths:
                out.append(Unfinished(sid, started, text, paths))
            else:
                self.discard(sid)
        return out

    # ------------------------------------------------------------- recent / saved dictations
    def trim(self) -> None:
        """Apply the keep-count and the age limit to recent (not saved) dictations."""
        if self.max_days > 0:
            self._x("DELETE FROM history WHERE pinned=0 AND finished<?", (time.time() - self.max_days * 86400,))
        self._x("DELETE FROM history WHERE pinned=0 AND id NOT IN "
                "(SELECT id FROM history WHERE pinned=0 ORDER BY id DESC LIMIT ?)", (max(0, self.history_limit),))

    def history(self, limit: int = 20) -> list[tuple[float, str]]:
        return [(t, s) for t, s in self._x(
            "SELECT finished, text FROM history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]

    def items(self, pinned: bool) -> list[HistoryItem]:
        """Recent (pinned=False) or saved (pinned=True) dictations, newest first."""
        rows = self._x("SELECT id, finished, text, pinned FROM history WHERE pinned=? ORDER BY id DESC",
                       (1 if pinned else 0,)).fetchall()
        return [HistoryItem(i, f, t, bool(p)) for i, f, t, p in rows]

    def get(self, item_id: int) -> HistoryItem | None:
        r = self._x("SELECT id, finished, text, pinned FROM history WHERE id=?", (item_id,)).fetchone()
        return HistoryItem(r[0], r[1], r[2], bool(r[3])) if r else None

    def set_pinned(self, item_id: int, pinned: bool) -> None:
        self._x("UPDATE history SET pinned=? WHERE id=?", (1 if pinned else 0, item_id))
        self.trim()

    def delete_item(self, item_id: int) -> None:
        self._x("DELETE FROM history WHERE id=?", (item_id,))

    def clear_history(self) -> None:
        """Delete every recent and saved dictation."""
        self._x("DELETE FROM history")
        with self._lock:
            self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
