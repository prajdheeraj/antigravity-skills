"""8 Dedicated Specialist Agents + 3-Wave Parallel TripOrchestrator.

Each task requested by the user is implemented as an explicit, independent agent class:
  Wave 1:
    1. RouteStopoverAgent       — End-to-end road/flight route, stopovers, spots to visit
  Wave 2 (Concurrent):
    2. WeatherRouteAgent        — Weather along every route segment & destination day
    3. FuelOptimizerAgent       — BMW X3 (30 MPG) fuel stops with brand pref + min 89 + >$0.20 rule
    4. HotelScoutAgent          — 3-star+ hotels (heated pool, free breakfast/restaurant, free parking, free Wi-Fi)
    5. RestaurantDiningAgent    — Restaurants with Chicken, Veg & Goat Meat options
  Wave 3A:
    6. ReviewAggregatorAgent    — Cross-platform recent reviews (Google, Hotels.com, TripAdvisor, Booking, Yelp) -> Effective Rating
  Wave 3B (Concurrent):
    7. ItineraryDurationAgent   — Day-by-day itinerary + Optimal Trip Length recommendation
    8. CostEstimatorAgent       — Itemized Low/Expected/Comfort budget (BMW X3 30 MPG or Flight + Rental)
"""

from __future__ import annotations

import concurrent.futures
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from engine.customizer import customize_trip_plan
from engine.demo_data import build_demo_bundle
from engine.gemini_client import GeminiInteractionsRunner
from engine.link_resolver import enrich_items_with_verified_links
from engine.trip_math import (
    DEFAULT_CUISINES,
    DEFAULT_DIETARY_OPTIONS,
    compute_effective_rating,
    estimate_trip_cost,
    plan_bmw_x3_fuel_budget,
    recommend_trip_duration,
    select_best_fuel_stop,
)
from engine.vehicle_specs import compute_safe_refuel_interval


def _clean_pref_list(raw: Any, default: List[str]) -> List[str]:
    if isinstance(raw, list):
        vals = [str(x).strip() for x in raw if str(x).strip()]
        return vals if vals else list(default)
    if isinstance(raw, str) and raw.strip():
        vals = [x.strip() for x in raw.split(",") if x.strip()]
        return vals if vals else list(default)
    return list(default)


@dataclass
class AgentResult:
    agent_id: str
    display_name: str
    wave: str
    status: str  # "completed" | "error"
    duration_ms: int
    data: Dict[str, Any]
    citations: List[Dict[str, str]] = field(default_factory=list)
    mode_used: str = "demo"
    error: Optional[str] = None


class BaseTripAgent:
    """Base class for every individual specialist trip-planning agent."""

    agent_id: str = "base-agent"
    display_name: str = "Base Agent"
    role_summary: str = ""
    wave: str = "1"
    use_google_search: bool = True

    def system_instruction(self) -> str:
        raise NotImplementedError

    def json_schema(self) -> Dict[str, Any]:
        raise NotImplementedError

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        raise NotImplementedError

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        return raw_data

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def run(
        self,
        req: Dict[str, Any],
        ctx: Dict[str, Any],
        runner: Optional[GeminiInteractionsRunner],
        demo_bundle: Optional[Dict[str, Any]],
        force_demo: bool = False,
    ) -> AgentResult:
        t0 = time.time()
        use_live = (not force_demo) and runner is not None and runner.is_configured
        try:
            if use_live:
                raw, citations = runner.run_json_agent(
                    system_instruction=self.system_instruction(),
                    user_prompt=self.build_prompt(req, ctx),
                    json_schema=self.json_schema(),
                    use_google_search=self.use_google_search,
                )
                ctx[f"_citations_{self.agent_id}"] = citations
                processed = self.post_process(raw, req, ctx)
                mode_used = f"live ({runner.model} via {runner.transport_name})"
            else:
                # Brief staggered pause so the live 3-wave visualization is readable in Demo Mode
                time.sleep(0.28)
                assert demo_bundle is not None
                raw = self.demo_execute(req, ctx, demo_bundle)
                processed = self.post_process(raw, req, ctx)
                citations = []
                mode_used = "interactive-demo + deterministic-math"

            return AgentResult(
                agent_id=self.agent_id,
                display_name=self.display_name,
                wave=self.wave,
                status="completed",
                duration_ms=int((time.time() - t0) * 1000),
                data=processed,
                citations=citations,
                mode_used=mode_used,
            )
        except Exception as exc:
            return AgentResult(
                agent_id=self.agent_id,
                display_name=self.display_name,
                wave=self.wave,
                status="error",
                duration_ms=int((time.time() - t0) * 1000),
                data={},
                citations=[],
                mode_used="live" if use_live else "demo",
                error=str(exc),
            )


# ---------------------------------------------------------------------------
# 1. Route & Stopover Agent (Wave 1)
# ---------------------------------------------------------------------------

class RouteStopoverAgent(BaseTripAgent):
    agent_id = "route-stopover-agent"
    display_name = "Route & Stopover Strategist"
    role_summary = "Plans start-to-end road route with spaced stops or flight corridor + top spots to visit."
    wave = "Wave 1"

    def system_instruction(self) -> str:
        return (
            "You are the Route & Stopover Strategist agent. Use Google Search to verify real highways, "
            "distances, drive hours, stopover towns, airports, accurate GPS coordinates (lat/lng), and top attractions. "
            "Provide at least 2 selectable route_options (e.g., 'fastest' direct corridor and 'scenic' scenic-byway/detour option) "
            "with ordered [lat, lng] waypoints for interactive mapping. "
            "For ROAD trips: space rest/scenic stops every 2-3 hours (130-200 miles), mark vehicle refuel zones "
            "based on the user's vehicle tank capacity and MPG (keeping ~25% fuel reserve), and add overnight stopovers if one-way drive > 7.5 hours. "
            "For FLIGHT trips: pick best airports, typical nonstop/1-stop airlines, flight time, round-trip fare estimate, "
            "and scenic destination day-trip loops. Also include 3-4 concrete nearby_cities (actual named cities/towns within 25-115 miles of the destination for optional day trips). Return strictly valid JSON matching the schema."
        )

    def json_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "mode": {"type": "string"},
                "origin": {"type": "string"},
                "destination": {"type": "string"},
                "origin_coords": {"type": "object", "properties": {"lat": {"type": "number"}, "lng": {"type": "number"}}},
                "destination_coords": {"type": "object", "properties": {"lat": {"type": "number"}, "lng": {"type": "number"}}},
                "primary_corridor": {"type": "string"},
                "alternative_route": {"type": "string"},
                "one_way_miles": {"type": "number"},
                "one_way_drive_hours": {"type": "number"},
                "one_way_flight_hours": {"type": "number"},
                "round_trip_flight_per_person": {"type": "number"},
                "time_zone_note": {"type": "string"},
                "tolls_round_trip_estimate": {"type": "number"},
                "route_options": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "badge": {"type": "string"},
                            "corridor": {"type": "string"},
                            "one_way_miles": {"type": "number"},
                            "one_way_drive_hours": {"type": "number"},
                            "scenic_score": {"type": "number"},
                            "description": {"type": "string"},
                            "waypoints": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                            "highlight_spots": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["id", "name", "corridor", "one_way_miles", "description", "waypoints"],
                    },
                },
                "stopovers": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "order": {"type": "integer"},
                            "city": {"type": "string"},
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                            "cumulative_miles": {"type": "number"},
                            "cumulative_hours": {"type": "number"},
                            "stop_type": {"type": "string"},
                            "dwell_minutes": {"type": "integer"},
                            "why": {"type": "string"},
                        },
                        "required": ["order", "city", "lat", "lng", "stop_type", "why"],
                    },
                },
                "spots_to_visit": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "name": {"type": "string"},
                            "area": {"type": "string"},
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                            "category": {"type": "string"},
                            "is_scenic": {"type": "boolean"},
                            "default_selected": {"type": "boolean"},
                            "estimated_hours": {"type": "number"},
                            "ticket_estimate": {"type": "number"},
                            "best_time": {"type": "string"},
                            "hours": {"type": "string"},
                            "closed_days": {"type": "array", "items": {"type": "string"}},
                            "timed_entry_required": {"type": "boolean"},
                            "booking_note": {"type": "string"},
                            "official_booking_url": {"type": "string"},
                            "address": {"type": "string"},
                            "why": {"type": "string"},
                        },
                        "required": ["name", "area", "lat", "lng", "category", "is_scenic", "why"],
                    },
                },
                "nearby_cities": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "city": {"type": "string"},
                            "distance_miles": {"type": "number"},
                            "drive_minutes": {"type": "integer"},
                            "direction": {"type": "string"},
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                            "tagline": {"type": "string"},
                        },
                        "required": ["city", "distance_miles", "drive_minutes", "tagline"],
                    },
                },
            },
            "required": ["mode", "origin", "destination", "primary_corridor", "one_way_miles", "stopovers", "spots_to_visit"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        safe_refuel = compute_safe_refuel_interval(req["tank_gallons"], req["mpg"])
        return (
            f"Plan the route and stopovers for a {req['mode'].upper()} trip from {req['origin']} "
            f"to {req['destination']} starting around {req['start_date']} for {req['days']} days "
            f"({req['travelers']} travelers). Vehicle (if road): {req['vehicle_name']} averaging {req['mpg']} MPG "
            f"with a {req['tank_gallons']} gal fuel tank (plan refuel zones roughly every ~{safe_refuel:.0f} miles). "
            f"Include 4-6 well-spaced stopovers (with enough rest/fuel/scenic stops) and 6-8 standout spots to visit."
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        return demo_bundle["route"]

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        citations = ctx.get(f"_citations_{self.agent_id}") or []
        spots = enrich_items_with_verified_links(
            raw_data.get("spots_to_visit") or [],
            destination=req.get("destination", ""),
            citations=citations,
            url_field="official_booking_url",
            allow_network=False,
        )
        return {**raw_data, "spots_to_visit": spots}


# ---------------------------------------------------------------------------
# 2. Weather Along Route Agent (Wave 2)
# ---------------------------------------------------------------------------

class WeatherRouteAgent(BaseTripAgent):
    agent_id = "weather-route-agent"
    display_name = "Route Weather Analyst"
    role_summary = "Forecasts weather along every highway leg, stopover city, and stay day."
    wave = "Wave 2"

    def system_instruction(self) -> str:
        return (
            "You are the Route & Destination Weather Analyst agent. Use Google Search to check either "
            "live multi-day forecasts (if within 14 days) or reliable seasonal climate normals (if farther out) "
            "for the origin, every route stopover city, and the destination. Clearly flag driving or flight weather "
            "hazards (snow, rain, crosswinds, heat, fog) and provide practical packing tips. Return valid JSON."
        )

    def json_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "forecast_basis": {"type": "string"},
                "route_segments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "location": {"type": "string"},
                            "high_f": {"type": "number"},
                            "low_f": {"type": "number"},
                            "conditions": {"type": "string"},
                            "precip_pct": {"type": "integer"},
                            "impact": {"type": "string"},
                        },
                        "required": ["location", "high_f", "low_f", "conditions", "impact"],
                    },
                },
                "daily_outlook": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "day": {"type": "string"},
                            "high_f": {"type": "number"},
                            "low_f": {"type": "number"},
                            "conditions": {"type": "string"},
                            "best_window": {"type": "string"},
                        },
                        "required": ["day", "high_f", "low_f", "conditions"],
                    },
                },
                "hazards": {"type": "array", "items": {"type": "string"}},
                "packing_tips": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["forecast_basis", "route_segments", "daily_outlook", "hazards", "packing_tips"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        route = ctx.get("route-stopover-agent", {})
        stops = [s.get("city", "") for s in route.get("stopovers", [])]
        return (
            f"Check weather for a {req['mode']} trip from {req['origin']} to {req['destination']} "
            f"starting {req['start_date']} for {req['days']} days. "
            f"Route corridor: {route.get('primary_corridor', '')}. Stopovers: {', '.join(stops)}."
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        return demo_bundle["weather"]


# ---------------------------------------------------------------------------
# 3. BMW X3 Fuel Station Optimizer Agent (Wave 2)
# ---------------------------------------------------------------------------

class FuelOptimizerAgent(BaseTripAgent):
    agent_id = "fuel-optimizer-agent"
    display_name = "Vehicle Fuel Optimizer"
    role_summary = "Finds lowest-cost fuel stops for your vehicle's MPG, tank size & min octane (Shell > Costco > Walmart > Sam's > Mobil > Exxon; >$0.20 override)."
    wave = "Wave 2"

    def system_instruction(self) -> str:
        return (
            "You are the Vehicle Fuel Station Optimizer agent. Use Google Search to find real gas stations "
            "at each refuel corridor along the route (and destination top-off) specifically from these 6 preferred brands "
            "in preference order: 1. Shell, 2. Costco, 3. Walmart Gas (incl. Murphy USA), 4. Sam's Club Gas, 5. Mobil, 6. Exxon. "
            "Report real addresses and current/recent local prices per gallon for grades 87, 89, 91, and/or 93 "
            "(note Costco typically has 87 & 91/93). Our deterministic engine will apply the user's minimum octane rule, "
            "91/93 preference for Costco & Shell, and the >$0.20/gal cheapest-qualifying price override. Return valid JSON."
        )

    def json_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "price_source_note": {"type": "string"},
                "stops": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "stop_name": {"type": "string"},
                            "mile_marker": {"type": "number"},
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                            "hours_note": {"type": "string"},
                            "candidates": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "brand": {"type": "string"},
                                        "name": {"type": "string"},
                                        "location": {"type": "string"},
                                        "address": {"type": "string"},
                                        "lat": {"type": "number"},
                                        "lng": {"type": "number"},
                                        "detour_miles": {"type": "number"},
                                        "grades": {
                                            "type": "object",
                                            "properties": {
                                                "87": {"type": "number"},
                                                "89": {"type": "number"},
                                                "91": {"type": "number"},
                                                "93": {"type": "number"},
                                            },
                                        },
                                    },
                                    "required": ["brand", "name", "location", "grades"],
                                },
                            },
                        },
                        "required": ["stop_name", "candidates"],
                    },
                },
            },
            "required": ["stops"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        route = ctx.get("route-stopover-agent", {})
        stops = [f"{s.get('city')} (~{s.get('cumulative_miles', 0)} mi)" for s in route.get("stopovers", [])]
        safe_refuel = compute_safe_refuel_interval(req["tank_gallons"], req["mpg"])
        if req["mode"] == "road":
            return (
                f"Find real gas station candidates along {route.get('primary_corridor', '')} "
                f"from {req['origin']} to {req['destination']} (~{route.get('one_way_miles', 500)} miles one-way) "
                f"for a {req['vehicle_name']} averaging {req['mpg']} MPG with a {req['tank_gallons']} gal tank "
                f"(plan refuel zones every ~{safe_refuel:.0f} miles + destination top-off; minimum {req['min_octane']} octane). "
                f"Corridor stops: {', '.join(stops)}. Include at least 3-4 candidate stations per refuel zone from "
                f"Shell, Costco, Walmart Gas, Sam's Club Gas, Mobil, Exxon with recent local 87, 89, and 91/93 prices."
            )
        return (
            f"Find 3-4 low-cost fuel station candidates near {req['destination']} airport / hotel area for a rental car "
            f"return top-off from Shell, Costco, Walmart Gas, Sam's Club Gas, Mobil, Exxon with current local 87, 89, and 91/93 prices."
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "price_source_note": f"Representative local corridor prices evaluated live with deterministic {req['vehicle_name']} arbitrage rules.",
            "stops": demo_bundle["fuel_stops_raw"],
        }

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Deterministically run our exact vehicle fuel arbitrage & consumption math."""
        min_octane = int(req.get("min_octane", 89))
        max_spread = float(req.get("max_spread", 0.20))
        mpg = float(req.get("mpg", 30.0))
        tank_gallons = float(req.get("tank_gallons", 17.2))
        vehicle_name = (req.get("vehicle_name") or "BMW X3").strip()

        evaluated_stops = []
        for idx, stop in enumerate(raw_data.get("stops") or []):
            eval_res = select_best_fuel_stop(
                stop.get("candidates") or [],
                min_octane=min_octane,
                max_spread=max_spread,
            )
            evaluated_stops.append({
                "stop_name": stop.get("stop_name", f"Fuel Stop {idx + 1}"),
                "mile_marker": stop.get("mile_marker"),
                "lat": stop.get("lat"),
                "lng": stop.get("lng"),
                "hours_note": stop.get("hours_note", ""),
                **eval_res,
            })

        route = ctx.get("route-stopover-agent", {})
        is_road = (req.get("mode") or "road").lower() == "road"
        one_way = float(route.get("one_way_miles") or 500.0) if is_road else 0.0
        local_miles = None if is_road else max(50.0, float(req.get("days", 4)) * 40.0)

        fuel_budget = plan_bmw_x3_fuel_budget(
            one_way_miles=one_way,
            round_trip=is_road,
            local_miles=local_miles,
            stay_days=int(req.get("days", 4)),
            mpg=mpg if is_road else 28.0,
            tank_gallons=tank_gallons if is_road else 15.0,
            stop_evaluations=evaluated_stops,
            vehicle_name=vehicle_name if is_road else "Rental Car",
        )

        return {
            "policy_summary": (
                f"{vehicle_name} ({mpg:.1f} MPG · {tank_gallons:.1f} gal tank) | "
                f"Brand Order: Shell > Costco > Walmart Gas > Sam's Club Gas > Mobil > Exxon | "
                f"Min {min_octane} Octane | >${max_spread:.2f}/gal Price Override Active"
            ),
            "price_source_note": raw_data.get("price_source_note", ""),
            "fuel_budget": fuel_budget,
            "stops": evaluated_stops,
        }


# ---------------------------------------------------------------------------
# 4. 3-Star+ Hotel & Amenities Scout Agent (Wave 2)
# ---------------------------------------------------------------------------

class HotelScoutAgent(BaseTripAgent):
    agent_id = "hotel-scout-agent"
    display_name = "3-Star+ Hotel Specialist"
    role_summary = "Filters 3★+ hotels with great ambiance, heated pool, free breakfast/restaurant, free parking & Wi-Fi."
    wave = "Wave 2"

    def system_instruction(self) -> str:
        return (
            "You are the 3-Star+ Hotel & Amenities Specialist agent. Use Google Search to find 3-4 genuinely top-rated "
            "3-star or higher hotels at the destination (and overnight stopover if needed) that satisfy ALL requirements: "
            "(1) 3-star or higher, (2) amazing recent reviews, (3) inviting ambiance, (4) free breakfast OR on-site restaurant, "
            "(5) verified HEATED swimming pool, (6) included FREE parking, (7) free Wi-Fi. "
            "Never include properties with paid-only parking unless explicitly unavoidable, and always note verification details. "
            "Return strictly valid JSON."
        )

    def json_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "hotels": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "star_rating": {"type": "number"},
                            "location": {"type": "string"},
                            "address": {"type": "string"},
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                            "nightly_rate": {"type": "number"},
                            "tax_rate": {"type": "number"},
                            "official_booking_url": {"type": "string"},
                            "ambiance": {"type": "string"},
                            "best_for": {"type": "string"},
                            "amenities": {
                                "type": "object",
                                "properties": {
                                    "three_star_plus": {"type": "boolean"},
                                    "heated_pool": {"type": "string"},
                                    "dining": {"type": "string"},
                                    "free_breakfast": {"type": "boolean"},
                                    "free_parking": {"type": "string"},
                                    "free_wifi": {"type": "string"},
                                },
                                "required": ["three_star_plus", "heated_pool", "dining", "free_breakfast", "free_parking", "free_wifi"],
                            },
                        },
                        "required": ["name", "star_rating", "location", "nightly_rate", "ambiance", "amenities"],
                    },
                },
                "watch_outs": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["hotels"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        return (
            f"Find 3-4 verified 3-star+ hotels in {req['destination']} for {req['travelers']} travelers "
            f"({req['rooms']} room(s)) around {req['start_date']}. Must have great reviews, great ambiance, "
            f"heated swimming pool, free breakfast OR on-site restaurant, included free parking, and free Wi-Fi."
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "hotels": demo_bundle["hotels"],
            "watch_outs": [
                "Always double-check heated pool seasonal maintenance windows 48 hours before arrival.",
                "Shortlisted properties include complimentary parking, saving $25–$55/night compared to downtown garages.",
            ],
        }

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        citations = ctx.get(f"_citations_{self.agent_id}") or []
        hotels = enrich_items_with_verified_links(
            raw_data.get("hotels") or [],
            destination=req.get("destination", ""),
            citations=citations,
            url_field="official_booking_url",
            allow_network=False,
        )
        return {**raw_data, "hotels": hotels}


# ---------------------------------------------------------------------------
# 5. Restaurant & Dining Scout Agent (Chicken, Veg & Goat) (Wave 2)
# ---------------------------------------------------------------------------

class RestaurantDiningAgent(BaseTripAgent):
    agent_id = "restaurant-dining-agent"
    display_name = "Culinary & Dining Scout"
    role_summary = "Curates user-feedback-praised restaurants matching your chosen cuisines and dietary/protein preferences."
    wave = "Wave 2"

    def system_instruction(self) -> str:
        return (
            "You are the Culinary & Dining Scout agent. Use Google Search to find real, currently open, "
            "strongly diner-praised restaurants at the destination (and key road stopovers) driven by recent "
            "user feedback on Google Reviews, Yelp, and TripAdvisor. "
            "Prioritize the exact cuisines and dietary/protein preferences requested in the prompt (for example "
            "Mexican, Mediterranean, Indian, Italian, Thai, Seafood, etc., and requested options such as chicken, "
            "vegetarian, goat meat, seafood, vegan, halal, or gluten-free). "
            "Summarize what real diners praise in user_feedback_summary. Return strictly valid JSON."
        )

    def json_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "restaurants": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "cuisine": {"type": "string"},
                            "cuisine_group": {"type": "string"},
                            "location": {"type": "string"},
                            "address": {"type": "string"},
                            "official_url": {"type": "string"},
                            "reservation_url": {"type": "string"},
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                            "price_tier": {"type": "string"},
                            "avg_per_person": {"type": "number"},
                            "chicken_pick": {"type": "string"},
                            "veg_pick": {"type": "string"},
                            "goat_pick": {"type": "string"},
                            "seafood_pick": {"type": "string"},
                            "ambiance": {"type": "string"},
                            "user_feedback_summary": {"type": "string"},
                        },
                        "required": ["name", "cuisine", "cuisine_group", "location", "chicken_pick", "veg_pick", "goat_pick", "user_feedback_summary"],
                    },
                }
            },
            "required": ["restaurants"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        route = ctx.get("route-stopover-agent", {})
        stops = [s.get("city", "") for s in route.get("stopovers", [])[:3]]
        cuisines_str = ", ".join(req.get("cuisines") or DEFAULT_CUISINES)
        dietary_str = ", ".join(req.get("dietary_options") or DEFAULT_DIETARY_OPTIONS)
        return (
            f"Find 6 outstanding restaurants in {req['destination']} based on recent user feedback "
            + (f"(plus 1 great stopover lunch option near {', '.join(stops)}) " if req["mode"] == "road" and stops else "")
            + f"explicitly matching the traveler's preferred cuisines: {cuisines_str}. "
            f"Every recommendation should strongly cover their dietary/protein preferences: {dietary_str}. "
            "Include accurate GPS lat/lng, cuisine_group matching one of their preferred cuisines, signature dishes "
            "(chicken_pick, veg_pick, goat_pick, and seafood_pick if relevant), and what recent diners rave about."
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        return {"restaurants": demo_bundle["restaurants"]}

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        citations = ctx.get(f"_citations_{self.agent_id}") or []
        rests = enrich_items_with_verified_links(
            raw_data.get("restaurants") or [],
            destination=req.get("destination", ""),
            citations=citations,
            url_field="official_url",
            allow_network=False,
        )
        return {"restaurants": rests}


# ---------------------------------------------------------------------------
# 6. Cross-Platform Review & Effective Rating Auditor Agent (Wave 3A)
# ---------------------------------------------------------------------------

class ReviewAggregatorAgent(BaseTripAgent):
    agent_id = "review-aggregator-agent"
    display_name = "Cross-Platform Review Auditor"
    role_summary = "Audits recent reviews on Google, Hotels.com, TripAdvisor, Booking.com & Yelp into Effective Ratings."
    wave = "Wave 3A"

    def system_instruction(self) -> str:
        return (
            "You are the Cross-Platform Review & Effective Rating Auditor agent. Use Google Search to check RECENT "
            "reviews (last 6-12 months) across multiple platforms — Google, Hotels.com (10-pt scale), TripAdvisor, "
            "Booking.com, Yelp, and AllTrails — for every hotel, spot to visit, and restaurant provided. "
            "Return exact platform scores, scales (5 or 10), approximate review counts, recent sentiment trend "
            "(improving/stable/mixed/declining), top recent pros, and any recent red flags (e.g., pool closed, "
            "parking fee added). Our deterministic engine will compute the normalized Effective Rating (/5.0)."
        )

    def json_schema(self) -> Dict[str, Any]:
        entry_schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "platforms": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "platform": {"type": "string"},
                            "rating": {"type": "number"},
                            "scale": {"type": "number"},
                            "review_count": {"type": "integer"},
                            "recent_note": {"type": "string"},
                        },
                        "required": ["platform", "rating", "scale", "review_count"],
                    },
                },
                "recent_rating_5": {"type": "number"},
                "recent_trend": {"type": "string"},
                "pros": {"type": "array", "items": {"type": "string"}},
                "red_flags": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["name", "platforms", "recent_trend", "pros", "red_flags"],
        }
        return {
            "type": "object",
            "properties": {
                "hotels": {"type": "array", "items": entry_schema},
                "spots": {"type": "array", "items": entry_schema},
                "restaurants": {"type": "array", "items": entry_schema},
            },
            "required": ["hotels", "spots", "restaurants"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        hotels = [h.get("name", "") for h in ctx.get("hotel-scout-agent", {}).get("hotels", [])]
        spots = [s.get("name", "") for s in ctx.get("route-stopover-agent", {}).get("spots_to_visit", [])]
        rests = [r.get("name", "") for r in ctx.get("restaurant-dining-agent", {}).get("restaurants", [])]
        return (
            f"Audit recent cross-platform reviews in {req['destination']} for:\n"
            f"- HOTELS (check Google, Hotels.com, TripAdvisor, Booking.com): {json.dumps(hotels)}\n"
            f"- SPOTS TO VISIT (check Google, TripAdvisor, Yelp/AllTrails): {json.dumps(spots)}\n"
            f"- RESTAURANTS (check Google, Yelp, TripAdvisor): {json.dumps(rests)}\n"
            "Return platform scores, counts, recent 6-12 month rating & trend, pros, and any red flags."
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        hotels_audits = [
            {"name": h["name"], **h["reviews_raw"]} for h in demo_bundle["hotels"] if h.get("reviews_raw")
        ]
        rest_audits = [
            {"name": r["name"], **r["reviews_raw"]} for r in demo_bundle["restaurants"] if r.get("reviews_raw")
        ]
        return {
            "hotels": hotels_audits,
            "spots": demo_bundle["spot_reviews"],
            "restaurants": rest_audits,
        }

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Run deterministic cross-platform Bayesian + recency Effective Rating math on every place."""
        def _score_list(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            scored = []
            for item in items or []:
                calc = compute_effective_rating(
                    platforms=item.get("platforms") or [],
                    recent_rating_5=item.get("recent_rating_5"),
                    recent_trend=item.get("recent_trend", "stable"),
                )
                eff = calc.get("effective_rating") or 0.0
                flags = item.get("red_flags") or []
                if eff >= 4.4:
                    verdict = "Top Pick"
                elif eff >= 4.0:
                    verdict = "Recommended"
                else:
                    verdict = "Review Caution"
                scored.append({
                    "name": item.get("name", "Unknown"),
                    **calc,
                    "pros": item.get("pros") or [],
                    "red_flags": flags,
                    "verdict": verdict,
                })
            scored.sort(key=lambda x: x.get("effective_rating") or 0.0, reverse=True)
            return scored

        return {
            "hotels": _score_list(raw_data.get("hotels") or []),
            "spots": _score_list(raw_data.get("spots") or []),
            "restaurants": _score_list(raw_data.get("restaurants") or []),
        }


# ---------------------------------------------------------------------------
# 7. Itinerary Architect & Optimal Duration Agent (Wave 3B)
# ---------------------------------------------------------------------------

class ItineraryDurationAgent(BaseTripAgent):
    agent_id = "itinerary-duration-agent"
    display_name = "Itinerary & Duration Optimizer"
    role_summary = "Builds weather-smart day-by-day plan and recommends optimal trip length."
    wave = "Wave 3B"
    use_google_search = False

    def system_instruction(self) -> str:
        return (
            "You are the Itinerary Architect & Optimal Trip Length Advisor agent. Synthesize the route, stopovers, "
            "weather, fuel stops, vetted 3-star+ hotels, chicken/veg/goat restaurants, and cross-platform Effective Ratings "
            "into a realistic, well-paced day-by-day timed itinerary. Also explain clearly whether the requested stay "
            "duration should be adjusted and how to adapt if the user's dates are fixed. Return strictly valid JSON."
        )

    def json_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "pacing_advice": {"type": "string"},
                "reservation_checklist": {"type": "array", "items": {"type": "string"}},
                "days": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "day": {"type": "integer"},
                            "title": {"type": "string"},
                            "weather": {"type": "string"},
                            "blocks": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "time": {"type": "string"},
                                        "activity": {"type": "string"},
                                        "tag": {"type": "string"},
                                    },
                                    "required": ["time", "activity", "tag"],
                                },
                            },
                        },
                        "required": ["day", "title", "blocks"],
                    },
                },
            },
            "required": ["pacing_advice", "days", "reservation_checklist"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        route = ctx.get("route-stopover-agent", {})
        weather = ctx.get("weather-route-agent", {})
        fuel = ctx.get("fuel-optimizer-agent", {})
        hotels = ctx.get("hotel-scout-agent", {})
        restaurants = ctx.get("restaurant-dining-agent", {})
        reviews = ctx.get("review-aggregator-agent", {})
        return (
            f"Build a {req['days']}-day itinerary for {req['mode'].upper()} trip {req['origin']} -> {req['destination']} "
            f"(start {req['start_date']}, {req['travelers']} travelers). Integrate these vetted agent outputs:\n"
            f"ROUTE: {json.dumps(route)[:2000]}\n"
            f"WEATHER: {json.dumps(weather)[:1200]}\n"
            f"FUEL STOPS: {json.dumps([s.get('selected') for s in fuel.get('stops', [])])[:1200]}\n"
            f"TOP HOTELS: {json.dumps([h.get('name') for h in hotels.get('hotels', [])])}\n"
            f"RESTAURANTS: {json.dumps(restaurants.get('restaurants', []))[:1600]}\n"
            f"EFFECTIVE RATINGS: {json.dumps({k: [(x['name'], x['effective_rating']) for x in v] for k, v in reviews.items()})[:1400]}\n"
            "Schedule outdoor spots during optimal weather windows, leave heated-pool downtime, and include dining picks."
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        cuisines_str = ", ".join(req.get("cuisines") or DEFAULT_CUISINES)
        dietary_str = ", ".join(req.get("dietary_options") or DEFAULT_DIETARY_OPTIONS)
        return {
            "pacing_advice": (
                f"Balanced travel-to-explore cadence with heated-pool unwind blocks, timed museum entries, "
                f"and top-rated {cuisines_str} dining ({dietary_str}) integrated without backtracking."
            ),
            "reservation_checklist": [
                "Book top 3-star+ hotel early to lock complimentary parking & courtyard/suite rooms.",
                f"Reserve dinner at top-rated {cuisines_str} dining rooms 3–5 days ahead.",
                "Reserve timed-entry museum / national monument passes before departure.",
                "Check Costco / Sam's Club gas station hours if arriving late evening (use Shell 24/7 backup).",
            ],
            "days": demo_bundle["itinerary_days"],
        }

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        route = ctx.get("route-stopover-agent", {})
        duration_rec = recommend_trip_duration(
            mode=req.get("mode", "road"),
            requested_days=int(req.get("days", 4)),
            one_way_drive_hours=float(route.get("one_way_drive_hours") or 0.0),
            one_way_flight_hours=float(route.get("one_way_flight_hours") or 0.0),
            must_see_spots=len(route.get("spots_to_visit") or []) or 6,
        )
        return {
            "duration_recommendation": duration_rec,
            "pacing_advice": raw_data.get("pacing_advice", ""),
            "reservation_checklist": raw_data.get("reservation_checklist") or [],
            "days": raw_data.get("days") or [],
        }


# ---------------------------------------------------------------------------
# 8. Trip Cost & Budget Estimator Agent (Wave 3B)
# ---------------------------------------------------------------------------

class CostEstimatorAgent(BaseTripAgent):
    agent_id = "cost-estimator-agent"
    display_name = "Trip Cost Estimator"
    role_summary = "Calculates itemized Low/Expected/Comfort budget (BMW X3 30 MPG fuel or flights, hotels, dining, savings)."
    wave = "Wave 3B"
    use_google_search = False

    def system_instruction(self) -> str:
        return (
            "You are the Trip Budget & Cost Estimator agent. Extract realistic numeric budget parameters "
            "(avg hotel rate, local tax rate, daily dining per person, attraction tickets per person, "
            "round-trip flight estimate for comparison, rental car daily rate) from the agent findings, "
            "plus 3 actionable money-saving tips. Our deterministic engine computes exact totals."
        )

    def json_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "avg_hotel_nightly_rate": {"type": "number"},
                "hotel_tax_rate": {"type": "number"},
                "free_breakfast_included": {"type": "boolean"},
                "daily_dining_per_person": {"type": "number"},
                "attractions_per_person": {"type": "number"},
                "round_trip_flight_per_person": {"type": "number"},
                "rental_car_per_day": {"type": "number"},
                "money_saving_tips": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["avg_hotel_nightly_rate", "daily_dining_per_person", "attractions_per_person", "money_saving_tips"],
        }

    def build_prompt(self, req: Dict[str, Any], ctx: Dict[str, Any]) -> str:
        route = ctx.get("route-stopover-agent", {})
        hotels = ctx.get("hotel-scout-agent", {}).get("hotels", [])
        restaurants = ctx.get("restaurant-dining-agent", {}).get("restaurants", [])
        return (
            f"Estimate per-unit budget inputs for {req['origin']} -> {req['destination']} ({req['mode']}, "
            f"{req['days']} days, {req['travelers']} travelers, {req['rooms']} rooms).\n"
            f"Hotels found: {json.dumps([{'name': h.get('name'), 'rate': h.get('nightly_rate'), 'tax': h.get('tax_rate'), 'free_bfast': h.get('amenities', {}).get('free_breakfast')} for h in hotels])}\n"
            f"Restaurants avg/person: {json.dumps([r.get('avg_per_person') for r in restaurants])}\n"
            f"Spot tickets: {json.dumps([s.get('ticket_estimate', 0) for s in route.get('spots_to_visit', [])])}\n"
            f"Route flight estimate if any: {route.get('round_trip_flight_per_person', 360)}"
        )

    def demo_execute(self, req: Dict[str, Any], ctx: Dict[str, Any], demo_bundle: Dict[str, Any]) -> Dict[str, Any]:
        hotels = demo_bundle["hotels"]
        top_hotel = hotels[0]
        tickets = sum(float(s.get("ticket_estimate") or 0.0) for s in demo_bundle["route"]["spots_to_visit"])
        v_name = req.get("vehicle_name") or "BMW X3"
        cuisines_str = ", ".join((req.get("cuisines") or DEFAULT_CUISINES)[:3])
        return {
            "avg_hotel_nightly_rate": float(top_hotel["nightly_rate"]),
            "hotel_tax_rate": float(top_hotel.get("tax_rate", 0.15)),
            "free_breakfast_included": bool(top_hotel["amenities"].get("free_breakfast", True)),
            "daily_dining_per_person": 78.0,
            "attractions_per_person": round(tickets, 2),
            "round_trip_flight_per_person": float(demo_bundle.get("flight_benchmark_per_person", 360.0)),
            "rental_car_per_day": 68.0,
            "money_saving_tips": [
                f"Use Shell Fuel Rewards ($0.05–$0.10/gal off) or Costco Gas to keep {v_name} fuel costs low.",
                "Free hotel parking saves ~$35/night (~$140+ on a 4-night stay) versus downtown garages.",
                f"Free hotel breakfast offsets ~$14/person/morning so you can splurge on top {cuisines_str} dinners.",
                "Book museum / national park combo passes online to save 15–20% on attraction fees.",
            ],
        }

    def post_process(self, raw_data: Dict[str, Any], req: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        route = ctx.get("route-stopover-agent", {})
        fuel = ctx.get("fuel-optimizer-agent", {})
        fuel_budget = fuel.get("fuel_budget") or {}

        mode = (req.get("mode") or "road").lower()
        req_days = max(2, int(req.get("days", 4)))
        req_nights = max(1, req_days - 1)
        travelers = max(1, int(req.get("travelers", 2)))
        rooms = max(1, int(req.get("rooms", 1)))
        mpg = float(req.get("mpg", 30.0))
        tank_gallons = float(req.get("tank_gallons", 17.2))
        vehicle_name = (req.get("vehicle_name") or "BMW X3").strip()

        avg_hotel = float(raw_data.get("avg_hotel_nightly_rate") or 180.0)
        tax_rate = float(raw_data.get("hotel_tax_rate") or 0.145)
        free_bfast = bool(raw_data.get("free_breakfast_included", True))
        daily_dining = float(raw_data.get("daily_dining_per_person") or 76.0)
        attractions = float(raw_data.get("attractions_per_person") or 95.0)
        flight_pp = float(raw_data.get("round_trip_flight_per_person") or route.get("round_trip_flight_per_person") or 360.0)
        rental_day = float(raw_data.get("rental_car_per_day") or 65.0)
        one_way_miles = float(route.get("one_way_miles") or 550.0)
        avg_fuel_price = float(fuel_budget.get("average_price_per_gal") or 3.65)
        tolls = float(route.get("tolls_round_trip_estimate") or 20.0)

        requested_budget = estimate_trip_cost(
            mode=mode,
            nights=req_nights,
            travelers=travelers,
            rooms=rooms,
            avg_hotel_nightly_rate=avg_hotel,
            hotel_tax_rate=tax_rate,
            free_breakfast_included=free_bfast,
            one_way_miles=one_way_miles,
            avg_fuel_price=avg_fuel_price,
            vehicle_mpg=mpg,
            vehicle_name=vehicle_name,
            tank_gallons=tank_gallons,
            tolls_round_trip=tolls,
            round_trip_flight_per_person=flight_pp,
            rental_car_per_day=rental_day,
            daily_dining_per_person=daily_dining,
            attractions_per_person=attractions,
        )

        # Also calculate recommended optimal duration cost and alternate mode (Road vs Flight) comparison!
        dur_rec = recommend_trip_duration(
            mode=mode,
            requested_days=req_days,
            one_way_drive_hours=float(route.get("one_way_drive_hours") or 0.0),
            one_way_flight_hours=float(route.get("one_way_flight_hours") or 0.0),
            must_see_spots=len(route.get("spots_to_visit") or []) or 6,
        )
        optimal_budget = estimate_trip_cost(
            mode=mode,
            nights=dur_rec["recommended_nights"],
            travelers=travelers,
            rooms=rooms,
            avg_hotel_nightly_rate=avg_hotel,
            hotel_tax_rate=tax_rate,
            free_breakfast_included=free_bfast,
            one_way_miles=one_way_miles,
            avg_fuel_price=avg_fuel_price,
            vehicle_mpg=mpg,
            vehicle_name=vehicle_name,
            tank_gallons=tank_gallons,
            tolls_round_trip=tolls,
            round_trip_flight_per_person=flight_pp,
            rental_car_per_day=rental_day,
            daily_dining_per_person=daily_dining,
            attractions_per_person=attractions,
        )

        alt_mode = "flight" if mode == "road" else "road"
        alt_mode_budget = estimate_trip_cost(
            mode=alt_mode,
            nights=req_nights,
            travelers=travelers,
            rooms=rooms,
            avg_hotel_nightly_rate=avg_hotel,
            hotel_tax_rate=tax_rate,
            free_breakfast_included=free_bfast,
            one_way_miles=one_way_miles,
            avg_fuel_price=avg_fuel_price,
            vehicle_mpg=mpg,
            vehicle_name=vehicle_name,
            tank_gallons=tank_gallons,
            tolls_round_trip=tolls,
            round_trip_flight_per_person=flight_pp,
            rental_car_per_day=rental_day,
            daily_dining_per_person=daily_dining,
            attractions_per_person=attractions,
        )

        return {
            "requested_budget": requested_budget,
            "optimal_duration_budget": optimal_budget,
            "mode_comparison": {
                "primary_mode": mode,
                "primary_expected": requested_budget["total_expected"],
                "alternate_mode": alt_mode,
                "alternate_expected": alt_mode_budget["total_expected"],
                "savings_with_primary": round(alt_mode_budget["total_expected"] - requested_budget["total_expected"], 2),
            },
            "unit_inputs": {
                "avg_hotel_nightly_rate": avg_hotel,
                "hotel_tax_rate": tax_rate,
                "free_breakfast_included": free_bfast,
                "daily_dining_per_person": daily_dining,
                "attractions_per_person": attractions,
                "avg_fuel_price": avg_fuel_price,
                "one_way_miles": one_way_miles,
                "round_trip_flight_per_person": flight_pp,
            },
            "money_saving_tips": raw_data.get("money_saving_tips") or [],
        }


# ---------------------------------------------------------------------------
# 3-Wave Parallel Orchestrator
# ---------------------------------------------------------------------------

ALL_AGENTS: List[BaseTripAgent] = [
    RouteStopoverAgent(),
    WeatherRouteAgent(),
    FuelOptimizerAgent(),
    HotelScoutAgent(),
    RestaurantDiningAgent(),
    ReviewAggregatorAgent(),
    ItineraryDurationAgent(),
    CostEstimatorAgent(),
]


def get_agent_catalog() -> List[Dict[str, str]]:
    return [
        {
            "agent_id": a.agent_id,
            "display_name": a.display_name,
            "wave": a.wave,
            "role_summary": a.role_summary,
        }
        for a in ALL_AGENTS
    ]


class TripOrchestrator:
    """Runs all 8 specialist agents across 3 waves with parallel fan-out & SSE callbacks."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        force_demo: bool = False,
    ) -> None:
        self.runner = GeminiInteractionsRunner(api_key=api_key, model=model)
        self.force_demo = force_demo or (not self.runner.is_configured)

    def execute(
        self,
        trip_request: Dict[str, Any],
        emit: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
        t_start = time.time()
        req = {
            "mode": (trip_request.get("mode") or "road").strip().lower(),
            "origin": (trip_request.get("origin") or "Dallas, TX").strip(),
            "destination": (trip_request.get("destination") or "Santa Fe, NM").strip(),
            "start_date": (trip_request.get("start_date") or "2026-05-15").strip(),
            "days": max(2, int(trip_request.get("days") or 4)),
            "travelers": max(1, int(trip_request.get("travelers") or 2)),
            "rooms": max(1, int(trip_request.get("rooms") or 1)),
            "vehicle_name": (trip_request.get("vehicle_name") or "BMW X3").strip(),
            "mpg": max(8.0, float(trip_request.get("mpg") or 30.0)),
            "tank_gallons": max(8.0, float(trip_request.get("tank_gallons") or 17.2)),
            "min_octane": int(trip_request.get("min_octane") or 89),
            "max_spread": float(trip_request.get("max_spread") or 0.20),
            "cuisines": _clean_pref_list(trip_request.get("cuisines"), DEFAULT_CUISINES),
            "dietary_options": _clean_pref_list(trip_request.get("dietary_options"), DEFAULT_DIETARY_OPTIONS),
        }

        def _send(event_type: str, payload: Dict[str, Any]) -> None:
            if emit:
                emit(event_type, payload)

        demo_bundle = build_demo_bundle(req) if self.force_demo else None
        ctx: Dict[str, Any] = {}
        agent_meta: Dict[str, Dict[str, Any]] = {}

        def _run_one(agent: BaseTripAgent) -> AgentResult:
            _send("agent_start", {"agent_id": agent.agent_id, "display_name": agent.display_name, "wave": agent.wave})
            res = agent.run(req, ctx, self.runner, demo_bundle, force_demo=self.force_demo)
            _send(
                "agent_complete" if res.status == "completed" else "agent_error",
                {
                    "agent_id": res.agent_id,
                    "display_name": res.display_name,
                    "wave": res.wave,
                    "status": res.status,
                    "duration_ms": res.duration_ms,
                    "mode_used": res.mode_used,
                    "error": res.error,
                    "data": res.data,
                    "citations": res.citations,
                },
            )
            return res

        def _run_wave(wave_label: str, agents: List[BaseTripAgent]) -> None:
            _send("wave_start", {"wave": wave_label, "agents": [a.agent_id for a in agents]})
            if len(agents) == 1:
                res = _run_one(agents[0])
                ctx[res.agent_id] = res.data
                agent_meta[res.agent_id] = {
                    "display_name": res.display_name,
                    "wave": res.wave,
                    "status": res.status,
                    "duration_ms": res.duration_ms,
                    "mode_used": res.mode_used,
                    "citations": res.citations,
                    "error": res.error,
                }
            else:
                with concurrent.futures.ThreadPoolExecutor(max_workers=len(agents)) as pool:
                    futures = [pool.submit(_run_one, ag) for ag in agents]
                    for fut in concurrent.futures.as_completed(futures):
                        res = fut.result()
                        ctx[res.agent_id] = res.data
                        agent_meta[res.agent_id] = {
                            "display_name": res.display_name,
                            "wave": res.wave,
                            "status": res.status,
                            "duration_ms": res.duration_ms,
                            "mode_used": res.mode_used,
                            "citations": res.citations,
                            "error": res.error,
                        }

        # Execute the 3-Wave Pipeline
        _run_wave("Wave 1 — Route & Stopover Foundation", [RouteStopoverAgent()])
        _run_wave(
            "Wave 2 — Parallel Specialist Research (4 Agents)",
            [
                WeatherRouteAgent(),
                FuelOptimizerAgent(),
                HotelScoutAgent(),
                RestaurantDiningAgent(),
            ],
        )
        _run_wave("Wave 3A — Cross-Platform Recent Review Audit", [ReviewAggregatorAgent()])
        _run_wave(
            "Wave 3B — Itinerary, Optimal Length & Cost Estimation (2 Agents)",
            [ItineraryDurationAgent(), CostEstimatorAgent()],
        )

        final_plan = {
            "request": req,
            "runtime_mode": "interactive-demo" if self.force_demo else f"live-gemini ({self.runner.model})",
            "total_duration_ms": int((time.time() - t_start) * 1000),
            "agent_runs": agent_meta,
            "results": ctx,
        }
        # Attach initial customization state (default top hotel, primary route, default spots + distances)
        final_plan["customization"] = customize_trip_plan(final_plan)
        _send("plan_complete", final_plan)
        return final_plan
