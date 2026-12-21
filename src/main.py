"""Pip-Boy 3000 OS — entry point.

Run on desktop:  MOCK_GPIO=1 python src/main.py
Run on Pi:       python3 src/main.py
"""

from __future__ import annotations
import os
import sys
import logging
import yaml
import pygame

# Ensure src/ is on the path when running directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("MOCK_GPIO", "1")

from src.display import DisplayManager, TAB_BAR_HEIGHT
from src.input import InputHandler, InputEvent
from src.utils import touch as _touch
from src.utils.touch import SUBPAGE_SELECT
from src.audio import AudioManager
from src.power import PowerManager
from src.api.server import PipBoyAPIServer
from src.utils import db, fonts
from src.tabs.stat import StatTab
from src.tabs.inventory import InventoryTab
from src.tabs.data import DataTab
from src.tabs.map import MapTab
from src.tabs.radio import RadioTab


def _load_config(path: str = "config.yaml") -> dict:
    cfg_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), path)
    try:
        with open(cfg_path) as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        logging.warning("config.yaml not found — using defaults")
        return {}


def _setup_logging(config: dict) -> None:
    lvl = getattr(logging, config.get("logging", {}).get("level", "INFO").upper(), logging.INFO)
    log_file = config.get("logging", {}).get("file")
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file:
        try:
            handlers.append(logging.FileHandler(log_file))
        except Exception:
            pass
    logging.basicConfig(
        level=lvl,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=handlers,
    )


def _load_theme(config: dict):
    theme_name = config.get("theme", "pipboy")
    if theme_name == "animus":
        from src.themes import animus as theme
    else:
        from src.themes import pipboy as theme
    return theme


log = logging.getLogger(__name__)


def main() -> None:
    config = _load_config()
    _setup_logging(config)

    log.info("=== PIP-BOY 3000 OS STARTING ===")

    # Initialize database
    db.get_connection()

    # Initialize pygame
    pygame.init()
    pygame.display.set_caption("PIP-BOY 3000")

    theme = _load_theme(config)

    # Core systems
    display = DisplayManager(config, theme)
    audio   = AudioManager(config)
    power   = PowerManager(config)
    inp     = InputHandler(config)

    # Tab surface (area below tab bar)
    tab_h = display.height - TAB_BAR_HEIGHT
    tab_surface = pygame.Surface((display.width, tab_h))

    # Build tabs
    tabs = [
        StatTab(tab_surface, config, theme),
        InventoryTab(tab_surface, config, theme),
        DataTab(tab_surface, config, theme),
        MapTab(tab_surface, config, theme),
        RadioTab(tab_surface, config, theme),
    ]
    active_tab = 0
    tabs[active_tab].on_enter()

    # Wire GPS updates to MapTab
    def on_gps(lat: float, lon: float) -> None:
        tabs[3].update_gps(lat, lon)  # type: ignore[attr-defined]

    # Wire input events
    def on_tab_switch(event: InputEvent) -> None:
        nonlocal active_tab
        new_tab = event.data
        if new_tab == active_tab:
            return
        tabs[active_tab].on_exit()
        audio.tab_switch()
        display.trigger_transition(1 if new_tab > active_tab else -1)
        active_tab = new_tab
        tabs[active_tab].on_enter()

    def on_encoder_up(event: InputEvent) -> None:
        tabs[active_tab].handle_input(
            _make_key_event(pygame.K_UP)
        )
        audio.scroll()

    def on_encoder_down(event: InputEvent) -> None:
        tabs[active_tab].handle_input(
            _make_key_event(pygame.K_DOWN)
        )
        audio.scroll()

    def on_encoder_push(event: InputEvent) -> None:
        tabs[active_tab].handle_input(
            _make_key_event(pygame.K_RETURN)
        )
        audio.click()

    def on_torch(event: InputEvent) -> None:
        state = power.toggle_torch()
        display.set_torch(state)

    def on_power(event: InputEvent) -> None:
        log.info("Power button held — initiating shutdown")
        power.shutdown()

    inp.on(InputEvent.TAB_SWITCH,    on_tab_switch)
    inp.on(InputEvent.ENCODER_UP,    on_encoder_up)
    inp.on(InputEvent.ENCODER_DOWN,  on_encoder_down)
    inp.on(InputEvent.ENCODER_PUSH,  on_encoder_push)
    inp.on(InputEvent.TORCH_TOGGLE,  on_torch)
    inp.on(InputEvent.POWER_HOLD,    on_power)

    # Start Flask API
    api = PipBoyAPIServer(config, gps_callback=on_gps)
    api.start()

    # Start touch input (must be after pygame.init)
    _touch.start()

    # Boot animation
    display.play_boot_animation()
    audio.boot()

    log.info("Main loop starting")

    running = True
    while running:
        dt = display.tick()

        # Process events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            # Route through input handler (fires callbacks for GPIO-style events)
            inp.process_pygame_event(event)

            # Sub-page direct tap selection from touch input
            if event.type == SUBPAGE_SELECT:
                tabs[active_tab].set_subpage_by_x(event.x_frac)

            # Also pass raw key events directly to active tab for fine control
            if event.type == pygame.KEYDOWN:
                # Tab-switch keys handled above via InputHandler
                if event.key not in (
                    pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5,
                    pygame.K_UP, pygame.K_DOWN, pygame.K_RETURN, pygame.K_t,
                ):
                    tabs[active_tab].handle_input(event)

        # Update active tab
        tabs[active_tab].update(dt)

        # Update status info
        display.set_battery(power.battery_percent)

        # Render
        frame = display.begin_frame()
        tabs[active_tab].render()
        # tab_surface is shared, begin_frame returns it
        display.end_frame(tab_surface, active_tab)

    # Cleanup
    log.info("Shutting down")
    for tab in tabs:
        if hasattr(tab, "cleanup"):
            tab.cleanup()
    inp.cleanup()
    audio.cleanup()
    power.cleanup()
    db.close()
    pygame.quit()


def _make_key_event(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, {
        "key": key, "mod": 0, "scancode": 0, "unicode": ""
    })


if __name__ == "__main__":
    main()
