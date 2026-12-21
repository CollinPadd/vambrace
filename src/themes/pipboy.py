"""Fallout Pip-Boy green CRT theme constants."""

NAME = "pipboy"

# Core palette
BG = (10, 10, 10)
PRIMARY = (43, 255, 43)        # #2bff2b
DIM = (26, 154, 26)            # #1a9a1a
HIGHLIGHT = (63, 255, 63)      # #3fff3f
WARNING = (255, 204, 0)        # #ffcc00
ERROR = (255, 51, 51)          # #ff3333
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

# UI elements
BORDER = DIM
SELECTED_BG = (0, 40, 0)
SCROLLBAR = DIM
SCANLINE_ALPHA = 25            # 0-255 overlay darkness
VIGNETTE_STRENGTH = 120

# Tab header
TAB_ACTIVE_BG = (0, 60, 0)
TAB_INACTIVE_BG = (0, 20, 0)
TAB_ACTIVE_FG = PRIMARY
TAB_INACTIVE_FG = DIM

# Gauge / progress bars
GAUGE_FG = PRIMARY
GAUGE_BG = (0, 25, 0)
GAUGE_BORDER = DIM

# Status colors
HP_HIGH = PRIMARY
HP_MID = WARNING
HP_LOW = ERROR

# CRT flicker
FLICKER_INTERVAL_MS = 8000    # avg ms between flickers
FLICKER_DURATION_MS = 80
FLICKER_ALPHA = 15

# Transition
TRANSITION_SPEED = 12          # pixels per frame for slide
