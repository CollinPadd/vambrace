"""Launch just the Flask web UI — no pygame, no GPIO needed.

Run:  python serve_web.py
Then open:  http://localhost:5000
"""

import os, sys, webbrowser, threading, time
os.environ.setdefault("MOCK_GPIO", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.utils.db import get_connection
from src.api.server import PipBoyAPIServer

import yaml
cfg_path = os.path.join(os.path.dirname(__file__), "config.yaml")
with open(cfg_path) as f:
    config = yaml.safe_load(f)

config["flask"]["enabled"] = True

get_connection()

srv = PipBoyAPIServer(config)
srv.start()

print("\n  PIP-BOY 3000 WEB UI")
print("  -----------------------------")
print("  http://localhost:5000")
print("  Press Ctrl+C to stop\n")

def _open_browser():
    time.sleep(1.2)
    webbrowser.open("http://localhost:5000")

threading.Thread(target=_open_browser, daemon=True).start()

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\nStopped.")
