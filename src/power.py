"""Power management — battery monitoring, torch LED, safe shutdown."""

from __future__ import annotations
import logging
import os
import subprocess
import threading
import time
from typing import Optional, Callable

log = logging.getLogger(__name__)

MOCK_GPIO = os.environ.get("MOCK_GPIO", "1") == "1"


class PowerManager:
    def __init__(self, config: dict) -> None:
        self._config = config
        self._hw = config.get("hardware", {})
        self._power_cfg = config.get("power", {})
        self._torch_on = False
        self._torch_brightness = 1.0
        self._battery_pct: float = 100.0
        self._low_threshold = self._power_cfg.get("low_battery_threshold", 15)
        self._shutdown_cb: Optional[Callable] = None
        self._mock = MOCK_GPIO or self._hw.get("mock_gpio", True)

        self._lbo: object = None
        self._torch_led: object = None

        if not self._mock:
            self._init_gpio()

        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

    def _init_gpio(self) -> None:
        try:
            from gpiozero import LED, Button, PWMLED
            self._torch_led = PWMLED(self._hw.get("torch_led", 12))
            lbo_pin = self._hw.get("lbo_pin", 17)
            self._lbo = Button(lbo_pin, pull_up=True)
        except ImportError:
            log.warning("gpiozero not available")
            self._mock = True
        except Exception as e:
            log.error("Power GPIO init failed: %s", e)
            self._mock = True

    def on_shutdown_request(self, callback: Callable) -> None:
        self._shutdown_cb = callback

    def set_torch(self, state: bool, brightness: float = 1.0) -> None:
        self._torch_on = state
        self._torch_brightness = max(0.0, min(1.0, brightness))
        if not self._mock and self._torch_led:
            try:
                if state:
                    self._torch_led.value = self._torch_brightness  # type: ignore[attr-defined]
                else:
                    self._torch_led.off()  # type: ignore[attr-defined]
            except Exception as e:
                log.debug("Torch LED error: %s", e)

    def toggle_torch(self) -> bool:
        self.set_torch(not self._torch_on, self._torch_brightness)
        return self._torch_on

    @property
    def torch_on(self) -> bool:
        return self._torch_on

    @property
    def battery_percent(self) -> float:
        return self._battery_pct

    @property
    def is_low_battery(self) -> bool:
        return self._battery_pct <= self._low_threshold

    def _read_battery(self) -> float:
        """Try to read battery from PowerBoost LBO or system file."""
        if self._mock:
            return 100.0
        try:
            # Raspberry Pi doesn't have native battery ADC — check LBO pin
            if self._lbo and self._lbo.is_pressed:  # type: ignore[attr-defined]
                return 10.0  # LBO pulled low = low battery
            # Try /sys/class/power_supply/
            for path in [
                "/sys/class/power_supply/BAT0/capacity",
                "/sys/class/power_supply/battery/capacity",
            ]:
                if os.path.exists(path):
                    with open(path) as f:
                        return float(f.read().strip())
        except Exception:
            pass
        return 100.0

    def _monitor_loop(self) -> None:
        while True:
            self._battery_pct = self._read_battery()
            if self.is_low_battery:
                log.warning("LOW BATTERY: %.0f%%", self._battery_pct)
            time.sleep(30)

    def shutdown(self) -> None:
        log.info("Initiating safe shutdown")
        if self._shutdown_cb:
            self._shutdown_cb()
        if not self._mock:
            subprocess.call(["sudo", "shutdown", "now"])
        else:
            log.info("[MOCK] Would run: sudo shutdown now")
            import sys
            import pygame
            pygame.quit()
            sys.exit(0)

    def cleanup(self) -> None:
        self.set_torch(False)
