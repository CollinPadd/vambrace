"""STAT tab — Condition, Effects, S.P.E.C.I.A.L."""

from __future__ import annotations
import pygame
import logging
import math
import time
from pathlib import Path
from typing import Any, Optional

from src.tabs.base_tab import BaseTab
from src.utils.crt_effects import draw_gauge

log = logging.getLogger(__name__)

_ASSETS = Path(__file__).parent.parent.parent / "assets"
_VAULT_BOY_IMG  = _ASSETS / "images" / "vault_boy" / "VaultBoy.png"
_VAULT_BOY_POSES = {
    "healthy":  _ASSETS / "images" / "vault_boy" / "VaultBoy.png",
    "aim":      _ASSETS / "images" / "vault_boy" / "pipboy-aim.png",
    "gun":      _ASSETS / "images" / "vault_boy" / "pipboy-gun.png",
    "helmet":   _ASSETS / "images" / "vault_boy" / "pipboy-helmet.png",
    "nuclear":  _ASSETS / "images" / "vault_boy" / "pipboy-nuclear.png",
    "shield":   _ASSETS / "images" / "vault_boy" / "pipboy-shield.png",
    "voltage":  _ASSETS / "images" / "vault_boy" / "pipboy-voltage.png",
}

VAULT_BOY_ASCII = [
    "    .---.    ",
    "   /     \\   ",
    "  | () () |  ",
    "   \\  ^  /   ",
    "    |||||    ",
    "  .-|||||-.  ",
    " / |||||||  \\",
    "| ||||||||| |",
    " \\ |     | / ",
    "   |     |   ",
    "   '-----'   ",
]

_img_cache: dict[str, Optional[pygame.Surface]] = {}

SPECIAL_ATTRS = [
    ("S", "STRENGTH",     7),
    ("P", "PERCEPTION",   6),
    ("E", "ENDURANCE",    8),
    ("C", "CHARISMA",     5),
    ("I", "INTELLIGENCE", 9),
    ("A", "AGILITY",      7),
    ("L", "LUCK",         6),
]


class StatTab(BaseTab):
    TAB_NAME = "STAT"
    SUB_PAGES = ["CONDITION", "EFFECTS", "S.P.E.C.I.A.L"]

    def _load_vaultboy(self, pose: str = "healthy") -> Optional[pygame.Surface]:
        if pose in _img_cache:
            return _img_cache[pose]
        path = _VAULT_BOY_POSES.get(pose, _VAULT_BOY_IMG)
        surf = None
        if path.exists():
            try:
                raw = pygame.image.load(str(path)).convert_alpha()
                # Tint to Pip-Boy green
                tinted = pygame.Surface(raw.get_size(), pygame.SRCALPHA)
                tinted.fill((0, 0, 0, 0))
                for x in range(raw.get_width()):
                    for y in range(raw.get_height()):
                        r, g, b, a = raw.get_at((x, y))
                        lum = (r + g + b) // 3
                        tinted.set_at((x, y), (0, min(255, lum + 60), 0, a))
                target_h = 130
                scale = target_h / raw.get_height()
                w = int(raw.get_width() * scale)
                surf = pygame.transform.smoothscale(tinted, (w, target_h))
            except Exception as e:
                log.warning("VaultBoy image load failed (%s): %s", pose, e)
        _img_cache[pose] = surf
        return surf

    def _init(self) -> None:
        self._hp = 85
        self._max_hp = 100
        self._rad = 12
        self._max_rad = 100
        self._limb_damage: dict[str, float] = {
            "HEAD": 0, "TORSO": 5, "L ARM": 0, "R ARM": 0,
            "L LEG": 15, "R LEG": 0
        }
        self._effects: list[dict] = [
            {"name": "WELL RESTED", "duration": "8:00 remaining", "positive": True},
            {"name": "DEHYDRATED",  "duration": "Active",          "positive": False},
        ]
        self._pulse = 0.0
        self._blink_state = True
        self._blink_timer = 0.0

    def update(self, dt: float) -> None:
        self._pulse = (self._pulse + dt * 2) % (2 * math.pi)
        self._blink_timer += dt
        if self._blink_timer >= 0.6:
            self._blink_timer = 0.0
            self._blink_state = not self._blink_state
        self.mark_dirty()

    def handle_input(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LEFT:
                self.prev_page()
            elif event.key == pygame.K_RIGHT:
                self.next_page()

    def render(self) -> None:
        self.surface.fill(self.theme.BG)
        y = self.draw_header("STAT", self.SUB_PAGES[self.current_page])
        y = self.draw_sub_page_bar(y)
        if self.current_page == 0:
            self._render_condition(y)
        elif self.current_page == 1:
            self._render_effects(y)
        else:
            self._render_special(y)
        self._dirty = False

    def _render_condition(self, y: int) -> None:
        from src.utils import fonts

        # Choose pose based on HP
        pose = "healthy" if self._hp >= 60 else ("shield" if self._hp >= 30 else "nuclear")
        vb_surf = self._load_vaultboy(pose)

        if vb_surf:
            # Subtle pulse glow
            alpha = int(200 + 55 * math.sin(self._pulse))
            vb_surf.set_alpha(alpha)
            self.surface.blit(vb_surf, (4, y))
        else:
            # ASCII fallback
            vb_font = fonts.get(13)
            pulse_alpha = int(200 + 55 * math.sin(self._pulse))
            for i, line in enumerate(VAULT_BOY_ASCII):
                color = (
                    min(255, int(self.theme.PRIMARY[0] * pulse_alpha / 255)),
                    min(255, int(self.theme.PRIMARY[1] * pulse_alpha / 255)),
                    min(255, int(self.theme.PRIMARY[2] * pulse_alpha / 255)),
                )
                surf = vb_font.render(line, True, color)
                self.surface.blit(surf, (4, y + i * 14))

        # HP / RAD gauges on the right
        gx = 160
        font_med = fonts.get_medium()

        self.surface.blit(font_med.render("HP", True, self.theme.PRIMARY), (gx, y))
        draw_gauge(
            self.surface,
            pygame.Rect(gx, y + 18, 180, 14),
            self._hp, self._max_hp, self.theme,
            label=f"{self._hp}/{self._max_hp}",
            show_text=False,
        )
        hp_txt = fonts.get_small().render(f"{self._hp} / {self._max_hp}", True, self.theme.DIM)
        self.surface.blit(hp_txt, (gx + 185, y + 19))

        y2 = y + 42
        self.surface.blit(font_med.render("RAD", True, self.theme.WARNING), (gx, y2))
        draw_gauge(
            self.surface,
            pygame.Rect(gx, y2 + 18, 180, 14),
            self._rad, self._max_rad, self.theme,
            show_text=False,
        )

        # Limb status
        y3 = y2 + 50
        self.surface.blit(fonts.get_medium().render("LIMB STATUS", True, self.theme.DIM), (gx, y3))
        y3 += 20
        font_s = fonts.get_small()
        for limb, dmg in self._limb_damage.items():
            color = self.theme.ERROR if dmg > 50 else (self.theme.WARNING if dmg > 0 else self.theme.PRIMARY)
            txt = font_s.render(f"{limb:<8} {int(100-dmg):3}%", True, color)
            self.surface.blit(txt, (gx, y3))
            y3 += 16

        # Equipped items brief
        self._render_equipped_brief(y + 180)

    def _render_equipped_brief(self, y: int) -> None:
        from src.utils import fonts
        font = fonts.get_small()
        self.surface.blit(font.render("EQUIPPED", True, self.theme.DIM), (4, y))
        y += 16
        max_rows = max(1, (self.height - y - 4) // 15)
        try:
            from src.utils.db import get_connection
            from src.models.equipment import EquipmentManager
            mgr = EquipmentManager(get_connection())
            slots = mgr.get_all_slots()
            for slot in list(slots)[:max_rows]:
                label = f"{slot.label:<10} {slot.display}"
                color = self.theme.PRIMARY if slot.item_id else self.theme.DIM
                self.surface.blit(font.render(label, True, color), (4, y))
                y += 15
        except Exception:
            self.surface.blit(font.render("-- NO DATA --", True, self.theme.DIM), (4, y))

    def _render_effects(self, y: int) -> None:
        from src.utils import fonts
        font_m = fonts.get_medium()
        font_s = fonts.get_small()

        if not self._effects:
            msg = font_m.render("NO ACTIVE EFFECTS", True, self.theme.DIM)
            self.surface.blit(msg, (self.width // 2 - msg.get_width() // 2, y + 60))
            return

        for eff in self._effects:
            positive = eff["positive"]
            color = self.theme.PRIMARY if positive else self.theme.ERROR
            border = self.theme.PRIMARY if positive else self.theme.ERROR
            sym = "[+]" if positive else "[-]"
            card_h = 52
            card = pygame.Rect(8, y, self.width - 16, card_h)
            # Slightly tinted card background
            bg_surf = pygame.Surface((card.width, card.height), pygame.SRCALPHA)
            bg_surf.fill((*self.theme.SELECTED_BG, 180) if hasattr(self.theme.SELECTED_BG, '__len__') else (0, 40, 0, 180))
            self.surface.blit(bg_surf, card.topleft)
            pygame.draw.rect(self.surface, border, card, 1)
            # Effect name
            self.surface.blit(font_m.render(f"{sym} {eff['name']}", True, color), (16, y + 8))
            # Duration on the right
            dur_surf = font_s.render(eff["duration"], True, self.theme.DIM)
            self.surface.blit(dur_surf, (self.width - dur_surf.get_width() - 16, y + 11))
            # Subtle bottom divider inside card
            pygame.draw.line(self.surface, border,
                             (16, y + card_h - 8), (self.width - 16, y + card_h - 8), 1)
            y += card_h + 8

    def _render_special(self, y: int) -> None:
        from src.utils import fonts
        font_l = fonts.get_large()
        font_m = fonts.get_medium()
        font_s = fonts.get_small()

        title = font_l.render("S.P.E.C.I.A.L.", True, self.theme.PRIMARY)
        self.surface.blit(title, (self.width // 2 - title.get_width() // 2, y))
        y += 36

        row_h = (self.height - y) // len(SPECIAL_ATTRS)
        row_h = max(28, min(34, row_h))
        for letter, name, val in SPECIAL_ATTRS:
            # Letter badge
            badge = font_l.render(letter, True, self.theme.HIGHLIGHT)
            self.surface.blit(badge, (8, y + (row_h - badge.get_height()) // 2))
            # Full name
            self.surface.blit(font_m.render(name, True, self.theme.PRIMARY), (38, y + (row_h - 18) // 2))
            # Pips (filled/empty circles) — 10 pips
            pip_x = 210
            pip_y = y + row_h // 2
            for p in range(10):
                filled = p < val
                col = self.theme.GAUGE_FG if filled else self.theme.GAUGE_BG
                pygame.draw.circle(self.surface, col, (pip_x + p * 18, pip_y), 7)
                pygame.draw.circle(self.surface, self.theme.GAUGE_BORDER, (pip_x + p * 18, pip_y), 7, 1)
            # Numeric value
            self.surface.blit(
                font_m.render(str(val), True, self.theme.HIGHLIGHT),
                (pip_x + 10 * 18 + 4, y + (row_h - 18) // 2)
            )
            # Thin divider
            pygame.draw.line(self.surface, (0, 30, 0), (0, y + row_h - 1), (self.width, y + row_h - 1), 1)
            y += row_h
