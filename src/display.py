"""Display manager — pygame surface, CRT post-processing, tab bar, boot animation."""

from __future__ import annotations
import pygame
import logging
import time
import os
from typing import Any, Optional

from src.utils.crt_effects import CRTRenderer
from src.utils import fonts

log = logging.getLogger(__name__)

MOCK_GPIO = os.environ.get("MOCK_GPIO", "1") == "1"

TAB_NAMES = ["STAT", "INV", "DATA", "MAP", "RADIO"]
TAB_BAR_HEIGHT = 37

_FB_DEVICE = "/dev/fb0"


class DisplayManager:
    """Owns the pygame window/framebuffer and orchestrates rendering."""

    def __init__(self, config: dict, theme: Any) -> None:
        self._config = config
        self.theme = theme
        disp_cfg = config.get("display", {})
        self.width: int = disp_cfg.get("width", 480)
        self.height: int = disp_cfg.get("height", 320)
        self.fps: int = disp_cfg.get("fps", 30)
        self.fullscreen: bool = disp_cfg.get("fullscreen", False) and not MOCK_GPIO

        self._fb_fd: Optional[object] = None
        self._screen: pygame.Surface = self._init_display()
        self._tab_surface = pygame.Surface((self.width, self.height - TAB_BAR_HEIGHT))
        self._crt = CRTRenderer(self.width, self.height, theme)
        self._clock = pygame.time.Clock()

        self._active_tab = 0
        self._battery_pct = 100.0
        self._torch_on = False

        log.info("Display %dx%d @ %dfps (%s)",
                 self.width, self.height, self.fps,
                 "fullscreen" if self.fullscreen else "windowed")

    def _init_display(self) -> pygame.Surface:
        if not MOCK_GPIO:
            os.environ["SDL_VIDEODRIVER"] = "offscreen"
            os.environ.setdefault("SDL_NOMOUSE", "1")
            try:
                self._fb_fd = open(_FB_DEVICE, "wb")
                log.info("Opened %s for direct framebuffer writes", _FB_DEVICE)
            except Exception as e:
                log.error("Cannot open %s: %s", _FB_DEVICE, e)
        flags = 0
        screen = pygame.display.set_mode((self.width, self.height), flags)
        pygame.display.set_caption("PIP-BOY 3000")
        return screen

    def _flush_fb(self) -> None:
        if self._fb_fd is None:
            return
        try:
            import numpy as np
            raw = pygame.image.tobytes(self._screen, "RGBX")
            arr = np.frombuffer(raw, dtype=np.uint8).reshape((self.height, self.width, 4))
            # Display is 480×800 portrait; rotate landscape content 90° CW to fill it
            rotated = np.rot90(arr, k=3)  # (480,800,4) → (800,480,4)
            bgra = np.ascontiguousarray(rotated[:, :, [2, 1, 0, 3]])
            self._fb_fd.seek(0)
            self._fb_fd.write(bgra.tobytes())
            self._fb_fd.flush()
        except Exception as e:
            log.warning("fb flush error: %s", e)

    def tick(self) -> float:
        return self._clock.tick(self.fps) / 1000.0

    def update_theme(self, theme: Any) -> None:
        self.theme = theme
        self._crt.update_theme(theme)

    def set_battery(self, pct: float) -> None:
        self._battery_pct = pct

    def set_torch(self, state: bool) -> None:
        self._torch_on = state

    # ── Boot animation ──────────────────────────────────────────────────────

    def play_boot_animation(self) -> None:
        """Blocking Vault-Tec boot splash."""
        start = time.time()
        vault_lines = [
            "ROBCO INDUSTRIES (TM) TERMLINK PROTOCOL",
            "VAULT-TEC UNIFIED OS v3.0.2",
            "",
            "COPYRIGHT 2075-2077 ROBCO INDUSTRIES",
            "  -LICENSED FOR USE IN VAULTS-",
            "",
            "INITIALIZING SYSTEMS...",
        ]
        boot_items = [
            ("DISPLAY SUBSYSTEM",   0.3),
            ("INPUT CONTROLLER",    0.5),
            ("DATABASE ENGINE",     0.8),
            ("INVENTORY MODULE",    1.0),
            ("RADIO SUBSYSTEM",     1.3),
            ("MAP ENGINE",          1.6),
            ("FLASK API SERVER",    1.9),
            ("SYNCHRONIZATION",     2.2),
        ]

        font_l = fonts.get_large()
        font_s = fonts.get_small()

        while True:
            elapsed = time.time() - start
            self._screen.fill(self.theme.BG)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.KEYDOWN:
                    return

            y = 20
            for line in vault_lines:
                char_count = min(len(line), int(elapsed * 40))
                surf = font_s.render(line[:char_count], True, self.theme.PRIMARY)
                self._screen.blit(surf, (16, y))
                y += 14

            for text, t in boot_items:
                if elapsed >= t:
                    done = elapsed > t + 0.2
                    status = "[ OK ]" if done else "[    ]"
                    color = self.theme.PRIMARY if done else self.theme.DIM
                    surf = font_s.render(f"  {status}  {text}", True, color)
                    self._screen.blit(surf, (16, y))
                    y += 14

            if elapsed >= 2.6:
                y += 18
                msg = "SYNCHRONIZATION COMPLETE"
                s = font_l.render(msg, True, self.theme.HIGHLIGHT)
                self._screen.blit(s, (self.width // 2 - s.get_width() // 2,
                                      min(y, self.height - 40)))

            self._crt.apply(self._screen)
            pygame.display.flip()
            self._flush_fb()

            if elapsed >= 3.2:
                break
            self._clock.tick(30)

    # ── Main frame rendering ────────────────────────────────────────────────

    def begin_frame(self) -> pygame.Surface:
        self._tab_surface.fill(self.theme.BG)
        return self._tab_surface

    def end_frame(self, tab_surface: pygame.Surface, active_tab: int) -> None:
        self._screen.fill(self.theme.BG)
        self._draw_tab_bar(active_tab)
        self._screen.blit(tab_surface, (0, TAB_BAR_HEIGHT))
        self._draw_status_bar()
        self._crt.apply(self._screen)
        pygame.display.flip()
        self._flush_fb()

    def trigger_transition(self, direction: int) -> None:
        self._crt.trigger_glitch(self._screen, intensity=4)

    def _draw_tab_bar(self, active_tab: int) -> None:
        font = fonts.get(18)
        pygame.draw.rect(self._screen, self.theme.BG,
                         pygame.Rect(0, 0, self.width, TAB_BAR_HEIGHT))
        x = 0
        for i, name in enumerate(TAB_NAMES):
            w = self.width // len(TAB_NAMES)
            rect = pygame.Rect(x, 0, w, TAB_BAR_HEIGHT)
            is_active = i == active_tab
            bg = self.theme.TAB_ACTIVE_BG if is_active else self.theme.BG
            fg = self.theme.TAB_ACTIVE_FG if is_active else self.theme.TAB_INACTIVE_FG
            pygame.draw.rect(self._screen, bg, rect)
            if is_active:
                pygame.draw.rect(self._screen, self.theme.PRIMARY, rect, 1)
            lx = x + (w - font.size(name)[0]) // 2
            ly = (TAB_BAR_HEIGHT - font.size(name)[1]) // 2
            if is_active:
                outline = font.render(name, True, (0, 0, 0))
                for ox, oy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    self._screen.blit(outline, (lx + ox, ly + oy))
            label = font.render(name, True, fg)
            self._screen.blit(label, (lx, ly))
            x += w

    def _draw_status_bar(self) -> None:
        from src.utils import fonts as fnt
        font = fnt.get_small()
        y = self.height - 1
        bat_color = (
            self.theme.ERROR if self._battery_pct < 15 else
            self.theme.WARNING if self._battery_pct < 30 else
            self.theme.DIM
        )
        bat = font.render(f"BAT:{self._battery_pct:.0f}%", True, bat_color)
        self._screen.blit(bat, (self.width - bat.get_width() - 2, y - bat.get_height()))
        if self._torch_on:
            torch = font.render("[TORCH]", True, self.theme.WARNING)
            self._screen.blit(torch, (2, y - torch.get_height()))

    @property
    def surface_screen(self) -> pygame.Surface:
        return self._screen

    def cleanup(self) -> None:
        if self._fb_fd:
            self._fb_fd.close()
        pygame.display.quit()
