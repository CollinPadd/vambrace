"""Equipment slot manager."""

from __future__ import annotations
import sqlite3
import logging
from dataclasses import dataclass
from typing import Optional

log = logging.getLogger(__name__)

SLOTS = ["head", "torso", "legs", "feet", "hands", "accessory"]

SLOT_LABELS = {
    "head": "HEAD",
    "torso": "TORSO",
    "legs": "LEGS",
    "feet": "FEET",
    "hands": "HANDS",
    "accessory": "ACCESSORY",
}


@dataclass
class EquipmentSlot:
    slot_name: str
    item_id: Optional[int] = None
    item_name: Optional[str] = None

    @property
    def label(self) -> str:
        return SLOT_LABELS.get(self.slot_name, self.slot_name.upper())

    @property
    def display(self) -> str:
        return self.item_name if self.item_name else "--- EMPTY ---"


class EquipmentManager:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get_all_slots(self) -> list[EquipmentSlot]:
        rows = self._conn.execute(
            """SELECT es.slot_name, es.item_id, i.name as item_name
               FROM equipment_slots es
               LEFT JOIN items i ON es.item_id = i.id
               ORDER BY es.id"""
        ).fetchall()
        return [
            EquipmentSlot(
                slot_name=r["slot_name"],
                item_id=r["item_id"],
                item_name=r["item_name"],
            )
            for r in rows
        ]

    def equip(self, slot_name: str, item_id: int) -> None:
        self._conn.execute(
            "UPDATE equipment_slots SET item_id=? WHERE slot_name=?",
            (item_id, slot_name),
        )
        self._conn.execute(
            "UPDATE items SET equipped=1, date_modified=CURRENT_TIMESTAMP WHERE id=?",
            (item_id,),
        )
        self._conn.commit()
        log.debug("Equipped item %d to slot %s", item_id, slot_name)

    def unequip(self, slot_name: str) -> None:
        row = self._conn.execute(
            "SELECT item_id FROM equipment_slots WHERE slot_name=?", (slot_name,)
        ).fetchone()
        if row and row["item_id"]:
            self._conn.execute(
                "UPDATE items SET equipped=0, date_modified=CURRENT_TIMESTAMP WHERE id=?",
                (row["item_id"],),
            )
        self._conn.execute(
            "UPDATE equipment_slots SET item_id=NULL WHERE slot_name=?", (slot_name,)
        )
        self._conn.commit()

    def get_slot(self, slot_name: str) -> Optional[EquipmentSlot]:
        row = self._conn.execute(
            """SELECT es.slot_name, es.item_id, i.name as item_name
               FROM equipment_slots es
               LEFT JOIN items i ON es.item_id = i.id
               WHERE es.slot_name=?""",
            (slot_name,),
        ).fetchone()
        if not row:
            return None
        return EquipmentSlot(
            slot_name=row["slot_name"],
            item_id=row["item_id"],
            item_name=row["item_name"],
        )
