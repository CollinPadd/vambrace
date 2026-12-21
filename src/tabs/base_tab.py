"""Abstract base class for all Pip-Boy tabs."""

from __future__ import annotations
import pygame
import logging
from abc import ABC, abstractmethod
from typing import Any

log = logging.getLogger(__name__)


class BaseTab(ABC):
    """All tabs inherit from this. Implement render, handle_input, update."""

    TAB_NAME: str = "BASE"
    SUB_PAGES: list[str] = []

    def __init__(self, display_surface: pygame.Surface, config: dict, theme: Any) -> None:
        self.surface = display_surface
        self.config = config
        self.theme = theme
        self.width = display_surface.get_width()
        self.height = display_surface.get_height()
        self.current_page: int = 0
        self.scroll_offset: int = 0
        self.selected_index: int = 0
        self._dirty: bool = True
        self._init()

    def _init(self) -> None:
        """Override for tab-specific initialization."""

    def mark_dirty(self) -> None:
        self._dirty = True

    def is_dirty(self) -> bool:
        return self._dirty

    def on_enter(self) -> None:
        """Called when this tab becomes active."""
        self.mark_dirty()

    def on_exit(self) -> None:
        """Called when leaving this tab."""

    def next_page(self) -> None:
        if self.SUB_PAGES:
            self.current_page = (self.current_page + 1) % len(self.SUB_PAGES)
            self.scroll_offset = 0
            self.selected_index = 0
            self.mark_dirty()

    def prev_page(self) -> None:
        if self.SUB_PAGES:
            self.current_page = (self.current_page - 1) % len(self.SUB_PAGES)
            self.scroll_offset = 0
            self.selected_index = 0
            self.mark_dirty()

    def set_subpage_by_x(self, x_frac: float) -> None:
        """Select a sub-page directly by tap x-fraction (0.0=left edge, 1.0=right edge)."""
        if not self.SUB_PAGES:
            return
        idx = min(len(self.SUB_PAGES) - 1, int(x_frac * len(self.SUB_PAGES)))
        if idx != self.current_page:
            self.current_page = idx
            self.scroll_offset = 0
            self.selected_index = 0
            self.mark_dirty()

    def scroll_down(self, items_count: int, visible_rows: int) -> None:
        max_offset = max(0, items_count - visible_rows)
        if self.scroll_offset < max_offset:
            self.scroll_offset += 1
            self.mark_dirty()
        if self.selected_index < items_count - 1:
            self.selected_index += 1
            self.mark_dirty()

    def scroll_up(self, items_count: int = 9999) -> None:
        if self.selected_index > 0:
            self.selected_index -= 1
            if self.selected_index < self.scroll_offset:
                self.scroll_offset = max(0, self.scroll_offset - 1)
            self.mark_dirty()

    @abstractmethod
    def render(self) -> None:
        """Draw the tab to self.surface."""

    @abstractmethod
    def handle_input(self, event: pygame.event.Event) -> None:
        """Handle a pygame input event."""

    def update(self, dt: float) -> None:
        """Called each frame with delta time in seconds. Override if needed."""

    def update_theme(self, theme: Any) -> None:
        self.theme = theme
        self.mark_dirty()

    # ── Shared drawing helpers ──────────────────────────────────────────────

    def draw_header(self, title: str, page_name: str = "") -> int:
        """No header row — tab bar already shows active tab. Returns 0."""
        return 0

    def draw_sub_page_bar(self, y: int) -> int:
        """Draw sub-page tabs below the header. Returns y below the bar."""
        if not self.SUB_PAGES:
            return y
        from src.utils import fonts
        font = fonts.get_medium()
        bar_h = 24
        # Top border
        pygame.draw.line(self.surface, self.theme.DIM, (0, y), (self.width, y), 1)
        x = 4
        for i, name in enumerate(self.SUB_PAGES):
            active = i == self.current_page
            color = self.theme.TAB_ACTIVE_FG if active else self.theme.TAB_INACTIVE_FG
            bg = self.theme.TAB_ACTIVE_BG if active else self.theme.BG
            txt = font.render(f" {name} ", True, color, bg)
            self.surface.blit(txt, (x, y + 3))
            x += txt.get_width() + 2
        # Bottom border
        pygame.draw.line(self.surface, self.theme.DIM,
                         (0, y + bar_h), (self.width, y + bar_h), 1)
        return y + bar_h + 6  # 6px breathing room before content

    def draw_list(
        self,
        items: list[str],
        y_start: int,
        row_height: int = 18,
        x_offset: int = 8,
        highlight_selected: bool = True,
    ) -> None:
        """Draw a scrollable list of text strings."""
        from src.utils import fonts
        font = fonts.get_small()
        visible = (self.height - y_start) // row_height
        for i, text in enumerate(items[self.scroll_offset:self.scroll_offset + visible]):
            idx = i + self.scroll_offset
            y = y_start + i * row_height
            is_sel = highlight_selected and idx == self.selected_index
            if is_sel:
                pygame.draw.rect(
                    self.surface, self.theme.SELECTED_BG,
                    pygame.Rect(0, y, self.width, row_height)
                )
                color = self.theme.HIGHLIGHT
            else:
                color = self.theme.PRIMARY
            surf = font.render(text, True, color)
            self.surface.blit(surf, (x_offset, y + 2))

    def draw_section_title(self, text: str, y: int) -> int:
        """Draw a dimmed section heading. Returns y below it."""
        from src.utils import fonts
        font = fonts.get_small()
        surf = font.render(text, True, self.theme.DIM)
        self.surface.blit(surf, (8, y))
        return y + surf.get_height() + 4

    def draw_footer(self, text: str) -> None:
        from src.utils import fonts
        font = fonts.get_small()
        surf = font.render(text, True, self.theme.DIM)
        y = self.height - surf.get_height() - 2
        pygame.draw.line(self.surface, self.theme.DIM, (0, y - 2), (self.width, y - 2), 1)
        self.surface.blit(surf, (4, y))

    def draw_text(self, text: str, x: int, y: int, color=None, size: int = 18) -> None:
        from src.utils import fonts
        font = fonts.get(size)
        c = color if color else self.theme.PRIMARY
        surf = font.render(text, True, c)
        self.surface.blit(surf, (x, y))
