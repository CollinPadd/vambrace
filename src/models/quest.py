"""Quest / to-do model."""

from __future__ import annotations
import sqlite3
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

log = logging.getLogger(__name__)

STATUS_ACTIVE = "active"
STATUS_COMPLETE = "complete"
STATUS_FAILED = "failed"


@dataclass
class Quest:
    title: str
    id: int = 0
    description: str = ""
    status: str = STATUS_ACTIVE
    priority: int = 0
    due_date: str = ""
    date_added: str = field(default_factory=lambda: datetime.now().isoformat())
    date_completed: str = ""

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Quest":
        return cls(
            id=row["id"],
            title=row["title"],
            description=row["description"] or "",
            status=row["status"],
            priority=row["priority"],
            due_date=row["due_date"] or "",
            date_added=row["date_added"],
            date_completed=row["date_completed"] or "",
        )

    @property
    def status_symbol(self) -> str:
        return {"active": "[ ]", "complete": "[X]", "failed": "[F]"}.get(self.status, "[ ]")

    @property
    def priority_label(self) -> str:
        return {0: "LOW", 1: "NORMAL", 2: "HIGH", 3: "CRITICAL"}.get(self.priority, "NORMAL")


class QuestRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get_all(self, status: Optional[str] = None) -> list[Quest]:
        if status:
            rows = self._conn.execute(
                "SELECT * FROM quests WHERE status=? ORDER BY priority DESC, date_added",
                (status,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM quests ORDER BY priority DESC, status, date_added"
            ).fetchall()
        return [Quest.from_row(r) for r in rows]

    def get_by_id(self, quest_id: int) -> Optional[Quest]:
        row = self._conn.execute("SELECT * FROM quests WHERE id=?", (quest_id,)).fetchone()
        return Quest.from_row(row) if row else None

    def insert(self, quest: Quest) -> Quest:
        cur = self._conn.execute(
            "INSERT INTO quests (title, description, status, priority, due_date) VALUES (?,?,?,?,?)",
            (quest.title, quest.description, quest.status, quest.priority, quest.due_date),
        )
        self._conn.commit()
        quest.id = cur.lastrowid or 0
        return quest

    def update(self, quest: Quest) -> None:
        self._conn.execute(
            """UPDATE quests SET title=?, description=?, status=?, priority=?, due_date=?,
               date_completed=? WHERE id=?""",
            (quest.title, quest.description, quest.status, quest.priority,
             quest.due_date, quest.date_completed, quest.id),
        )
        self._conn.commit()

    def complete(self, quest_id: int) -> None:
        self._conn.execute(
            "UPDATE quests SET status='complete', date_completed=CURRENT_TIMESTAMP WHERE id=?",
            (quest_id,),
        )
        self._conn.commit()

    def delete(self, quest_id: int) -> None:
        self._conn.execute("DELETE FROM quests WHERE id=?", (quest_id,))
        self._conn.commit()

    def get_active_count(self) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) as c FROM quests WHERE status='active'"
        ).fetchone()
        return row["c"] or 0


@dataclass
class Note:
    title: str
    body: str = ""
    id: int = 0
    date_added: str = field(default_factory=lambda: datetime.now().isoformat())
    date_modified: str = field(default_factory=lambda: datetime.now().isoformat())

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Note":
        return cls(
            id=row["id"],
            title=row["title"],
            body=row["body"] or "",
            date_added=row["date_added"],
            date_modified=row["date_modified"],
        )


class NoteRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get_all(self) -> list[Note]:
        rows = self._conn.execute(
            "SELECT * FROM notes ORDER BY date_modified DESC"
        ).fetchall()
        return [Note.from_row(r) for r in rows]

    def insert(self, note: Note) -> Note:
        cur = self._conn.execute(
            "INSERT INTO notes (title, body) VALUES (?,?)",
            (note.title, note.body),
        )
        self._conn.commit()
        note.id = cur.lastrowid or 0
        return note

    def update(self, note: Note) -> None:
        self._conn.execute(
            "UPDATE notes SET title=?, body=?, date_modified=CURRENT_TIMESTAMP WHERE id=?",
            (note.title, note.body, note.id),
        )
        self._conn.commit()

    def delete(self, note_id: int) -> None:
        self._conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
        self._conn.commit()
