"""Input handler — keyboard mock on desktop, GPIO on Pi.
GPIO debounce pattern from SirLefti/piboy.
"""

from __future__ import annotations
import os
import logging
import threading
import time
import pygame
from typing import Callable, Optional

log = logging.getLogger(__name__)

MOCK_GPIO = os.environ.get("MOCK_GPIO", "1") == "1"

# Keyboard → action mapping for desktop development
KEY_TAB_MAP: dict[int, int] = {
    pygame.K_1: 0,  # STAT
    pygame.K_2: 1,  # INV
    pygame.K_3: 2,  # DATA
    pygame.K_4: 3,  # MAP
    pygame.K_5: 4,  # RADIO
}

KEY_ENCODER_UP = pygame.K_UP
KEY_ENCODER_DOWN = pygame.K_DOWN
KEY_ENCODER_PUSH = pygame.K_RETURN
KEY_TORCH = pygame.K_t
KEY_POWER = pygame.K_ESCAPE


class InputEvent:
    TAB_SWITCH = "tab_switch"
    ENCODER_UP = "encoder_up"
    ENCODER_DOWN = "encoder_down"
    ENCODER_PUSH = "encoder_push"
    TORCH_TOGGLE = "torch_toggle"
    POWER_HOLD = "power_hold"
    TOUCH = "touch"

    def __init__(self, kind: str, data: object = None) -> None:
        self.kind = kind
        self.data = data


class InputHandler:
    """Unified input: keyboard in mock mode, GPIO on Pi."""

    def __init__(self, config: dict) -> None:
        self._config = config
        self._callbacks: dict[str, list[Callable]] = {}
        self._mock = MOCK_GPIO or config.get("hardware", {}).get("mock_gpio", True)
        self._power_press_time: Optional[float] = None
        self._shutdown_hold = config.get("power", {}).get("shutdown_hold_seconds", 3)

        if not self._mock:
            self._init_gpio()

    def _init_gpio(self) -> None:
        try:
            from gpiozero import Button, RotaryEncoder
            hw = self._config.get("hardware", {})

            self._btn_stat  = Button(hw.get("btn_stat", 16),  pull_up=True, bounce_time=0.05)
            self._btn_inv   = Button(hw.get("btn_inv", 20),   pull_up=True, bounce_time=0.05)
            self._btn_data  = Button(hw.get("btn_data", 22),  pull_up=True, bounce_time=0.05)
            self._btn_map   = Button(hw.get("btn_map", 23),   pull_up=True, bounce_time=0.05)
            self._btn_radio = Button(hw.get("btn_radio", 24), pull_up=True, bounce_time=0.05)
            self._btn_enc   = Button(hw.get("rotary_encoder_btn", 13), pull_up=True, bounce_time=0.05)
            self._btn_power = Button(hw.get("btn_power", 26), pull_up=True, bounce_time=0.1)

            self._encoder = RotaryEncoder(
                hw.get("rotary_encoder_clk", 5),
                hw.get("rotary_encoder_dt", 6),
                max_steps=0,
            )

            self._btn_stat.when_pressed  = lambda: self._fire(InputEvent(InputEvent.TAB_SWITCH, 0))
            self._btn_inv.when_pressed   = lambda: self._fire(InputEvent(InputEvent.TAB_SWITCH, 1))
            self._btn_data.when_pressed  = lambda: self._fire(InputEvent(InputEvent.TAB_SWITCH, 2))
            self._btn_map.when_pressed   = lambda: self._fire(InputEvent(InputEvent.TAB_SWITCH, 3))
            self._btn_radio.when_pressed = lambda: self._fire(InputEvent(InputEvent.TAB_SWITCH, 4))
            self._btn_enc.when_pressed   = lambda: self._fire(InputEvent(InputEvent.ENCODER_PUSH))
            self._btn_power.when_pressed = self._power_pressed
            self._btn_power.when_released = self._power_released
            self._encoder.when_rotated_clockwise     = lambda: self._fire(InputEvent(InputEvent.ENCODER_DOWN))
            self._encoder.when_rotated_counter_clockwise = lambda: self._fire(InputEvent(InputEvent.ENCODER_UP))

            log.info("GPIO input initialized")
        except ImportError:
            log.warning("gpiozero not available — falling back to mock input")
            self._mock = True
        except Exception as e:
            log.error("GPIO init failed: %s — using mock", e)
            self._mock = True

    def _power_pressed(self) -> None:
        self._power_press_time = time.time()

    def _power_released(self) -> None:
        if self._power_press_time:
            held = time.time() - self._power_press_time
            if held >= self._shutdown_hold:
                self._fire(InputEvent(InputEvent.POWER_HOLD))
            self._power_press_time = None

    def on(self, event_kind: str, callback: Callable) -> None:
        self._callbacks.setdefault(event_kind, []).append(callback)

    def _fire(self, event: InputEvent) -> None:
        for cb in self._callbacks.get(event.kind, []):
            try:
                cb(event)
            except Exception as e:
                log.error("Input callback error: %s", e)

    def process_pygame_event(self, event: pygame.event.Event) -> Optional[InputEvent]:
        """Translate a pygame event into an InputEvent (mock / desktop mode)."""
        if not self._mock:
            return None

        if event.type == pygame.KEYDOWN:
            if event.key in KEY_TAB_MAP:
                ie = InputEvent(InputEvent.TAB_SWITCH, KEY_TAB_MAP[event.key])
                self._fire(ie)
                return ie
            elif event.key == KEY_ENCODER_UP:
                ie = InputEvent(InputEvent.ENCODER_UP)
                self._fire(ie)
                return ie
            elif event.key == KEY_ENCODER_DOWN:
                ie = InputEvent(InputEvent.ENCODER_DOWN)
                self._fire(ie)
                return ie
            elif event.key == KEY_ENCODER_PUSH:
                ie = InputEvent(InputEvent.ENCODER_PUSH)
                self._fire(ie)
                return ie
            elif event.key == KEY_TORCH:
                ie = InputEvent(InputEvent.TORCH_TOGGLE)
                self._fire(ie)
                return ie
            elif event.key == KEY_POWER:
                ie = InputEvent(InputEvent.POWER_HOLD)
                self._fire(ie)
                return ie

        elif event.type == pygame.MOUSEBUTTONDOWN:
            ie = InputEvent(InputEvent.TOUCH, event.pos)
            self._fire(ie)
            return ie

        return None

    def cleanup(self) -> None:
        if not self._mock:
            try:
                from gpiozero import Device
                Device.close_all()
            except Exception:
                pass
