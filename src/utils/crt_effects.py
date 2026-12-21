"""CRT visual effects: scanlines, vignette, flicker, glitch."""

import pygame
import random
import time
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.themes import pipboy as Theme

log = logging.getLogger(__name__)

_scanline_surface: pygame.Surface | None = None
_vignette_surface: pygame.Surface | None = None


def build_scanlines(width: int, height: int, alpha: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    for y in range(0, height, 2):
        pygame.draw.line(surf, (0, 0, 0, alpha), (0, y), (width, y))
    return surf


def build_vignette(width: int, height: int, strength: int) -> pygame.Surface:
    surf = pygame.Surface((width, height), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    cx, cy = width // 2, height // 2
    max_dist = (cx ** 2 + cy ** 2) ** 0.5
    step = 4
    for y in range(0, height, step):
        for x in range(0, width, step):
            dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            ratio = dist / max_dist
            alpha = int(ratio ** 2.2 * strength)
            alpha = min(255, alpha)
            pygame.draw.rect(surf, (0, 0, 0, alpha), (x, y, step, step))
    return surf


class CRTRenderer:
    """Applies CRT post-processing effects to the display surface."""

    def __init__(self, width: int, height: int, theme) -> None:
        self.width = width
        self.height = height
        self.theme = theme
        self._scanlines = build_scanlines(width, height, theme.SCANLINE_ALPHA)
        self._vignette = build_vignette(width, height, theme.VIGNETTE_STRENGTH)
        self._flicker_end = 0.0
        self._next_flicker = time.time() + self._rand_flicker_interval()
        self._glitch_lines: list[tuple[int, int, int]] = []  # (y, offset, ttl_frames)
        self._glitch_timer = 0

    def _rand_flicker_interval(self) -> float:
        return self.theme.FLICKER_INTERVAL_MS / 1000 * random.uniform(0.5, 1.5)

    def update_theme(self, theme) -> None:
        self.theme = theme
        self._scanlines = build_scanlines(self.width, self.height, theme.SCANLINE_ALPHA)
        self._vignette = build_vignette(self.width, self.height, theme.VIGNETTE_STRENGTH)

    def apply(self, surface: pygame.Surface) -> None:
        now = time.time()

        # Flicker
        if now >= self._next_flicker and self._flicker_end == 0.0:
            self._flicker_end = now + self.theme.FLICKER_DURATION_MS / 1000
            self._next_flicker = self._flicker_end + self._rand_flicker_interval()

        if self._flicker_end > 0.0:
            if now < self._flicker_end:
                flicker = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
                flicker.fill((255, 255, 255, self.theme.FLICKER_ALPHA))
                surface.blit(flicker, (0, 0))
            else:
                self._flicker_end = 0.0

        # Scanlines
        surface.blit(self._scanlines, (0, 0))

        # Vignette
        surface.blit(self._vignette, (0, 0))

    def trigger_glitch(self, surface: pygame.Surface, intensity: int = 3) -> None:
        """Brief horizontal glitch lines — call on tab switch."""
        for _ in range(intensity):
            y = random.randint(0, self.height - 1)
            offset = random.randint(-8, 8)
            h = random.randint(1, 3)
            region = surface.subsurface(pygame.Rect(0, y, self.width, min(h, self.height - y)))
            temp = region.copy()
            dest_x = offset
            dest_rect = pygame.Rect(dest_x, y, self.width, h)
            try:
                surface.blit(temp, dest_rect)
            except Exception:
                pass


def draw_gauge(
    surface: pygame.Surface,
    rect: pygame.Rect,
    value: float,
    max_value: float,
    theme,
    label: str = "",
    show_text: bool = True,
) -> None:
    """Draw a Pip-Boy style horizontal gauge bar."""
    pygame.draw.rect(surface, theme.GAUGE_BG, rect)
    pygame.draw.rect(surface, theme.GAUGE_BORDER, rect, 1)

    fill_w = int(rect.width * min(1.0, max(0.0, value / max_value))) if max_value > 0 else 0
    if fill_w > 0:
        fill_rect = pygame.Rect(rect.x + 1, rect.y + 1, fill_w - 2, rect.height - 2)
        color = theme.HP_HIGH if value / max_value > 0.5 else (
            theme.HP_MID if value / max_value > 0.25 else theme.HP_LOW
        )
        pygame.draw.rect(surface, color, fill_rect)

    if show_text and label:
        from src.utils import fonts
        font = fonts.get_small()
        txt = font.render(f"{label}: {int(value)}/{int(max_value)}", True, theme.PRIMARY)
        surface.blit(txt, (rect.x, rect.y - 16))
