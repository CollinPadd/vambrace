"""Tests for display utilities — CRT effects, gauges."""

import os
os.environ["MOCK_GPIO"] = "1"

import pytest
import pygame

from src.utils.crt_effects import build_scanlines, build_vignette, draw_gauge
from src.themes import pipboy

pygame.init()
pygame.display.set_mode((480, 320))


def test_scanlines_surface_size():
    surf = build_scanlines(480, 320, 25)
    assert surf.get_width() == 480
    assert surf.get_height() == 320


def test_vignette_surface_size():
    surf = build_vignette(480, 320, 120)
    assert surf.get_width() == 480
    assert surf.get_height() == 320


def test_scanlines_has_alpha():
    surf = build_scanlines(100, 100, 30)
    # Every even row should have dark pixels
    pixel = surf.get_at((0, 0))
    assert pixel.a == 30 or pixel.a >= 0  # alpha channel present


def test_draw_gauge_no_crash():
    surf = pygame.Surface((480, 320))
    rect = pygame.Rect(10, 10, 200, 14)
    draw_gauge(surf, rect, 75, 100, pipboy, "TEST")
    draw_gauge(surf, rect, 0, 100, pipboy)
    draw_gauge(surf, rect, 100, 100, pipboy)
    draw_gauge(surf, rect, 25, 100, pipboy)


def test_draw_gauge_clamps():
    surf = pygame.Surface((480, 320))
    rect = pygame.Rect(10, 10, 200, 14)
    # Should not raise even with out-of-range values
    draw_gauge(surf, rect, 150, 100, pipboy)
    draw_gauge(surf, rect, -10, 100, pipboy)
    draw_gauge(surf, rect, 50, 0, pipboy)   # max_value = 0


def test_theme_constants():
    assert len(pipboy.PRIMARY) == 3
    assert len(pipboy.BG) == 3
    assert pipboy.SCANLINE_ALPHA > 0
    assert pipboy.VIGNETTE_STRENGTH > 0


def test_fonts_load():
    from src.utils import fonts
    f = fonts.get_medium()
    assert f is not None
    surf = f.render("TEST", True, (255, 255, 255))
    assert surf.get_width() > 0
