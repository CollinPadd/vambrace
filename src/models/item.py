"""Item dataclass and SQLite CRUD operations."""

from __future__ import annotations
import sqlite3
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

log = logging.getLogger(__name__)

CATEGORIES = ["weapons", "apparel", "aid", "misc", "ammo"]


@dataclass
class Item:
    name: str
    category: str
    id: int = 0
    subcategory: str = ""
    weight: float = 0.0
    value: float = 0.0
    quantity: int = 1
    equipped: bool = False
    condition: float = 100.0
    description: str = ""
    image_path: str = ""
    date_added: str = field(default_factory=lambda: datetime.now().isoformat())
    date_modified: str = field(default_factory=lambda: datetime.now().isoformat())

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Item":
        return cls(
            id=row["id"],
            name=row["name"],
            category=row["category"],
            subcategory=row["subcategory"] or "",
            weight=row["weight"],
            value=row["value"],
            quantity=row["quantity"],
            equipped=bool(row["equipped"]),
            condition=row["condition"],
            description=row["description"] or "",
            image_path=row["image_path"] or "",
            date_added=row["date_added"],
            date_modified=row["date_modified"],
        )

    @property
    def total_weight(self) -> float:
        return self.weight * self.quantity

    @property
    def total_value(self) -> float:
        return self.value * self.quantity

    @property
    def condition_label(self) -> str:
        if self.condition >= 80:
            return "PRISTINE"
        elif self.condition >= 60:
            return "GOOD"
        elif self.condition >= 40:
            return "WORN"
        elif self.condition >= 20:
            return "DAMAGED"
        return "BROKEN"


class ItemRepository:
    """All SQLite operations for items."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get_all(self, category: Optional[str] = None) -> list[Item]:
        if category:
            rows = self._conn.execute(
                "SELECT * FROM items WHERE category=? ORDER BY name", (category,)
            ).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM items ORDER BY category, name").fetchall()
        return [Item.from_row(r) for r in rows]

    def get_by_id(self, item_id: int) -> Optional[Item]:
        row = self._conn.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        return Item.from_row(row) if row else None

    def insert(self, item: Item) -> Item:
        cur = self._conn.execute(
            """INSERT INTO items
               (name, category, subcategory, weight, value, quantity, equipped,
                condition, description, image_path)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (item.name, item.category, item.subcategory, item.weight, item.value,
             item.quantity, item.equipped, item.condition, item.description, item.image_path),
        )
        self._conn.commit()
        item.id = cur.lastrowid or 0
        log.debug("Inserted item id=%d name=%s", item.id, item.name)
        return item

    def update(self, item: Item) -> None:
        self._conn.execute(
            """UPDATE items SET name=?, category=?, subcategory=?, weight=?, value=?,
               quantity=?, equipped=?, condition=?, description=?, image_path=?,
               date_modified=CURRENT_TIMESTAMP WHERE id=?""",
            (item.name, item.category, item.subcategory, item.weight, item.value,
             item.quantity, item.equipped, item.condition, item.description,
             item.image_path, item.id),
        )
        self._conn.commit()

    def delete(self, item_id: int) -> None:
        self._conn.execute("DELETE FROM items WHERE id=?", (item_id,))
        self._conn.commit()

    def get_total_weight(self) -> float:
        row = self._conn.execute(
            "SELECT SUM(weight * quantity) as tw FROM items"
        ).fetchone()
        return row["tw"] or 0.0

    def get_total_value(self) -> float:
        row = self._conn.execute(
            "SELECT SUM(value * quantity) as tv FROM items"
        ).fetchone()
        return row["tv"] or 0.0

    def get_equipped(self) -> list[Item]:
        rows = self._conn.execute(
            "SELECT * FROM items WHERE equipped=1 ORDER BY category"
        ).fetchall()
        return [Item.from_row(r) for r in rows]

    def set_equipped(self, item_id: int, equipped: bool) -> None:
        self._conn.execute(
            "UPDATE items SET equipped=?, date_modified=CURRENT_TIMESTAMP WHERE id=?",
            (equipped, item_id),
        )
        self._conn.commit()

    def search(self, query: str) -> list[Item]:
        q = f"%{query}%"
        rows = self._conn.execute(
            "SELECT * FROM items WHERE name LIKE ? OR description LIKE ? ORDER BY name",
            (q, q),
        ).fetchall()
        return [Item.from_row(r) for r in rows]
