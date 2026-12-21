"""Flask REST API for phone sync — runs in a daemon thread.

Endpoints:
  GET  /api/status          — Pi status (battery, active tab, playing)
  POST /api/gps             — Phone sends {lat, lon}
  GET  /api/inventory       — Full inventory list
  POST /api/inventory       — Add new item
  PUT  /api/inventory/<id>  — Update item
  DELETE /api/inventory/<id>— Delete item
  GET  /api/quests          — All quests
  POST /api/quests          — Add quest
  PUT  /api/quests/<id>/complete — Mark complete
  POST /api/notifications   — Push calendar event / notification
  GET  /api/locations       — Saved locations
  POST /api/locations       — Add location
  POST /api/fasttravel      — Trigger fast travel (returns lat/lon to open in maps)
"""

from __future__ import annotations
import logging
import threading
import json
from pathlib import Path
from typing import Callable, Optional

_WEB_UI    = Path(__file__).parent / "web_ui.html"
_ASSETS    = Path(__file__).parent.parent.parent / "assets"
_STATIONS  = _ASSETS / "radio" / "stations.json"
_VAULT_BOY = _ASSETS / "images" / "vault_boy"
_RADIO_DIR = _ASSETS / "radio"

log = logging.getLogger(__name__)


class PipBoyAPIServer:
    def __init__(
        self,
        config: dict,
        gps_callback: Optional[Callable[[float, float], None]] = None,
        notification_callback: Optional[Callable[[dict], None]] = None,
    ) -> None:
        self._config = config
        self._gps_cb = gps_callback
        self._notif_cb = notification_callback
        self._host = config.get("flask", {}).get("host", "0.0.0.0")
        self._port = config.get("flask", {}).get("port", 5000)
        self._enabled = config.get("flask", {}).get("enabled", True)
        self._app = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if not self._enabled:
            log.info("Flask API disabled in config")
            return
        try:
            from flask import Flask, request, jsonify
            from flask_cors import CORS
            from src.utils.db import get_connection
            from src.models.item import ItemRepository, Item
            from src.models.quest import QuestRepository, Quest

            app = Flask("pipboy_api", static_folder=None)
            CORS(app)
            self._app = app

            @app.route("/")
            def index():
                return _WEB_UI.read_text(encoding="utf-8"), 200, {"Content-Type": "text/html"}

            @app.route("/static/stations.json")
            def stations_json():
                if _STATIONS.exists():
                    return _STATIONS.read_text(encoding="utf-8"), 200, {"Content-Type": "application/json"}
                return jsonify([])

            _MIME = {
                ".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif",
                ".svg": "image/svg+xml", ".mp3": "audio/mpeg", ".ogg": "audio/ogg",
                ".wav": "audio/wav", ".ttf": "font/ttf",
            }

            @app.route("/static/vault_boy/<path:filename>")
            def vault_boy_asset(filename: str):
                from flask import Response
                p = _VAULT_BOY / filename
                if not p.exists() or not p.is_file():
                    return Response("not found", 404)
                mime = _MIME.get(p.suffix.lower(), "application/octet-stream")
                return Response(p.read_bytes(), mimetype=mime)

            @app.route("/static/music/<path:filename>")
            def music_asset(filename: str):
                from flask import Response
                p = _RADIO_DIR / filename
                if not p.exists() or not p.is_file():
                    return Response("not found", 404)
                mime = _MIME.get(p.suffix.lower(), "audio/mpeg")
                return Response(p.read_bytes(), mimetype=mime)

            # GPS last-known (module-level mutable dict survives Flask closure)
            _gps_store: list = [{}]

            @app.route("/api/gps/last")
            def gps_last():
                return jsonify(_gps_store[0])

            @app.route("/api/status")
            def status():
                return jsonify({"status": "online", "version": "1.0.0"})

            @app.route("/api/gps", methods=["POST"])
            def gps():
                data = request.get_json(force=True) or {}
                lat = data.get("lat")
                lon = data.get("lon")
                if lat is not None and lon is not None:
                    _gps_store[0] = {"lat": float(lat), "lon": float(lon)}
                    if self._gps_cb:
                        self._gps_cb(float(lat), float(lon))
                return jsonify({"ok": True})

            @app.route("/api/inventory", methods=["GET"])
            def get_inventory():
                repo = ItemRepository(get_connection())
                cat = request.args.get("category")
                items = repo.get_all(cat)
                return jsonify([{
                    "id": i.id, "name": i.name, "category": i.category,
                    "quantity": i.quantity, "weight": i.weight, "value": i.value,
                    "equipped": i.equipped, "condition": i.condition,
                    "description": i.description,
                } for i in items])

            @app.route("/api/inventory", methods=["POST"])
            def add_item():
                data = request.get_json(force=True) or {}
                try:
                    item = Item(
                        name=data["name"],
                        category=data.get("category", "misc"),
                        subcategory=data.get("subcategory", ""),
                        weight=float(data.get("weight", 0)),
                        value=float(data.get("value", 0)),
                        quantity=int(data.get("quantity", 1)),
                        condition=float(data.get("condition", 100)),
                        description=data.get("description", ""),
                    )
                    repo = ItemRepository(get_connection())
                    item = repo.insert(item)
                    return jsonify({"id": item.id, "ok": True}), 201
                except (KeyError, ValueError) as e:
                    return jsonify({"error": str(e)}), 400

            @app.route("/api/inventory/<int:item_id>", methods=["PUT"])
            def update_item(item_id: int):
                data = request.get_json(force=True) or {}
                repo = ItemRepository(get_connection())
                item = repo.get_by_id(item_id)
                if not item:
                    return jsonify({"error": "not found"}), 404
                for field in ["name", "category", "subcategory", "description"]:
                    if field in data:
                        setattr(item, field, data[field])
                for field in ["weight", "value", "condition"]:
                    if field in data:
                        setattr(item, field, float(data[field]))
                for field in ["quantity"]:
                    if field in data:
                        setattr(item, field, int(data[field]))
                repo.update(item)
                return jsonify({"ok": True})

            @app.route("/api/inventory/<int:item_id>", methods=["DELETE"])
            def delete_item(item_id: int):
                ItemRepository(get_connection()).delete(item_id)
                return jsonify({"ok": True})

            @app.route("/api/quests", methods=["GET"])
            def get_quests():
                repo = QuestRepository(get_connection())
                quests = repo.get_all(request.args.get("status"))
                return jsonify([{
                    "id": q.id, "title": q.title, "status": q.status,
                    "priority": q.priority, "due_date": q.due_date,
                    "description": q.description,
                } for q in quests])

            @app.route("/api/quests", methods=["POST"])
            def add_quest():
                data = request.get_json(force=True) or {}
                try:
                    q = Quest(
                        title=data["title"],
                        description=data.get("description", ""),
                        priority=int(data.get("priority", 1)),
                        due_date=data.get("due_date", ""),
                    )
                    repo = QuestRepository(get_connection())
                    q = repo.insert(q)
                    return jsonify({"id": q.id, "ok": True}), 201
                except (KeyError, ValueError) as e:
                    return jsonify({"error": str(e)}), 400

            @app.route("/api/quests/<int:quest_id>/complete", methods=["PUT"])
            def complete_quest(quest_id: int):
                QuestRepository(get_connection()).complete(quest_id)
                return jsonify({"ok": True})

            @app.route("/api/notifications", methods=["POST"])
            def push_notification():
                data = request.get_json(force=True) or {}
                if self._notif_cb:
                    self._notif_cb(data)
                return jsonify({"ok": True})

            @app.route("/api/locations", methods=["GET"])
            def get_locations():
                rows = get_connection().execute(
                    "SELECT * FROM locations ORDER BY name"
                ).fetchall()
                return jsonify([dict(r) for r in rows])

            @app.route("/api/locations", methods=["POST"])
            def add_location():
                data = request.get_json(force=True) or {}
                try:
                    get_connection().execute(
                        "INSERT INTO locations (name, lat, lon, description) VALUES (?,?,?,?)",
                        (data["name"], float(data.get("lat", 0)),
                         float(data.get("lon", 0)), data.get("description", "")),
                    )
                    get_connection().commit()
                    return jsonify({"ok": True}), 201
                except (KeyError, ValueError) as e:
                    return jsonify({"error": str(e)}), 400

            @app.route("/api/fasttravel", methods=["POST"])
            def fast_travel():
                data = request.get_json(force=True) or {}
                lat = data.get("lat")
                lon = data.get("lon")
                name = data.get("name", "Destination")
                maps_url = f"https://maps.google.com/?q={lat},{lon}"
                return jsonify({"maps_url": maps_url, "name": name, "ok": True})

            self._thread = threading.Thread(
                target=lambda: app.run(
                    host=self._host, port=self._port, debug=False, use_reloader=False
                ),
                daemon=True,
                name="flask-api",
            )
            self._thread.start()
            log.info("Flask API started on %s:%d", self._host, self._port)

        except ImportError as e:
            log.warning("Flask not available: %s — API disabled", e)
        except Exception as e:
            log.error("Flask API failed to start: %s", e)

    def stop(self) -> None:
        pass  # daemon thread dies with main process
