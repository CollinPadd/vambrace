"""Sound effect manager — short UI sounds via pygame.mixer."""

from __future__ import annotations
import pygame
import logging
import os
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

SOUNDS_DIR = Path(__file__).parent.parent / "assets" / "sounds"

SOUND_NAMES = ["click", "scroll", "tab_switch", "equip", "boot", "geiger", "error"]


class AudioManager:
    """Loads and plays UI sound effects. Falls back silently if files missing."""

    def __init__(self, config: dict) -> None:
        self._config = config
        self._sounds: dict[str, Optional[pygame.mixer.Sound]] = {}
        self._sfx_vol = config.get("audio", {}).get("sfx_volume", 80) / 100
        self._master_vol = config.get("audio", {}).get("master_volume", 70) / 100
        self._enabled = True

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
                pygame.mixer.init()
            self._load_sounds()
        except Exception as e:
            log.warning("Audio init failed: %s — SFX disabled", e)
            self._enabled = False

    def _load_sounds(self) -> None:
        for name in SOUND_NAMES:
            path = SOUNDS_DIR / f"{name}.ogg"
            if not path.exists():
                path = SOUNDS_DIR / f"{name}.wav"
            if path.exists():
                try:
                    snd = pygame.mixer.Sound(str(path))
                    snd.set_volume(self._sfx_vol * self._master_vol)
                    self._sounds[name] = snd
                except Exception as e:
                    log.debug("Could not load sound %s: %s", name, e)
                    self._sounds[name] = None
            else:
                self._sounds[name] = None

    def play(self, name: str) -> None:
        if not self._enabled:
            return
        snd = self._sounds.get(name)
        if snd:
            try:
                snd.play()
            except Exception as e:
                log.debug("Sound play error (%s): %s", name, e)

    def click(self) -> None:
        self.play("click")

    def scroll(self) -> None:
        self.play("scroll")

    def tab_switch(self) -> None:
        self.play("tab_switch")

    def equip(self) -> None:
        self.play("equip")

    def boot(self) -> None:
        self.play("boot")

    def error(self) -> None:
        self.play("error")

    def set_sfx_volume(self, vol: int) -> None:
        self._sfx_vol = max(0, min(100, vol)) / 100
        for snd in self._sounds.values():
            if snd:
                snd.set_volume(self._sfx_vol * self._master_vol)

    def cleanup(self) -> None:
        if self._enabled:
            pygame.mixer.quit()
