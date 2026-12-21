"""MAP tab — Local Map, World Map, Fast Travel."""

from __future__ import annotations
import pygame
import logging
import math
import time
from typing import Any, Optional

from src.tabs.base_tab import BaseTab
from src.utils.db import get_connection

log = logging.getLogger(__name__)


class MapTab(BaseTab):
    TAB_NAME = "MAP"
    SUB_PAGES = ["LOCAL MAP", "WORLD MAP", "FAST TRAVEL"]

    # Default home position — Anacortes Airport, WA
    DEFAULT_LAT = 48.4975
    DEFAULT_LON = -122.6617

    # Skagit Valley landmarks for world map (lat, lon, name)
    SKAGIT_LANDMARKS = [
        (48.5168, -122.6126, "ANACORTES"),
        (48.4200, -122.3264, "MT VERNON"),
        (48.4748, -122.3279, "BURLINGTON"),
        (48.5050, -122.2351, "SEDRO-WOOLLEY"),
        (48.2932, -122.6432, "OAK HARBOR"),
        (48.4159, -122.6646, "ROSARIO HEAD"),
        (48.4834, -122.3245, "BURLINGTON HILL"),
    ]

    def _init(self) -> None:
        self._lat: Optional[float] = None   # None = no live GPS, use default
        self._lon: Optional[float] = None
        self._gps_age: float = 0.0
        self._zoom = 1.0
        self._map_offset = [0, 0]
        self._locations = self._load_locations()
        self._selected_loc = 0
        self._last_gps_update = 0.0
        self._gps_blink = True
        self._blink_timer = 0.0
        self._ping_anim = 0.0

    def _load_locations(self) -> list[dict]:
        try:
            rows = get_connection().execute(
                "SELECT * FROM locations ORDER BY name"
            ).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def on_enter(self) -> None:
        self._locations = self._load_locations()
        super().on_enter()

    def update_gps(self, lat: float, lon: float) -> None:
        self._lat = lat
        self._lon = lon
        self._last_gps_update = time.time()
        self.mark_dirty()

    def update(self, dt: float) -> None:
        self._blink_timer += dt
        if self._blink_timer >= 0.5:
            self._blink_timer = 0.0
            self._gps_blink = not self._gps_blink
        self._ping_anim = (self._ping_anim + dt * 1.5) % (2 * math.pi)
        self._gps_age = time.time() - self._last_gps_update
        self.mark_dirty()

    def handle_input(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_LEFT:
            self.prev_page()
        elif event.key == pygame.K_RIGHT:
            self.next_page()
        elif event.key == pygame.K_PAGEUP:
            if self.current_page in (0, 1):
                self._zoom = min(8.0, self._zoom * 1.5)
                self.mark_dirty()
        elif event.key == pygame.K_PAGEDOWN:
            if self.current_page in (0, 1):
                self._zoom = max(0.125, self._zoom / 1.5)
                self.mark_dirty()
        elif event.key == pygame.K_UP:
            if self.current_page == 2:
                self.selected_index = max(0, self.selected_index - 1)
                self.mark_dirty()
            else:
                self._map_offset[1] = min(0, self._map_offset[1] + 8)
                self.mark_dirty()
        elif event.key == pygame.K_DOWN:
            if self.current_page == 2:
                self.selected_index = min(len(self._locations) - 1, self.selected_index + 1)
                self.mark_dirty()
            else:
                self._map_offset[1] -= 8
                self.mark_dirty()
        elif event.key == pygame.K_RETURN:
            if self.current_page == 2:
                self._fast_travel()

    def _fast_travel(self) -> None:
        if not self._locations or self.selected_index >= len(self._locations):
            return
        loc = self._locations[self.selected_index]
        lat = loc.get("lat")
        lon = loc.get("lon")
        if lat and lon:
            log.info("FAST TRAVEL: %s → %.5f, %.5f", loc.get("name"), lat, lon)
            # On Pi: would send to phone via API

    def render(self) -> None:
        self.surface.fill(self.theme.BG)
        y = self.draw_header("MAP", self.SUB_PAGES[self.current_page])
        y = self.draw_sub_page_bar(y)

        if self.current_page == 0:
            self._render_local(y)
        elif self.current_page == 1:
            self._render_world(y)
        else:
            self._render_fast_travel(y)
        self._dirty = False

    def _render_local(self, y: int) -> None:
        from src.utils import fonts
        font_s = fonts.get_small()
        font_m = fonts.get_medium()

        map_rect = pygame.Rect(0, y, self.width, self.height - y)
        pygame.draw.rect(self.surface, (0, 30, 0), map_rect)

        # Grid lines
        grid_color = (0, 80, 0)
        for gx in range(0, self.width, 40):
            pygame.draw.line(self.surface, grid_color, (gx, y), (gx, self.height))
        for gy in range(y, self.height, 40):
            pygame.draw.line(self.surface, grid_color, (0, gy), (self.width, gy))

        # Use live GPS if available, else default to Anacortes Airport
        ref_lat = self._lat if self._lat is not None else self.DEFAULT_LAT
        ref_lon = self._lon if self._lon is not None else self.DEFAULT_LON

        cx = self.width // 2 + self._map_offset[0]
        cy = (y + self.height) // 2 + self._map_offset[1]

        scale = 0.5 * self._zoom   # pixels per meter; base=0.5 → 960m radius at zoom 1×

        # Airport features
        airport_features = [
            (48.4975, -122.663,  "RWY 36/18"),
            (48.4990, -122.6615, "TERMINAL"),
        ]
        for feat_lat, feat_lon, feat_name in airport_features:
            dlat = (feat_lat - ref_lat) * 111320
            dlon = (feat_lon - ref_lon) * 111320 * math.cos(math.radians(ref_lat))
            px = int(cx + dlon * scale)
            py = int(cy - dlat * scale)
            if map_rect.collidepoint(px, py):
                pygame.draw.circle(self.surface, self.theme.WARNING, (px, py), 3)
                lbl = font_s.render(feat_name, True, self.theme.WARNING)
                self.surface.blit(lbl, (px + 5, py - 5))

        # Saved location dots
        for loc in self._locations:
            if loc.get("lat") and loc.get("lon"):
                dlat = (loc["lat"] - ref_lat) * 111320
                dlon = (loc["lon"] - ref_lon) * 111320 * math.cos(math.radians(ref_lat))
                px = int(cx + dlon * scale)
                py = int(cy - dlat * scale)
                if map_rect.collidepoint(px, py):
                    pygame.draw.circle(self.surface, self.theme.WARNING, (px, py), 4)
                    lbl = font_s.render(loc["name"][:12], True, self.theme.DIM)
                    self.surface.blit(lbl, (px + 6, py - 6))

        # Pulse rings around player position
        ping_r = int(8 + 12 * abs(math.sin(self._ping_anim)))
        ping_alpha = int(255 * (1 - abs(math.sin(self._ping_anim))))
        ping_surf = pygame.Surface((ping_r * 2 + 2, ping_r * 2 + 2), pygame.SRCALPHA)
        c = (*self.theme.PRIMARY, ping_alpha)
        pygame.draw.circle(ping_surf, c, (ping_r + 1, ping_r + 1), ping_r, 1)
        self.surface.blit(ping_surf, (cx - ping_r - 1, cy - ping_r - 1))

        # Player dot — large crosshair so it's obvious on the small screen
        pygame.draw.line(self.surface, self.theme.PRIMARY, (cx - 8, cy), (cx + 8, cy), 1)
        pygame.draw.line(self.surface, self.theme.PRIMARY, (cx, cy - 8), (cx, cy + 8), 1)
        pygame.draw.circle(self.surface, self.theme.PRIMARY, (cx, cy), 5)
        pygame.draw.circle(self.surface, self.theme.HIGHLIGHT, (cx, cy), 3)

        # Coords + zoom in top-left
        if self._lat is not None:
            info = f"{self._lat:.4f}N {abs(self._lon):.4f}W  Z{self._zoom:.2g}x"
            color = self.theme.PRIMARY
        else:
            info = f"NO GPS  Z{self._zoom:.2g}x"
            color = self.theme.DIM
        self.surface.blit(font_s.render(info, True, color), (4, y + 4))

    def _render_world(self, y: int) -> None:
        """World map — centered on Skagit Valley, WA with key landmarks."""
        from src.utils import fonts
        font_s = fonts.get_small()

        map_rect = pygame.Rect(0, y, self.width, self.height - y)
        pygame.draw.rect(self.surface, (0, 20, 0), map_rect)
        map_h = map_rect.height

        # Grid
        for i in range(9):
            gx = i * (self.width // 8)
            pygame.draw.line(self.surface, (0, 55, 0), (gx, y), (gx, y + map_h), 1)
        for i in range(7):
            gy = y + i * (map_h // 6)
            pygame.draw.line(self.surface, (0, 55, 0), (0, gy), (self.width, gy), 1)

        # Project Skagit Valley landmarks — zoom shifts the bounding box
        base_lat_span, base_lon_span = 0.72, 1.0
        lat_span = base_lat_span / self._zoom
        lon_span = base_lon_span / self._zoom
        ref_lat = self._lat if self._lat is not None else self.DEFAULT_LAT
        ref_lon = self._lon if self._lon is not None else self.DEFAULT_LON
        lat_min = ref_lat - lat_span / 2
        lat_max = ref_lat + lat_span / 2
        lon_min = ref_lon - lon_span / 2
        lon_max = ref_lon + lon_span / 2

        def project(lat: float, lon: float) -> tuple[int, int]:
            px = int((lon - lon_min) / (lon_max - lon_min) * self.width)
            py = y + int((lat_max - lat) / (lat_max - lat_min) * map_h)
            return px, py

        for feat_lat, feat_lon, feat_name in self.SKAGIT_LANDMARKS:
            px, py = project(feat_lat, feat_lon)
            if map_rect.collidepoint(px, py):
                pygame.draw.circle(self.surface, self.theme.WARNING, (px, py), 4)
                pygame.draw.circle(self.surface, self.theme.BG, (px, py), 2)
                lbl = font_s.render(feat_name, True, self.theme.DIM)
                self.surface.blit(lbl, (px + 5, py - 5))

        # Player marker (live GPS or default Anacortes)
        ref_lat = self._lat if self._lat is not None else self.DEFAULT_LAT
        ref_lon = self._lon if self._lon is not None else self.DEFAULT_LON
        px, py = project(ref_lat, ref_lon)
        if map_rect.collidepoint(px, py):
            pygame.draw.circle(self.surface, self.theme.PRIMARY, (px, py), 5)
            pygame.draw.circle(self.surface, self.theme.HIGHLIGHT, (px, py), 3)

        # Region label + zoom (top corners)
        title = font_s.render("SKAGIT VALLEY, WA", True, self.theme.DIM)
        self.surface.blit(title, (4, y + 4))
        zoom_lbl = font_s.render(f"ZOOM {self._zoom:.2g}x", True, self.theme.DIM)
        self.surface.blit(zoom_lbl, (self.width - zoom_lbl.get_width() - 4, y + 4))

    def _render_fast_travel(self, y: int) -> None:
        from src.utils import fonts
        font_m = fonts.get_medium()
        font_s = fonts.get_small()

        self.surface.blit(font_m.render("SAVED LOCATIONS", True, self.theme.DIM), (8, y))
        y += 26

        if not self._locations:
            self.surface.blit(
                font_s.render("NO LOCATIONS SAVED", True, self.theme.DIM), (8, y + 20)
            )
            self.draw_footer("ADD LOCATIONS VIA PHONE APP")
            return

        row_h = 22
        visible = (self.height - y - 30) // row_h
        for i, loc in enumerate(self._locations[self.scroll_offset:self.scroll_offset + visible]):
            idx = i + self.scroll_offset
            row_y = y + i * row_h
            is_sel = idx == self.selected_index
            if is_sel:
                pygame.draw.rect(self.surface, self.theme.SELECTED_BG,
                                 pygame.Rect(0, row_y, self.width, row_h))
            color = self.theme.HIGHLIGHT if is_sel else self.theme.PRIMARY
            name = loc.get("name", "UNKNOWN")[:28]
            lat = loc.get("lat") or 0.0
            lon = loc.get("lon") or 0.0
            self.surface.blit(
                font_s.render(f">> {name:<28}  {lat:>9.4f}°N", True, color),
                (8, row_y + 3),
            )

        self.draw_footer("[ENTER] FAST TRAVEL — SENDS TO PHONE MAPS")
