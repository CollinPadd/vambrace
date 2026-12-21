"""Touch input handler for Waveshare 3.5" SPI resistive touchscreen (ADS7846).

Calibration (measured on this hardware, rotate=90):
  raw_x: 530 (display TOP)    → 3640 (display BOTTOM)  [Y axis inverted vs. intuition]
  raw_y: 330 (display RIGHT)  → 3820 (display LEFT)

Physical orientation (device as held):
  Physical bottom of screen = display top (header/tab bar)
  Physical top of screen    = display bottom (content area)
  Physical right            = display right (RADIO side)
  Physical left             = display left  (STAT side)

Touch UX:
  Header zone (bottom 50px physical / top of display):
      tap on left portion  → K_1 (STAT)
      tap on right portion → K_5 (RADIO)
      etc. based on horizontal position
  Body long horizontal swipe (>130px): TAB_NEXT / TAB_PREV custom event
  Body short swipe / tap: K_UP / K_DOWN / K_LEFT / K_RIGHT / K_RETURN
"""

from __future__ import annotations
import threading
import logging
import os
import pygame

log = logging.getLogger(__name__)

# ── Calibration ───────────────────────────────────────────────────────────────
_X_MIN, _X_MAX = 530, 3640   # raw_x: MIN=display top, MAX=display bottom
_Y_MIN, _Y_MAX = 330, 3820   # raw_y: MIN=display right, MAX=display left
_DISP_W, _DISP_H = 480, 320

# Header zone: physically at the BOTTOM of the screen, matches tab bar height exactly
_HEADER_PX = 37
# Sub-page bar zone: generously extended for big-thumb tapping
_SUBPAGE_PX = 85   # 37 (tab bar) + 26 (sub-page bar) + 22 extra

# Tab keys left→right
_TAB_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5]

# Custom events for relative tab switching (long swipe)
TAB_NEXT = pygame.USEREVENT + 1   # swipe left  → next tab
TAB_PREV = pygame.USEREVENT + 2   # swipe right → prev tab
# Sub-page direct selection by tap x position
SUBPAGE_SELECT = pygame.USEREVENT + 3  # attr: x_frac (0.0–1.0)

# Right-edge vertical swipe strip (rightmost 20%)
_ZOOM_STRIP_X = int(_DISP_W * 0.80)

# Gesture thresholds (display pixels)
_SWIPE_THRESH      = 30   # minimum movement to count as a swipe
_LONG_SWIPE_THRESH = 130  # horizontal threshold to trigger tab switch


# ── Coordinate conversion ─────────────────────────────────────────────────────

def _raw_to_display(raw_x: int, raw_y: int) -> tuple[int, int]:
    """Convert ADS7846 raw coords to display pixel (x, y)."""
    # raw_x LOW  → display Y=0  (top/header)
    # raw_x HIGH → display Y=320 (bottom)
    dx = int((_Y_MAX - raw_y) / (_Y_MAX - _Y_MIN) * _DISP_W)
    dy = int((raw_x - _X_MIN) / (_X_MAX - _X_MIN) * _DISP_H)
    return max(0, min(_DISP_W - 1, dx)), max(0, min(_DISP_H - 1, dy))


def _header_tab_key(cur_x: int, cur_y: int) -> int:
    """Return K_1–K_5 for whichever tab column was tapped."""
    dx, _ = _raw_to_display(cur_x, cur_y)
    tab_idx = min(4, dx * 5 // _DISP_W)
    return _TAB_KEYS[tab_idx]


def _zone_key_display(dx: int, dy: int) -> int:
    """Map display-pixel tap to navigation key (4 zones + centre)."""
    frac = 0.22
    if dy < _DISP_H * frac:
        return pygame.K_UP
    if dy > _DISP_H * (1 - frac):
        return pygame.K_DOWN
    if dx < _DISP_W * frac:
        return pygame.K_LEFT
    if dx > _DISP_W * (1 - frac):
        return pygame.K_RIGHT
    return pygame.K_RETURN


# ── Event posting ─────────────────────────────────────────────────────────────

def _post_key(key: int) -> None:
    try:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, {
            "key": key, "mod": 0, "scancode": 0, "unicode": "",
        }))
    except Exception as e:
        log.warning("touch key post error: %s", e)


def _post_tab_event(event_type: int) -> None:
    try:
        pygame.event.post(pygame.event.Event(event_type))
    except Exception as e:
        log.warning("touch tab post error: %s", e)


# ── Background reader ─────────────────────────────────────────────────────────

def _reader_thread(device_path: str) -> None:
    try:
        import evdev
    except ImportError:
        log.warning("evdev not installed — touch disabled")
        return

    try:
        dev = evdev.InputDevice(device_path)
        log.info("Touch reader started: %s", dev.name)
    except Exception as e:
        log.warning("Cannot open touch device %s: %s", device_path, e)
        return

    cur_x = (_X_MIN + _X_MAX) // 2
    cur_y = (_Y_MIN + _Y_MAX) // 2
    start_dx, start_dy = _DISP_W // 2, _DISP_H // 2
    touching = False

    for event in dev.read_loop():
        if event.type != evdev.ecodes.EV_ABS:
            continue

        if event.code == evdev.ecodes.ABS_X:
            cur_x = event.value
        elif event.code == evdev.ecodes.ABS_Y:
            cur_y = event.value
        elif event.code == evdev.ecodes.ABS_PRESSURE:
            if event.value > 0 and not touching:
                touching = True
                start_dx, start_dy = _raw_to_display(cur_x, cur_y)

            elif event.value == 0 and touching:
                touching = False
                end_dx, end_dy = _raw_to_display(cur_x, cur_y)
                ddx = end_dx - start_dx
                ddy = end_dy - start_dy

                log.debug("Touch release raw=(%d,%d) disp=(%d,%d) delta=(%d,%d)",
                          cur_x, cur_y, end_dx, end_dy, ddx, ddy)

                # ── Header zone (display top, physical bottom) ─────────────
                if end_dy < _HEADER_PX:
                    key = _header_tab_key(cur_x, cur_y)
                    log.debug("Header tap → %s (dx=%d)", pygame.key.name(key), end_dx)
                    _post_key(key)
                    continue

                # ── Sub-page bar zone → direct page select by x position ───
                if end_dy < _SUBPAGE_PX and abs(ddx) < _SWIPE_THRESH and abs(ddy) < _SWIPE_THRESH:
                    x_frac = end_dx / _DISP_W
                    log.debug("Sub-page tap → x_frac=%.2f (dx=%d)", x_frac, end_dx)
                    try:
                        pygame.event.post(pygame.event.Event(
                            SUBPAGE_SELECT, {"x_frac": x_frac}
                        ))
                    except Exception as e:
                        log.warning("subpage select post error: %s", e)
                    continue

                # ── Long horizontal swipe → tab switch ─────────────────────
                if abs(ddx) >= _LONG_SWIPE_THRESH and abs(ddx) > abs(ddy):
                    if ddx > 0:
                        log.debug("Long swipe RIGHT → TAB_NEXT")
                        _post_tab_event(TAB_NEXT)
                    else:
                        log.debug("Long swipe LEFT → TAB_PREV")
                        _post_tab_event(TAB_PREV)
                    continue

                # ── Right-edge vertical swipe → zoom in / out ──────────────
                if start_dx >= _ZOOM_STRIP_X and abs(ddy) >= _SWIPE_THRESH and abs(ddy) > abs(ddx):
                    key = pygame.K_PAGEUP if ddy < 0 else pygame.K_PAGEDOWN
                    log.debug("Zoom strip swipe → %s", pygame.key.name(key))
                    _post_key(key)
                    continue

                # ── Short swipe or tap → within-tab navigation ─────────────
                if abs(ddx) < _SWIPE_THRESH and abs(ddy) < _SWIPE_THRESH:
                    key = _zone_key_display((start_dx + end_dx) // 2,
                                           (start_dy + end_dy) // 2)
                elif abs(ddx) >= abs(ddy):
                    key = pygame.K_RIGHT if ddx > 0 else pygame.K_LEFT
                else:
                    key = pygame.K_DOWN if ddy > 0 else pygame.K_UP

                log.debug("Body gesture → %s", pygame.key.name(key))
                _post_key(key)


def start(device_path: str = "/dev/input/event0") -> None:
    """Start the touch daemon thread. Call once after pygame.init()."""
    if os.environ.get("MOCK_GPIO", "1") == "1":
        return
    t = threading.Thread(target=_reader_thread, args=(device_path,), daemon=True)
    t.start()
