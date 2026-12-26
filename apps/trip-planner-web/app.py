#!/usr/bin/env python3
"""Standalone Multi-Agent Trip Planner Web Server (Python 3.9+ stdlib only).

Serves the interactive frontend (static/) and exposes:
  - GET  /api/health
  - POST /api/plan               (JSON full run)
  - POST /api/plan/stream        (Server-Sent Events live 3-wave agent progress)
  - POST /api/tools/fuel         (Interactive BMW X3 fuel arbitrage calculator)
  - POST /api/tools/rating       (Interactive cross-platform Effective Rating calculator)
  - POST /api/tools/budget       (Interactive budget & duration calculator)
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import threading
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from engine.agents import TripOrchestrator, get_agent_catalog
from engine.availability import check_attraction_availability, check_hotel_availability
from engine.customizer import customize_trip_plan
from engine.link_resolver import resolve_place_via_osm, verify_url_reachable
from engine.nearby_cities import (
    SPOT_TYPE_CATALOG,
    discover_nearby_city_spots,
    suggest_nearby_cities,
)
from engine.gemini_client import (
    ALLOWED_MODELS,
    DEFAULT_MODEL,
    HAS_GENAI_SDK,
    GeminiInteractionsRunner,
    load_dotenv_file,
)
from engine.trip_math import (
    DEFAULT_CUISINES,
    DEFAULT_DIETARY_OPTIONS,
    DEFAULT_VEHICLE,
    FUEL_BRAND_PREFERENCE,
    compute_effective_rating,
    estimate_trip_cost,
    plan_bmw_x3_fuel_budget,
    recommend_trip_duration,
    select_best_fuel_stop,
)
from engine.vehicle_specs import VEHICLE_CATALOG, lookup_vehicle_specs

load_dotenv_file(os.path.join(BASE_DIR, ".env"))


class TripPlannerHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write(f"[trip-planner] {self.address_string()} - {fmt % args}\n")

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw.strip() else {}

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "api_version": "2.3",
                    "has_env_api_key": bool(os.environ.get("GEMINI_API_KEY")),
                    "has_genai_sdk": HAS_GENAI_SDK,
                    "default_model": os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL,
                    "allowed_models": list(ALLOWED_MODELS),
                    "vehicle_default": DEFAULT_VEHICLE,
                    "vehicle_catalog": VEHICLE_CATALOG,
                    "cuisine_defaults": DEFAULT_CUISINES,
                    "dietary_defaults": DEFAULT_DIETARY_OPTIONS,
                    "spot_type_catalog": SPOT_TYPE_CATALOG,
                    "fuel_brand_preference": FUEL_BRAND_PREFERENCE,
                    "agents": get_agent_catalog(),
                },
            )
            return

        # Serve static frontend files
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        safe_path = os.path.normpath(os.path.join(STATIC_DIR, rel))
        if not safe_path.startswith(STATIC_DIR) or not os.path.isfile(safe_path):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {path}"})
            return

        ctype, _ = mimetypes.guess_type(safe_path)
        with open(safe_path, "rb") as fh:
            data = fh.read()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            payload = self._read_json_body()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON body: {exc}"})
            return

        if path == "/api/plan/stream":
            self._handle_plan_stream(payload)
            return

        if path == "/api/plan":
            try:
                orch = TripOrchestrator(
                    api_key=payload.get("api_key"),
                    model=payload.get("model"),
                    force_demo=bool(payload.get("force_demo", False)),
                )
                result = orch.execute(payload)
                self._send_json(HTTPStatus.OK, result)
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
            return

        if path == "/api/customize":
            try:
                plan = payload.get("plan")
                if not isinstance(plan, dict):
                    raise ValueError("Missing 'plan' object in request body.")
                customized = customize_trip_plan(
                    plan=plan,
                    selected_hotel_name=payload.get("selected_hotel_name"),
                    selected_route_option_id=payload.get("selected_route_option_id"),
                    selected_spot_names=payload.get("selected_spot_names"),
                    scenic_pace=payload.get("scenic_pace") or "balanced",
                )
                self._send_json(HTTPStatus.OK, customized)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/availability":
            try:
                item_type = (payload.get("item_type") or "hotel").strip().lower()
                destination = (payload.get("destination") or "").strip()
                use_live = bool(payload.get("use_live", False))
                runner = (
                    GeminiInteractionsRunner(api_key=payload.get("api_key"), model=payload.get("model"))
                    if use_live
                    else None
                )
                if item_type == "hotel":
                    res = check_hotel_availability(
                        hotel=payload.get("hotel") or {"name": payload.get("name", "Hotel")},
                        destination=destination,
                        start_date=payload.get("start_date") or "",
                        nights=max(1, int(payload.get("nights") or 3)),
                        travelers=max(1, int(payload.get("travelers") or 2)),
                        rooms=max(1, int(payload.get("rooms") or 1)),
                        runner=runner,
                        use_live=use_live,
                    )
                else:
                    res = check_attraction_availability(
                        spot=payload.get("spot") or {"name": payload.get("name", "Attraction")},
                        destination=destination,
                        target_date_str=payload.get("target_date") or payload.get("start_date") or "",
                        scheduled_day_num=payload.get("scheduled_day"),
                        trip_start_date=payload.get("trip_start_date") or payload.get("start_date"),
                        trip_days=int(payload.get("trip_days") or 4),
                        runner=runner,
                        use_live=use_live,
                    )
                self._send_json(HTTPStatus.OK, res)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/vehicle/specs":
            try:
                v_name = (payload.get("vehicle_name") or "BMW X3").strip()
                use_live = bool(payload.get("use_live", True))
                runner = (
                    GeminiInteractionsRunner(api_key=payload.get("api_key"), model=payload.get("model"))
                    if use_live
                    else None
                )
                specs = lookup_vehicle_specs(
                    vehicle_name=v_name,
                    runner=runner,
                    use_live=use_live,
                    allow_network=bool(payload.get("allow_network", True)),
                )
                self._send_json(HTTPStatus.OK, specs)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/nearby-cities":
            try:
                destination = (payload.get("destination") or "").strip()
                use_live = bool(payload.get("use_live", False))
                runner = (
                    GeminiInteractionsRunner(api_key=payload.get("api_key"), model=payload.get("model"))
                    if use_live
                    else None
                )
                cities = suggest_nearby_cities(
                    destination=destination,
                    dest_coords=payload.get("dest_coords"),
                    runner=runner,
                    use_live=use_live,
                )
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "destination": destination,
                        "nearby_cities": cities,
                        "spot_type_catalog": SPOT_TYPE_CATALOG,
                    },
                )
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/nearby-spots":
            try:
                nearby_city = (payload.get("nearby_city") or payload.get("city") or "").strip()
                spot_types = payload.get("spot_types") or ["museums", "scenic_drives", "heritage"]
                destination = (payload.get("destination") or "").strip()
                use_live = bool(payload.get("use_live", False))
                runner = (
                    GeminiInteractionsRunner(api_key=payload.get("api_key"), model=payload.get("model"))
                    if use_live
                    else None
                )
                res = discover_nearby_city_spots(
                    nearby_city=nearby_city,
                    spot_types=spot_types,
                    destination=destination,
                    dest_coords=payload.get("dest_coords"),
                    runner=runner,
                    use_live=use_live,
                    allow_network=bool(payload.get("allow_network", True)),
                )
                self._send_json(HTTPStatus.OK, res)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/links/resolve":
            try:
                place_name = (payload.get("name") or "").strip()
                city = (payload.get("city") or payload.get("destination") or "").strip()
                existing_url = (payload.get("url") or "").strip()
                verify_existing = bool(payload.get("verify", False))
                osm = resolve_place_via_osm(place_name, city) if place_name else {"website": None, "address": None, "osm_url": None}
                verified_ok = None
                resolved_url = osm.get("website") or existing_url or None
                if verify_existing and resolved_url:
                    verified_ok, final_u = verify_url_reachable(resolved_url)
                    if verified_ok and final_u:
                        resolved_url = final_u
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "name": place_name,
                        "city": city,
                        "official_url": resolved_url,
                        "address": osm.get("address"),
                        "osm_url": osm.get("osm_url"),
                        "verified": verified_ok,
                    },
                )
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/tools/fuel":
            try:
                res = select_best_fuel_stop(
                    payload.get("candidates") or [],
                    min_octane=int(payload.get("min_octane", 89)),
                    max_spread=float(payload.get("max_spread", 0.20)),
                )
                if payload.get("one_way_miles"):
                    res["fuel_budget"] = plan_bmw_x3_fuel_budget(
                        one_way_miles=float(payload["one_way_miles"]),
                        stay_days=int(payload.get("days", 4)),
                        mpg=float(payload.get("mpg", 30.0)),
                        tank_gallons=float(payload.get("tank_gallons", 17.2)),
                        vehicle_name=payload.get("vehicle_name") or "BMW X3",
                        stop_evaluations=[res],
                    )
                self._send_json(HTTPStatus.OK, res)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/tools/rating":
            try:
                res = compute_effective_rating(
                    platforms=payload.get("platforms") or [],
                    recent_rating_5=payload.get("recent_rating_5"),
                    recent_trend=payload.get("recent_trend", "stable"),
                )
                self._send_json(HTTPStatus.OK, res)
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if path == "/api/tools/budget":
            try:
                budget = estimate_trip_cost(
                    mode=payload.get("mode", "road"),
                    nights=max(1, int(payload.get("nights", 3))),
                    travelers=max(1, int(payload.get("travelers", 2))),
                    rooms=max(1, int(payload.get("rooms", 1))),
                    avg_hotel_nightly_rate=float(payload.get("avg_hotel_nightly_rate", 180.0)),
                    hotel_tax_rate=float(payload.get("hotel_tax_rate", 0.145)),
                    free_breakfast_included=bool(payload.get("free_breakfast_included", True)),
                    one_way_miles=float(payload.get("one_way_miles", 600.0)),
                    avg_fuel_price=float(payload.get("avg_fuel_price", 3.60)),
                    vehicle_mpg=float(payload.get("vehicle_mpg", 30.0)),
                    vehicle_name=payload.get("vehicle_name") or "BMW X3",
                    tank_gallons=float(payload.get("tank_gallons", 17.2)),
                    round_trip_flight_per_person=float(payload.get("round_trip_flight_per_person", 360.0)),
                    daily_dining_per_person=float(payload.get("daily_dining_per_person", 75.0)),
                    attractions_per_person=float(payload.get("attractions_per_person", 95.0)),
                )
                duration = recommend_trip_duration(
                    mode=payload.get("mode", "road"),
                    requested_days=max(2, int(payload.get("nights", 3)) + 1),
                    one_way_drive_hours=float(payload.get("one_way_drive_hours", 0.0)),
                    one_way_flight_hours=float(payload.get("one_way_flight_hours", 0.0)),
                    must_see_spots=int(payload.get("must_see_spots", 6)),
                )
                self._send_json(HTTPStatus.OK, {"budget": budget, "duration": duration})
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})

    def _handle_plan_stream(self, payload: Dict[str, Any]) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()

        write_lock = threading.Lock()

        def emit(event_name: str, data: Dict[str, Any]) -> None:
            chunk = f"event: {event_name}\ndata: {json.dumps(data)}\n\n".encode("utf-8")
            with write_lock:
                try:
                    self.wfile.write(chunk)
                    self.wfile.flush()
                except BrokenPipeError:
                    pass

        try:
            orch = TripOrchestrator(
                api_key=payload.get("api_key"),
                model=payload.get("model"),
                force_demo=bool(payload.get("force_demo", False)),
            )
            orch.execute(payload, emit=emit)
        except Exception as exc:
            emit("fatal_error", {"error": str(exc), "trace": traceback.format_exc()})


def main() -> int:
    parser = argparse.ArgumentParser(description="Multi-Agent Trip Planner Web App")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default 8765)")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), TripPlannerHandler)
    print(f"\n  Trip Planner Multi-Agent Web App running at http://{args.host}:{args.port}")
    print(f"  Mode: {'Live Gemini (' + (os.environ.get('GEMINI_MODEL') or DEFAULT_MODEL) + ')' if os.environ.get('GEMINI_API_KEY') else 'Interactive Demo (add GEMINI_API_KEY in UI or .env for Live Search)'}")
    print("  Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Trip Planner server...")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
