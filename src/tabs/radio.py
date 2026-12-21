"""RADIO tab — internet streams and local Pip-Boy music.
Radio streaming uses mpg123/mpv subprocess (pattern from qwindelzorf/raspipboy).
"""

from __future__ import annotations
import pygame
import subprocess
import threading
import logging
import json
import math
import time
import os
from pathlib import Path
from typing import Optional

from src.tabs.base_tab import BaseTab

log = logging.getLogger(__name__)

STATIONS_FILE = Path(__file__).parent.parent.parent / "assets" / "radio" / "stations.json"
LOCAL_MUSIC_DIR = Path(__file__).parent.parent.parent / "assets" / "radio"

PLAYERS = ["mpg123", "mpv", "vlc", "mplayer"]


class RadioPlayer:
    """Subprocess-based audio streamer. Works on both Pi and desktop (with mpv/mpg123)."""

    def __init__(self) -> None:
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        self._current_url: str = ""
        self._playing = False
        self._player_bin: Optional[str] = self._find_player()

    def _find_player(self) -> Optional[str]:
        for player in PLAYERS:
            try:
                subprocess.run(
                    [player, "--version"],
                    capture_output=True, timeout=2
                )
                log.info("Radio player: %s", player)
                return player
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        log.warning("No audio player found. Install mpg123 or mpv.")
        return None

    def _build_cmd(self, url: str) -> list[str]:
        p = self._player_bin
        if p == "mpg123":
            return ["mpg123", "-q", url]
        elif p == "mpv":
            return ["mpv", "--no-video", "--quiet", url]
        elif p == "vlc":
            return ["vlc", "--intf", "dummy", "--quiet", url]
        elif p == "mplayer":
            return ["mplayer", "-quiet", url]
        return []

    def play(self, url: str) -> bool:
        if not self._player_bin:
            return False
        self.stop()
        cmd = self._build_cmd(url)
        if not cmd:
            return False
        try:
            with self._lock:
                self._proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            self._current_url = url
            self._playing = True
            log.info("Playing: %s", url)
            return True
        except Exception as e:
            log.error("Radio play error: %s", e)
            return False

    def stop(self) -> None:
        with self._lock:
            if self._proc and self._proc.poll() is None:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
            self._proc = None
        self._playing = False
        self._current_url = ""

    @property
    def is_playing(self) -> bool:
        with self._lock:
            if self._proc and self._proc.poll() is not None:
                self._playing = False
        return self._playing

    @property
    def current_url(self) -> str:
        return self._current_url


_player = RadioPlayer()


class RadioTab(BaseTab):
    TAB_NAME = "RADIO"
    SUB_PAGES = ["STATIONS", "NOW PLAYING", "PIP-BOY RADIO"]

    def _init(self) -> None:
        self._stations = self._load_stations()
        self._local_files = self._scan_local()
        self._now_playing_name = ""
        self._vis_phase = 0.0
        self._static_bars = [0.0] * 20
        self._vol = self.config.get("audio", {}).get("radio_volume", 60)

    def _load_stations(self) -> list[dict]:
        if STATIONS_FILE.exists():
            try:
                with open(STATIONS_FILE) as f:
                    return json.load(f)
            except Exception as e:
                log.error("stations.json load error: %s", e)
        return []

    def _scan_local(self) -> list[Path]:
        exts = {".ogg", ".mp3", ".flac", ".wav"}
        return [p for p in LOCAL_MUSIC_DIR.iterdir() if p.suffix.lower() in exts]

    def update(self, dt: float) -> None:
        self._vis_phase = (self._vis_phase + dt * 3) % (2 * math.pi)
        for i in range(len(self._static_bars)):
            target = abs(math.sin(self._vis_phase + i * 0.4)) * 0.8
            self._static_bars[i] += (target - self._static_bars[i]) * 0.3
        self.mark_dirty()

    def handle_input(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_LEFT:
            self.prev_page()
        elif event.key == pygame.K_RIGHT:
            self.next_page()
        elif event.key == pygame.K_UP:
            if self.current_page == 0:
                self.scroll_up(len(self._stations))
            elif self.current_page == 2:
                self.scroll_up(len(self._local_files))
        elif event.key == pygame.K_DOWN:
            if self.current_page == 0:
                self.scroll_down(len(self._stations), self._visible_rows())
            elif self.current_page == 2:
                self.scroll_down(len(self._local_files), self._visible_rows())
        elif event.key == pygame.K_RETURN:
            self._activate_selected()
        elif event.key == pygame.K_s:
            _player.stop()
            self._now_playing_name = ""
            self.mark_dirty()
        elif event.key == pygame.K_EQUALS or event.key == pygame.K_PLUS:
            self._vol = min(100, self._vol + 5)
        elif event.key == pygame.K_MINUS:
            self._vol = max(0, self._vol - 5)

    def _visible_rows(self) -> int:
        return (self.height - 80) // 22

    def _activate_selected(self) -> None:
        if self.current_page == 0:
            if not self._stations or self.selected_index >= len(self._stations):
                return
            sta = self._stations[self.selected_index]
            if _player.play(sta["url"]):
                self._now_playing_name = sta["name"]
                self.current_page = 1
        elif self.current_page == 2:
            if not self._local_files or self.selected_index >= len(self._local_files):
                return
            f = self._local_files[self.selected_index]
            if _player.play(str(f)):
                self._now_playing_name = f.stem
                self.current_page = 1

    def render(self) -> None:
        self.surface.fill(self.theme.BG)
        y = self.draw_header("RADIO", self.SUB_PAGES[self.current_page])
        y = self.draw_sub_page_bar(y)

        if self.current_page == 0:
            self._render_stations(y)
        elif self.current_page == 1:
            self._render_now_playing(y)
        else:
            self._render_local(y)
        self._dirty = False

    def _render_stations(self, y: int) -> None:
        from src.utils import fonts
        font = fonts.get_small()
        if not self._stations:
            self.surface.blit(
                font.render("NO STATIONS CONFIGURED", True, self.theme.DIM), (8, y + 30)
            )
            self.surface.blit(
                font.render("Edit assets/radio/stations.json", True, self.theme.DIM), (8, y + 50)
            )
            return

        row_h = 22
        visible = self._visible_rows()
        for i, sta in enumerate(self._stations[self.scroll_offset:self.scroll_offset + visible]):
            idx = i + self.scroll_offset
            row_y = y + i * row_h
            is_sel = idx == self.selected_index
            is_playing = _player.is_playing and sta["name"] == self._now_playing_name

            if is_sel:
                pygame.draw.rect(self.surface, self.theme.SELECTED_BG,
                                 pygame.Rect(0, row_y, self.width, row_h))

            color = self.theme.HIGHLIGHT if is_sel else self.theme.PRIMARY
            prefix = ">> " if is_playing else "   "
            name = sta["name"][:40]
            self.surface.blit(font.render(f"{prefix}{name}", True, color), (8, row_y + 3))
            genre = sta.get("genre", "")[:15]
            self.surface.blit(
                font.render(genre, True, self.theme.DIM), (self.width - 100, row_y + 3)
            )
        self.draw_footer("[ENTER] PLAY  [S] STOP  [+/-] VOLUME")

    def _render_now_playing(self, y: int) -> None:
        from src.utils import fonts
        font_l = fonts.get_large()
        font_m = fonts.get_medium()
        font_s = fonts.get_small()

        cy = y + 20
        if _player.is_playing:
            status = ">> ON AIR"
            color = self.theme.PRIMARY
        else:
            status = "-- OFF AIR --"
            color = self.theme.DIM

        self.surface.blit(font_s.render(status, True, color), (8, cy))
        cy += 22

        name = self._now_playing_name or "NOTHING PLAYING"
        self.surface.blit(font_l.render(name[:28].upper(), True, self.theme.PRIMARY), (8, cy))
        cy += 40

        # Volume display
        self.surface.blit(font_s.render(f"VOLUME: {self._vol}%", True, self.theme.DIM), (8, cy))
        vol_rect = pygame.Rect(100, cy + 2, 200, 10)
        pygame.draw.rect(self.surface, self.theme.GAUGE_BG, vol_rect)
        pygame.draw.rect(self.surface, self.theme.GAUGE_BORDER, vol_rect, 1)
        fill = int(vol_rect.width * self._vol / 100)
        pygame.draw.rect(self.surface, self.theme.GAUGE_FG,
                         pygame.Rect(vol_rect.x + 1, vol_rect.y + 1, fill - 2, vol_rect.height - 2))
        cy += 24

        # Visualizer bars
        if _player.is_playing:
            bar_w = 14
            bar_gap = 4
            total_w = len(self._static_bars) * (bar_w + bar_gap)
            bx = (self.width - total_w) // 2
            max_h = 60
            base_y = cy + max_h
            for i, val in enumerate(self._static_bars):
                h = max(2, int(val * max_h))
                rect = pygame.Rect(bx + i * (bar_w + bar_gap), base_y - h, bar_w, h)
                alpha = int(180 + 75 * val)
                c = tuple(min(255, int(ch * alpha / 255)) for ch in self.theme.PRIMARY)
                pygame.draw.rect(self.surface, c, rect)
            cy = base_y + 8

        self.draw_footer("[S] STOP  [1] STATIONS  [3] LOCAL FILES")

    def _render_local(self, y: int) -> None:
        from src.utils import fonts
        font = fonts.get_small()

        if not self._local_files:
            self.surface.blit(
                font.render("NO LOCAL FILES", True, self.theme.DIM), (8, y + 30)
            )
            self.surface.blit(
                font.render("Add .ogg/.mp3 to assets/radio/", True, self.theme.DIM), (8, y + 50)
            )
            return

        row_h = 22
        visible = self._visible_rows()
        for i, f in enumerate(self._local_files[self.scroll_offset:self.scroll_offset + visible]):
            idx = i + self.scroll_offset
            row_y = y + i * row_h
            is_sel = idx == self.selected_index
            is_playing = _player.is_playing and f.stem == self._now_playing_name

            if is_sel:
                pygame.draw.rect(self.surface, self.theme.SELECTED_BG,
                                 pygame.Rect(0, row_y, self.width, row_h))

            color = self.theme.HIGHLIGHT if is_sel else self.theme.PRIMARY
            prefix = ">> " if is_playing else "   "
            self.surface.blit(
                font.render(f"{prefix}{f.stem[:44]}", True, color), (8, row_y + 3)
            )
            self.surface.blit(
                font.render(f.suffix.upper()[1:], True, self.theme.DIM),
                (self.width - 50, row_y + 3)
            )
        self.draw_footer("[ENTER] PLAY  [S] STOP")

    def cleanup(self) -> None:
        _player.stop()
