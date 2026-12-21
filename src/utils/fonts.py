"""Font loader — resolves Pip-Boy-style monospace fonts with fallback chain."""

import pygame
import logging
from pathlib import Path

log = logging.getLogger(__name__)

_ASSETS_DIR = Path(__file__).parent.parent.parent / "assets" / "fonts"
_PREFERRED = ["ShareTechMono-Regular.ttf", "Monofonto.ttf", "VT323-Regular.ttf"]
_FALLBACK_SYSTEM = ["courier new", "courier", "monospace", "freemono"]

_cache: dict[tuple[str, int], pygame.font.Font] = {}


def _resolve_font_path() -> str | None:
    for name in _PREFERRED:
        p = _ASSETS_DIR / name
        if p.exists():
            return str(p)
    return None


_font_path: str | None = None


def _get_font_path() -> str | None:
    global _font_path
    if _font_path is None:
        _font_path = _resolve_font_path()
    return _font_path


def get(size: int, bold: bool = False) -> pygame.font.Font:
    key = (f"{'b' if bold else 'r'}", size)
    if key in _cache:
        return _cache[key]

    path = _get_font_path()
    font: pygame.font.Font | None = None

    if path:
        try:
            font = pygame.font.Font(path, size)
        except Exception as e:
            log.warning("Failed to load font file %s: %s", path, e)

    if font is None:
        for name in _FALLBACK_SYSTEM:
            try:
                font = pygame.font.SysFont(name, size, bold=bold)
                log.debug("Using system font: %s", name)
                break
            except Exception:
                continue

    if font is None:
        font = pygame.font.Font(None, size)
        log.warning("Using pygame default font at size %d", size)

    _cache[key] = font
    return font


def get_small() -> pygame.font.Font:
    return get(14)

def get_medium() -> pygame.font.Font:
    return get(18)

def get_large() -> pygame.font.Font:
    return get(24)

def get_title() -> pygame.font.Font:
    return get(32)

def get_huge() -> pygame.font.Font:
    return get(48)
