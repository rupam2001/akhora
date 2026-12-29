"""Everything the user makes, kept in one SQLite file on this machine."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS scenes (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, scene TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, started_at TEXT NOT NULL, scene_id TEXT NOT NULL,
    scene TEXT NOT NULL,  -- a copy, so old sessions still read right after the scene changes
    duration_s REAL NOT NULL, turns TEXT NOT NULL, speech TEXT NOT NULL, report TEXT
);
CREATE TABLE IF NOT EXISTS lessons (
    id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL, duration_s REAL NOT NULL, turns TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS lessons_by_session ON lessons(session_id);
PRAGMA user_version = 1;
"""


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self._open()) as db:
            db.executescript(SCHEMA)
        os.chmod(path, 0o600)

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA secure_delete = ON")  # deleted conversations leave no text behind in the file
        return db

    def _read(self, query: str, *values) -> list[sqlite3.Row]:
        with closing(self._open()) as db:
            return db.execute(query, values).fetchall()

    def _write(self, query: str, *values) -> int:
        with closing(self._open()) as db, db:
            return db.execute(query, values).rowcount

    # Scenes the user made

    def scenes(self) -> list[dict]:
        return [json.loads(row["scene"]) for row in self._read("SELECT scene FROM scenes ORDER BY created_at, rowid")]

    def save_scene(self, scene: dict) -> None:
        self._write(
            "INSERT INTO scenes VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET scene = excluded.scene",
            scene["id"], now(), json.dumps(scene),
        )

    def delete_scene(self, scene_id: str) -> bool:
        return self._write("DELETE FROM scenes WHERE id = ?", scene_id) > 0

    # Conversations

    def save_session(self, session_id: str, scene: dict, started_at: str, duration_s: float, turns: list, speech: dict) -> None:
        self._write(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, NULL) ON CONFLICT(id) DO UPDATE SET "
            "duration_s = excluded.duration_s, turns = excluded.turns, speech = excluded.speech",
            session_id, started_at, scene["id"], json.dumps(scene), duration_s, json.dumps(turns), json.dumps(speech),
        )

    def save_report(self, session_id: str, report: dict) -> None:
        self._write("UPDATE sessions SET report = ? WHERE id = ?", json.dumps(report), session_id)

    def sessions(self) -> list[dict]:
        rows = self._read(
            "SELECT id, scene_id, started_at, duration_s, json_extract(scene, '$.title') AS title, "
            "json_extract(scene, '$.partner') AS partner, json_extract(report, '$.overall') AS overall, "
            "(SELECT count(*) FROM lessons WHERE session_id = sessions.id) AS lessons "
            "FROM sessions ORDER BY started_at DESC, rowid DESC"
        )
        return [dict(row) for row in rows]

    def session(self, session_id: str) -> dict | None:
        rows = self._read("SELECT * FROM sessions WHERE id = ?", session_id)
        if not rows:
            return None
        found = dict(rows[0])
        for field in ("scene", "turns", "speech", "report"):
            found[field] = json.loads(found[field]) if found[field] else None
        lessons = self._read("SELECT * FROM lessons WHERE session_id = ? ORDER BY started_at, rowid", session_id)
        found["lessons"] = [{**dict(row), "turns": json.loads(row["turns"])} for row in lessons]
        return found

    def delete_session(self, session_id: str) -> bool:
        return self._write("DELETE FROM sessions WHERE id = ?", session_id) > 0

    def save_lesson(self, lesson_id: str, session_id: str, started_at: str, duration_s: float, turns: list) -> None:
        # The session may have been deleted while the lesson was open.
        self._write(
            "INSERT INTO lessons SELECT ?, id, ?, ?, ? FROM sessions WHERE id = ? ON CONFLICT(id) DO UPDATE SET "
            "duration_s = excluded.duration_s, turns = excluded.turns",
            lesson_id, started_at, duration_s, json.dumps(turns), session_id,
        )
