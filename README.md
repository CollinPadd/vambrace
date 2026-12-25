# Pip-Boy 3000 OS

A functional Pip-Boy 3000 operating system for a wearable Raspberry Pi Zero 2 W replica.

## Assets

Two directories are deliberately untracked, and the code degrades gracefully
without them:

- `assets/images/vault_boy/` — Vault Boy is Bethesda's trademarked character and
  the artwork is theirs. Not ours to redistribute.
- `assets/radio/*.mp3` — the Fallout station rip and the licensed jazz recordings
  likewise. `assets/radio/stations.json` **is** tracked and documents the filenames
  the player expects, so drop your own files in and it works.

What ships is the code, the two open-licence fonts (Share Tech Mono and VT323,
both SIL OFL) and the UI icons. This is a homage built for one wrist, not a
distribution of someone else's property.

## Quick Start (Desktop Dev)

```bash
cd pipboy-os
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Run with keyboard mock (no Pi needed)
MOCK_GPIO=1 python src/main.py
```

### Desktop Controls
| Key         | Action                  |
|-------------|-------------------------|
| `1–5`       | Switch STAT/INV/DATA/MAP/RADIO tabs |
| `↑ ↓`       | Rotary encoder (scroll) |
| `Enter`     | Encoder push (select)   |
| `← →`       | Sub-page navigation     |
| `T`         | Toggle torch            |
| `Esc`       | Power off               |
| `E`         | Equip/unequip item      |
| `Del`       | Delete selected item    |
| `S`         | Stop radio              |
| `+/-`       | Volume up/down          |

## Deploy on Pi

```bash
# First time only
bash setup.sh

# Reboot
sudo reboot

# Service auto-starts. Manual start:
sudo systemctl start pipboy

# Logs
journalctl -u pipboy -f
```

## File Structure

```
pipboy-os/
├── src/
│   ├── main.py          # Entry point
│   ├── display.py       # Pygame display + CRT effects
│   ├── input.py         # GPIO / keyboard input
│   ├── audio.py         # SFX manager
│   ├── power.py         # Battery + torch + shutdown
│   ├── tabs/            # STAT, INV, DATA, MAP, RADIO
│   ├── models/          # Item, Quest, Equipment (SQLite)
│   ├── api/             # Flask REST server
│   ├── themes/          # pipboy.py (green) / animus.py (blue)
│   └── utils/           # DB, fonts, CRT renderer
├── assets/
│   ├── fonts/           # ShareTechMono-Regular.ttf, VT323-Regular.ttf
│   ├── sounds/          # click.ogg, scroll.ogg, tab_switch.ogg, etc.
│   ├── images/          # icons from SirLefti/piboy
│   └── radio/           # stations.json + local .ogg/.mp3 files
├── tests/               # pytest test suite
├── config.yaml          # All settings
├── pipboy.service       # systemd unit
└── setup.sh             # Pi first-time setup
```

## Phone Companion API

The Pi runs a Flask server on port 5000. Connect your phone to the same WiFi:

```
http://<pi-ip>:5000/api/
```

| Endpoint                          | Method | Description                    |
|-----------------------------------|--------|--------------------------------|
| `/api/status`                     | GET    | Pi status                      |
| `/api/gps`                        | POST   | Send `{lat, lon}` from phone   |
| `/api/inventory`                  | GET    | All items                      |
| `/api/inventory`                  | POST   | Add item `{name, category, ...}`|
| `/api/inventory/<id>`             | PUT    | Update item                    |
| `/api/inventory/<id>`             | DELETE | Remove item                    |
| `/api/quests`                     | GET    | All quests                     |
| `/api/quests`                     | POST   | Add quest                      |
| `/api/quests/<id>/complete`       | PUT    | Mark complete                  |
| `/api/notifications`              | POST   | Push event/reminder to STAT    |
| `/api/locations`                  | GET    | Saved map locations            |
| `/api/locations`                  | POST   | Add location                   |
| `/api/fasttravel`                 | POST   | Get Google Maps URL            |

## Adding Radio Stations

Edit `assets/radio/stations.json`:

```json
[
  {
    "name": "Galaxy News Radio",
    "url": "http://stream.url/stream.mp3",
    "genre": "SWING",
    "description": "Optional description"
  }
]
```

Requires `mpg123` or `mpv` installed on the Pi.

## Adding Local Music

Drop `.ogg`, `.mp3`, or `.flac` files into `assets/radio/`. They appear in the **PIP-BOY RADIO** sub-page.

## Changing Theme

In `config.yaml`:
```yaml
theme: animus   # or pipboy (default)
```

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

## Hardware Wiring (Summary)

See `CLAUDE.md` for full GPIO pinout. Key connections:
- Display: SPI0 (GPIO 8-11, 25)
- Audio: I2S (GPIO 18, 19, 21) → MAX98357A
- Encoder: GPIO 5, 6, 13
- Buttons: GPIO 16, 20, 22, 23, 24
- Power: GPIO 26 (shutdown), GPIO 17 (LBO input), GPIO 12 (torch LED)

---

Built by [Collin Paddock](https://github.com/CollinPadd).
