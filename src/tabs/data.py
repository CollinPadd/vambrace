"""DATA tab — Quests, Notes, Workshops, Stats."""

from __future__ import annotations
import pygame
import logging
from typing import Any

from src.tabs.base_tab import BaseTab
from src.models.quest import Quest, QuestRepository, Note, NoteRepository, STATUS_ACTIVE
from src.utils.db import get_connection

log = logging.getLogger(__name__)


class DataTab(BaseTab):
    TAB_NAME = "DATA"
    SUB_PAGES = ["QUESTS", "NOTES", "WORKSHOPS", "STATS"]

    def _init(self) -> None:
        conn = get_connection()
        self._quest_repo = QuestRepository(conn)
        self._note_repo = NoteRepository(conn)
        self._quests: list[Quest] = []
        self._notes: list[Note] = []
        self._workshops = self._load_workshops()
        self._stats = self._load_stats()
        self._detail_item: Quest | Note | None = None
        self._refresh()

    def _refresh(self) -> None:
        self._quests = self._quest_repo.get_all()
        self._notes = self._note_repo.get_all()
        self.scroll_offset = 0
        self.selected_index = 0
        self.mark_dirty()

    def _load_workshops(self) -> list[dict]:
        try:
            rows = get_connection().execute(
                "SELECT * FROM locations ORDER BY name"
            ).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def _load_stats(self) -> dict:
        try:
            row = get_connection().execute(
                "SELECT * FROM stats ORDER BY date DESC LIMIT 1"
            ).fetchone()
            if row:
                return dict(row)
        except Exception:
            pass
        return {"steps": 0, "screen_time_minutes": 0, "quests_completed": 0, "items_added": 0}

    def on_enter(self) -> None:
        self._refresh()
        self._workshops = self._load_workshops()
        self._stats = self._load_stats()
        super().on_enter()

    def handle_input(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return

        if self._detail_item is not None:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self._detail_item = None
                self.mark_dirty()
            elif event.key == pygame.K_RETURN and isinstance(self._detail_item, Quest):
                self._quest_repo.complete(self._detail_item.id)
                self._detail_item = None
                self._refresh()
            return

        if event.key == pygame.K_LEFT:
            self.prev_page()
            self._refresh()
        elif event.key == pygame.K_RIGHT:
            self.next_page()
            self._refresh()
        elif event.key == pygame.K_UP:
            items = self._current_list()
            self.scroll_up(len(items))
        elif event.key == pygame.K_DOWN:
            items = self._current_list()
            self.scroll_down(len(items), self._visible_rows())
        elif event.key == pygame.K_RETURN:
            self._open_detail()
        elif event.key == pygame.K_DELETE:
            self._delete_selected()

    def _current_list(self) -> list:
        return [self._quests, self._notes, self._workshops, []][self.current_page]

    def _visible_rows(self) -> int:
        return (self.height - 58) // 20

    def _open_detail(self) -> None:
        items = self._current_list()
        if not items:
            return
        item = items[self.selected_index]
        if isinstance(item, (Quest, Note)):
            self._detail_item = item
            self.mark_dirty()

    def _delete_selected(self) -> None:
        if self.current_page == 0 and self._quests:
            q = self._quests[self.selected_index]
            self._quest_repo.delete(q.id)
        elif self.current_page == 1 and self._notes:
            n = self._notes[self.selected_index]
            self._note_repo.delete(n.id)
        self.selected_index = max(0, self.selected_index - 1)
        self._refresh()

    def render(self) -> None:
        self.surface.fill(self.theme.BG)
        y = self.draw_header("DATA", self.SUB_PAGES[self.current_page])
        y = self.draw_sub_page_bar(y)

        if self._detail_item is not None:
            self._render_detail(y)
        elif self.current_page == 0:
            self._render_quests(y)
        elif self.current_page == 1:
            self._render_notes(y)
        elif self.current_page == 2:
            self._render_workshops(y)
        else:
            self._render_stats(y)
        self._dirty = False

    def _render_quests(self, y: int) -> None:
        from src.utils import fonts
        font = fonts.get_small()

        if not self._quests:
            msg = font.render("NO QUESTS — ALL CLEAR, VAULT DWELLER", True, self.theme.DIM)
            self.surface.blit(msg, (8, y + 30))
            return

        row_h = 20
        visible = (self.height - y - 24) // row_h
        for i, quest in enumerate(self._quests[self.scroll_offset:self.scroll_offset + visible]):
            idx = i + self.scroll_offset
            row_y = y + i * row_h
            is_sel = idx == self.selected_index
            if is_sel:
                pygame.draw.rect(self.surface, self.theme.SELECTED_BG,
                                 pygame.Rect(0, row_y, self.width, row_h))

            sym_color = {
                "active": self.theme.PRIMARY,
                "complete": self.theme.DIM,
                "failed": self.theme.ERROR,
            }.get(quest.status, self.theme.PRIMARY)

            self.surface.blit(font.render(quest.status_symbol, True, sym_color), (4, row_y + 2))

            pri_color = {
                3: self.theme.ERROR,
                2: self.theme.WARNING,
            }.get(quest.priority, self.theme.PRIMARY if quest.status == "active" else self.theme.DIM)

            title = quest.title[:42] + "…" if len(quest.title) > 43 else quest.title
            self.surface.blit(font.render(title, True, pri_color), (36, row_y + 2))

        self.draw_footer("[ENTER] VIEW  [DEL] REMOVE  SHOWING ALL QUESTS")

    def _render_notes(self, y: int) -> None:
        from src.utils import fonts
        font = fonts.get_small()
        if not self._notes:
            self.surface.blit(font.render("NO NOTES", True, self.theme.DIM), (8, y + 30))
            return
        items_str = [f"> {n.title[:46]}" for n in self._notes]
        self.draw_list(items_str, y)
        self.draw_footer("[ENTER] VIEW  [DEL] REMOVE")

    def _render_workshops(self, y: int) -> None:
        from src.utils import fonts
        font = fonts.get_small()
        if not self._workshops:
            self.surface.blit(
                font.render("NO SAVED LOCATIONS", True, self.theme.DIM), (8, y + 30)
            )
            return
        for loc in self._workshops[self.scroll_offset:]:
            name = loc.get("name", "UNKNOWN")
            lat = loc.get("lat") or 0.0
            lon = loc.get("lon") or 0.0
            self.surface.blit(
                font.render(f"* {name:<30} {lat:.4f}, {lon:.4f}", True, self.theme.PRIMARY),
                (8, y),
            )
            y += 18

    def _render_stats(self, y: int) -> None:
        from src.utils import fonts
        from src.utils.crt_effects import draw_gauge
        font_m = fonts.get_medium()
        font_s = fonts.get_small()

        self.surface.blit(font_m.render("USAGE STATISTICS", True, self.theme.DIM), (8, y))
        y += 28

        entries = [
            ("STEPS TODAY",         str(self._stats.get("steps", 0))),
            ("SCREEN TIME",         f"{self._stats.get('screen_time_minutes', 0)} min"),
            ("QUESTS COMPLETED",    str(self._stats.get("quests_completed", 0))),
            ("ITEMS ADDED",         str(self._stats.get("items_added", 0))),
            ("TOTAL QUESTS",        str(len(self._quests))),
            ("ACTIVE QUESTS",       str(sum(1 for q in self._quests if q.status == "active"))),
            ("TOTAL NOTES",         str(len(self._notes))),
            ("SAVED LOCATIONS",     str(len(self._workshops))),
        ]
        for label, val in entries:
            self.surface.blit(font_s.render(label, True, self.theme.DIM), (8, y))
            self.surface.blit(font_s.render(val, True, self.theme.PRIMARY), (220, y))
            y += 18

    def _render_detail(self, y: int) -> None:
        from src.utils import fonts
        font_l = fonts.get_large()
        font_s = fonts.get_small()
        item = self._detail_item

        if isinstance(item, Quest):
            self.surface.blit(font_l.render("QUEST DETAILS", True, self.theme.DIM), (8, y))
            y += 32
            lines = [
                ("TITLE",    item.title),
                ("STATUS",   item.status.upper()),
                ("PRIORITY", item.priority_label),
                ("DUE",      item.due_date or "NONE"),
                ("ADDED",    item.date_added[:10]),
            ]
            for lbl, val in lines:
                self.surface.blit(font_s.render(lbl, True, self.theme.DIM), (8, y))
                self.surface.blit(font_s.render(val, True, self.theme.PRIMARY), (120, y))
                y += 18
            if item.description:
                y += 8
                self.surface.blit(font_s.render(item.description[:200], True, self.theme.PRIMARY), (8, y))
            if item.status == "active":
                self.draw_footer("[ENTER] MARK COMPLETE  [ESC] BACK")
            else:
                self.draw_footer("[ESC] BACK")

        elif isinstance(item, Note):
            self.surface.blit(font_l.render(item.title[:30].upper(), True, self.theme.PRIMARY), (8, y))
            y += 32
            body = item.body
            words = body.split()
            line, lines_out = [], []
            for w in words:
                if len(" ".join(line + [w])) <= 58:
                    line.append(w)
                else:
                    lines_out.append(" ".join(line))
                    line = [w]
            if line:
                lines_out.append(" ".join(line))
            for ln in lines_out[:10]:
                self.surface.blit(font_s.render(ln, True, self.theme.PRIMARY), (8, y))
                y += 15
            self.draw_footer("[ESC] BACK")
