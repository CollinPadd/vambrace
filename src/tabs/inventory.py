"""INV tab — Weapons, Apparel, Aid, Misc, Ammo."""

from __future__ import annotations
import pygame
import logging
from typing import Any

from src.tabs.base_tab import BaseTab
from src.models.item import Item, ItemRepository, CATEGORIES
from src.utils.db import get_connection

log = logging.getLogger(__name__)

CATEGORY_MAP = {
    0: "weapons",
    1: "apparel",
    2: "aid",
    3: "misc",
    4: "ammo",
}


class InventoryTab(BaseTab):
    TAB_NAME = "INV"
    SUB_PAGES = ["WEAPONS", "APPAREL", "AID", "MISC", "AMMO"]

    def _init(self) -> None:
        self._repo = ItemRepository(get_connection())
        self._items: list[Item] = []
        self._max_weight: float = self.config.get("inventory", {}).get("max_carry_weight", 50.0)
        self._detail_mode = False
        self._refresh()

    def _refresh(self) -> None:
        cat = CATEGORY_MAP.get(self.current_page, "misc")
        self._items = self._repo.get_all(cat)
        self.mark_dirty()

    def on_enter(self) -> None:
        self._refresh()
        super().on_enter()

    def handle_input(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if self._detail_mode:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN):
                self._detail_mode = False
                self.mark_dirty()
            return

        if event.key == pygame.K_LEFT:
            self.prev_page()
            self._refresh()
        elif event.key == pygame.K_RIGHT:
            self.next_page()
            self._refresh()
        elif event.key == pygame.K_UP:
            self.scroll_up(len(self._items))
        elif event.key == pygame.K_DOWN:
            self.scroll_down(len(self._items), self._visible_rows())
        elif event.key == pygame.K_RETURN:
            if self._items:
                self._detail_mode = True
                self.mark_dirty()
        elif event.key == pygame.K_e:
            self._toggle_equip()
        elif event.key == pygame.K_DELETE:
            self._delete_selected()

    def _visible_rows(self) -> int:
        # sub-page bar ~32px, column header ~18px, weight bar ~24px
        return (self.height - 74) // 20

    def _toggle_equip(self) -> None:
        if not self._items:
            return
        item = self._items[self.selected_index]
        self._repo.set_equipped(item.id, not item.equipped)
        self._refresh()

    def _delete_selected(self) -> None:
        if not self._items:
            return
        item = self._items[self.selected_index]
        self._repo.delete(item.id)
        self.selected_index = max(0, self.selected_index - 1)
        self._refresh()

    def render(self) -> None:
        self.surface.fill(self.theme.BG)
        y = self.draw_header("INV", self.SUB_PAGES[self.current_page])
        y = self.draw_sub_page_bar(y)

        if self._detail_mode and self._items:
            self._render_detail(y)
        else:
            self._render_list(y)

        self._render_weight_bar()
        self._dirty = False

    def _render_list(self, y: int) -> None:
        from src.utils import fonts
        font = fonts.get_small()
        row_h = 20

        if not self._items:
            msg = font.render("-- EMPTY --", True, self.theme.DIM)
            self.surface.blit(msg, (self.width // 2 - msg.get_width() // 2, y + 40))
            return

        # Column headers
        hdr_font = fonts.get(13)
        self.surface.blit(hdr_font.render("ITEM", True, self.theme.DIM), (8, y))
        self.surface.blit(hdr_font.render("QTY", True, self.theme.DIM), (260, y))
        self.surface.blit(hdr_font.render("WT", True, self.theme.DIM), (300, y))
        self.surface.blit(hdr_font.render("VAL", True, self.theme.DIM), (340, y))
        self.surface.blit(hdr_font.render("COND", True, self.theme.DIM), (385, y))
        y += 16
        pygame.draw.line(self.surface, self.theme.DIM, (0, y), (self.width, y), 1)
        y += 2

        visible = (self.height - y - 24) // row_h
        for i, item in enumerate(self._items[self.scroll_offset:self.scroll_offset + visible]):
            idx = i + self.scroll_offset
            row_y = y + i * row_h
            is_sel = idx == self.selected_index

            if is_sel:
                pygame.draw.rect(
                    self.surface, self.theme.SELECTED_BG,
                    pygame.Rect(0, row_y, self.width, row_h)
                )

            color = self.theme.HIGHLIGHT if is_sel else self.theme.PRIMARY
            name = item.name[:26] + "…" if len(item.name) > 27 else item.name
            if item.equipped:
                name = f">{name}"
                color = self.theme.WARNING

            self.surface.blit(font.render(name, True, color), (8, row_y + 2))
            self.surface.blit(font.render(str(item.quantity), True, color), (262, row_y + 2))
            self.surface.blit(font.render(f"{item.weight:.1f}", True, color), (300, row_y + 2))
            self.surface.blit(font.render(f"{item.value:.0f}", True, color), (340, row_y + 2))

            cond_color = (
                self.theme.PRIMARY if item.condition >= 60 else
                self.theme.WARNING if item.condition >= 30 else self.theme.ERROR
            )
            self.surface.blit(font.render(f"{item.condition:.0f}%", True, cond_color), (385, row_y + 2))

        # Scroll indicator
        if len(self._items) > visible:
            total = len(self._items)
            track_h = visible * row_h
            thumb_h = max(10, track_h * visible // total)
            thumb_y = y + (self.scroll_offset * (track_h - thumb_h) // max(1, total - visible))
            pygame.draw.rect(self.surface, self.theme.DIM,
                             pygame.Rect(self.width - 4, y, 4, track_h))
            pygame.draw.rect(self.surface, self.theme.PRIMARY,
                             pygame.Rect(self.width - 4, thumb_y, 4, thumb_h))

        self.draw_footer(
            f"[E]QUIP  [DEL]REMOVE  [ENTER]DETAIL  "
            f"TOTAL: {len(self._items)} items"
        )

    def _render_detail(self, y: int) -> None:
        from src.utils import fonts
        item = self._items[self.selected_index]
        font_l = fonts.get_large()
        font_m = fonts.get_medium()
        font_s = fonts.get_small()

        self.surface.blit(font_l.render(item.name.upper(), True, self.theme.PRIMARY), (8, y))
        y += 32

        fields = [
            ("CATEGORY",  item.category.upper()),
            ("QUANTITY",  str(item.quantity)),
            ("WEIGHT",    f"{item.weight:.2f} kg"),
            ("VALUE",     f"{item.value:.0f} caps"),
            ("CONDITION", f"{item.condition:.0f}% ({item.condition_label})"),
            ("STATUS",    "EQUIPPED" if item.equipped else "STOWED"),
        ]
        for label, val in fields:
            self.surface.blit(font_s.render(label, True, self.theme.DIM), (8, y))
            self.surface.blit(font_s.render(val, True, self.theme.PRIMARY), (160, y))
            y += 18

        if item.description:
            y += 8
            self.surface.blit(font_s.render("DESCRIPTION", True, self.theme.DIM), (8, y))
            y += 16
            words = item.description.split()
            line, lines = [], []
            for w in words:
                if len(" ".join(line + [w])) <= 55:
                    line.append(w)
                else:
                    lines.append(" ".join(line))
                    line = [w]
            if line:
                lines.append(" ".join(line))
            for ln in lines[:4]:
                self.surface.blit(font_s.render(ln, True, self.theme.PRIMARY), (8, y))
                y += 15

        self.draw_footer("[ENTER/ESC] BACK")

    def _render_weight_bar(self) -> None:
        from src.utils import fonts
        from src.utils.crt_effects import draw_gauge
        total_w = self._repo.get_total_weight()
        bar_rect = pygame.Rect(8, self.height - 22, self.width - 120, 10)
        draw_gauge(
            self.surface, bar_rect, total_w, self._max_weight, self.theme, show_text=False
        )
        font = fonts.get_small()
        label = f"WT: {total_w:.1f}/{self._max_weight:.0f}"
        if total_w > self._max_weight:
            label = "OVER-ENCUMBERED!"
            color = self.theme.ERROR
        else:
            color = self.theme.DIM
        self.surface.blit(font.render(label, True, color), (self.width - 112, self.height - 22))
