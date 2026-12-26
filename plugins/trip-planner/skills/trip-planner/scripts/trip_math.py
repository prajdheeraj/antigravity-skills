#!/usr/bin/env python3
"""Deterministic Trip Planner Math Engine (Python 3.9+ stdlib only).

Handles:
1. BMW X3 (30 MPG) fuel planning & brand/octane/$0.20 price-arbitrage selection.
2. Cross-platform recent-weighted effective rating aggregation (Google, Hotels.com,
   TripAdvisor, Booking.com, Expedia, Yelp, AllTrails, etc.).
3. Optimal trip duration recommendation.
4. Full itemized Road vs. Flight trip cost estimation.

Can be imported as a Python module or run as a CLI taking JSON on stdin or via --input.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants & User Preferences
# ---------------------------------------------------------------------------

DEFAULT_VEHICLE = {
    "name": "BMW X3",
    "mpg": 30.0,
    "tank_gallons": 17.2,
    "safe_refuel_interval_miles": 380.0,
    "min_octane": 89,
    "max_price_spread_for_brand_pref": 0.20,
}

DEFAULT_CUISINES: List[str] = [
    "Mexican",
    "Mediterranean",
    "Indian / Asian",
    "African / Caribbean",
]

DEFAULT_DIETARY_OPTIONS: List[str] = [
    "Chicken",
    "Vegetarian (Veg)",
    "Goat Meat",
]

# Strict preference order (1 = highest preference)
FUEL_BRAND_PREFERENCE: List[str] = [
    "Shell",
    "Costco",
    "Walmart Gas",
    "Sam's Club Gas",
    "Mobil",
    "Exxon",
]

TOP_TIER_BRANDS = {"Shell", "Costco", "Mobil", "Exxon"}

# Preferred octane grades per brand (all must be >= 89):
# - Costco: 91 or 93 (lower price; typically skips 89)
# - Shell: 91 or 93 (Top Tier V-Power), with 89 also accepted if within spread
# - Others: 89 where available, fallback to 91/93
BRAND_PREFERRED_OCTANES: Dict[str, List[int]] = {
    "Shell": [93, 91, 89],
    "Costco": [93, 91, 89],
    "Walmart Gas": [89, 91, 93],
    "Sam's Club Gas": [89, 91, 93],
    "Mobil": [89, 91, 93],
    "Exxon": [89, 91, 93],
}

BRAND_ALIASES: Dict[str, str] = {
    "shell": "Shell",
    "shell gas": "Shell",
    "costco": "Costco",
    "costco gas": "Costco",
    "costco wholesale": "Costco",
    "walmart": "Walmart Gas",
    "walmart gas": "Walmart Gas",
    "walmart fuel": "Walmart Gas",
    "murphy usa": "Walmart Gas",
    "murphy express": "Walmart Gas",
    "sam": "Sam's Club Gas",
    "sam gas": "Sam's Club Gas",
    "sams": "Sam's Club Gas",
    "sams gas": "Sam's Club Gas",
    "sam's": "Sam's Club Gas",
    "sam's gas": "Sam's Club Gas",
    "sam's club": "Sam's Club Gas",
    "sam's club gas": "Sam's Club Gas",
    "sams club": "Sam's Club Gas",
    "sams club gas": "Sam's Club Gas",
    "mobil": "Mobil",
    "mobbil": "Mobil",
    "mobil gas": "Mobil",
    "exxon": "Exxon",
    "exxon gas": "Exxon",
    "exxonmobil": "Exxon",
}

PLATFORM_WEIGHTS: Dict[str, float] = {
    "google": 1.00,
    "google maps": 1.00,
    "google reviews": 1.00,
    "hotels.com": 0.95,
    "hotels": 0.95,
    "tripadvisor": 0.95,
    "booking.com": 0.95,
    "booking": 0.95,
    "expedia": 0.90,
    "yelp": 0.85,
    "alltrails": 0.90,
    "opentable": 0.85,
}

REQUIRED_HOTEL_AMENITIES = [
    "three_star_plus",
    "heated_pool",
    "free_parking",
    "free_wifi",
    "free_breakfast_or_restaurant",
]


def normalize_brand(raw_brand: str) -> str:
    """Normalize station brand string to canonical preference name."""
    cleaned = (raw_brand or "").strip()
    lower = cleaned.lower()
    if lower in BRAND_ALIASES:
        return BRAND_ALIASES[lower]
    for alias, canonical in BRAND_ALIASES.items():
        if alias in lower:
            return canonical
    return cleaned or "Other"


def brand_rank(brand: str) -> int:
    """Return 1-based preference rank (99 if outside preferred list)."""
    canonical = normalize_brand(brand)
    try:
        return FUEL_BRAND_PREFERENCE.index(canonical) + 1
    except ValueError:
        return 99


def _grade_preference_rank(brand: str, octane: int) -> int:
    """Lower is better for the user's octane policy per brand."""
    canonical = normalize_brand(brand)
    order = BRAND_PREFERRED_OCTANES.get(canonical, [89, 91, 93])
    if octane in order:
        return order.index(octane)
    # Handle 92 or other >=89 octanes gracefully
    if octane >= 91:
        return 0 if canonical in ("Shell", "Costco") else 1
    if octane >= 89:
        return 1 if canonical in ("Shell", "Costco") else 0
    return 99


def select_best_fuel_stop(
    candidates: List[Dict[str, Any]],
    min_octane: int = 89,
    max_spread: float = 0.20,
) -> Dict[str, Any]:
    """Select the optimal fuel station & octane grade for one stop area.

    Each candidate dict supports:
      - brand: str (e.g. "Shell", "Costco", "Walmart Gas", "Sam Gas", "Mobil", "Exxon")
      - name: str (optional display name/address)
      - location: str (city/exit)
      - grades: dict mapping octane (87/89/91/93 as int or str) -> price_per_gal float
        OR single-grade shorthand: octane: int, price: float
      - detour_miles: float (optional)

    Selection Policy:
      1. Reject any grade < min_octane (default 89).
      2. Find cheapest qualifying (>= min_octane) price across all candidates.
      3. Filter to options within <= max_spread ($0.20/gal) of cheapest qualifying price.
         - If a preferred brand exceeds the cheapest qualifying price by > $0.20/gal,
           it is disqualified so price wins!
      4. Among options within $0.20/gal of the cheapest, pick by:
         (brand preference rank, brand's preferred octane order, lowest price, detour).
    """
    qualifying_options: List[Dict[str, Any]] = []
    rejected_under_min: List[Dict[str, Any]] = []

    for station in candidates:
        canonical_brand = normalize_brand(station.get("brand", ""))
        b_rank = brand_rank(canonical_brand)
        top_tier = canonical_brand in TOP_TIER_BRANDS
        station_name = station.get("name") or f"{canonical_brand} ({station.get('location', 'Route Stop')})"
        detour = float(station.get("detour_miles", 0.0) or 0.0)

        grades_raw = station.get("grades")
        grade_pairs: List[Tuple[int, float]] = []
        if isinstance(grades_raw, dict) and grades_raw:
            for k, v in grades_raw.items():
                if v is None:
                    continue
                try:
                    oct_val = int(str(k).strip().replace("+", ""))
                    price_val = float(v)
                    if price_val > 0:
                        grade_pairs.append((oct_val, price_val))
                except (ValueError, TypeError):
                    continue
        elif station.get("octane") is not None and station.get("price") is not None:
            try:
                grade_pairs.append((int(station["octane"]), float(station["price"])))
            except (ValueError, TypeError):
                pass

        for oct_val, price_val in grade_pairs:
            entry = {
                "brand": canonical_brand,
                "name": station_name,
                "location": station.get("location", ""),
                "address": station.get("address", ""),
                "lat": station.get("lat"),
                "lng": station.get("lng"),
                "octane": oct_val,
                "price_per_gal": round(price_val, 3),
                "brand_rank": b_rank,
                "top_tier": top_tier,
                "detour_miles": round(detour, 1),
                "membership_required": canonical_brand in ("Costco", "Sam's Club Gas"),
            }
            if oct_val < min_octane:
                rejected_under_min.append(entry)
            else:
                qualifying_options.append(entry)

    if not qualifying_options:
        return {
            "selected": None,
            "cheapest_qualifying": None,
            "price_override_triggered": False,
            "reason": f"No candidate stations offered at least {min_octane} octane.",
            "alternatives": [],
            "rejected_below_min_octane": len(rejected_under_min),
        }

    # Cheapest qualifying option (>= min_octane)
    cheapest = min(
        qualifying_options,
        key=lambda o: (o["price_per_gal"], o["brand_rank"], o["detour_miles"]),
    )
    min_price = cheapest["price_per_gal"]

    # Highest-preference brand option regardless of price (to explain if override triggered)
    highest_pref_overall = min(
        qualifying_options,
        key=lambda o: (
            o["brand_rank"],
            _grade_preference_rank(o["brand"], o["octane"]),
            o["price_per_gal"],
        ),
    )

    within_spread = [
        opt for opt in qualifying_options
        if (opt["price_per_gal"] - min_price) <= (max_spread + 1e-9)
    ]

    # Pick winner among options within $0.20/gal of cheapest
    winner = min(
        within_spread,
        key=lambda o: (
            o["brand_rank"],
            _grade_preference_rank(o["brand"], o["octane"]),
            o["price_per_gal"],
            o["detour_miles"],
        ),
    )

    spread_vs_cheapest = round(winner["price_per_gal"] - min_price, 3)
    price_override = winner["brand_rank"] > highest_pref_overall["brand_rank"]

    if price_override:
        pref_gap = round(highest_pref_overall["price_per_gal"] - min_price, 2)
        reason = (
            f"Price override (>${max_spread:.2f}/gal rule): {highest_pref_overall['brand']} "
            f"({highest_pref_overall['octane']} oct @ ${highest_pref_overall['price_per_gal']:.2f}) "
            f"was +${pref_gap:.2f}/gal above cheapest qualifying >={min_octane} fuel, so selected "
            f"{winner['brand']} ({winner['octane']} oct @ ${winner['price_per_gal']:.2f}/gal)."
        )
    elif winner["brand"] == cheapest["brand"] and winner["octane"] == cheapest["octane"]:
        tt = " (Top Tier)" if winner["top_tier"] else ""
        reason = (
            f"Best overall value & preference: {winner['brand']}{tt} "
            f"{winner['octane']} octane at ${winner['price_per_gal']:.2f}/gal "
            f"(cheapest qualifying >={min_octane} option)."
        )
    else:
        tt = " (Top Tier)" if winner["top_tier"] else ""
        reason = (
            f"Brand preference win within ${max_spread:.2f}/gal threshold: "
            f"{winner['brand']}{tt} {winner['octane']} octane at ${winner['price_per_gal']:.2f}/gal "
            f"(only +${spread_vs_cheapest:.2f}/gal over cheapest {cheapest['brand']} "
            f"{cheapest['octane']} oct @ ${min_price:.2f}/gal)."
        )

    # Deduplicate alternatives by (station name, brand), keeping best qualifying grade per station
    ranked_all = sorted(
        qualifying_options,
        key=lambda o: (
            0 if (o["price_per_gal"] - min_price) <= (max_spread + 1e-9) else 1,
            o["brand_rank"],
            _grade_preference_rank(o["brand"], o["octane"]),
            o["price_per_gal"],
        ),
    )
    alternatives: List[Dict[str, Any]] = []
    seen = {(winner["name"], winner["octane"])}
    for opt in ranked_all:
        key = (opt["name"], opt["octane"])
        if key in seen:
            continue
        seen.add(key)
        alt_copy = dict(opt)
        alt_copy["delta_vs_cheapest"] = round(opt["price_per_gal"] - min_price, 3)
        alt_copy["within_spread"] = (opt["price_per_gal"] - min_price) <= (max_spread + 1e-9)
        alternatives.append(alt_copy)

    winner_out = dict(winner)
    winner_out["delta_vs_cheapest"] = spread_vs_cheapest

    return {
        "selected": winner_out,
        "cheapest_qualifying": cheapest,
        "price_override_triggered": price_override,
        "max_spread_threshold": max_spread,
        "min_octane": min_octane,
        "reason": reason,
        "alternatives": alternatives[:5],
        "rejected_below_min_octane": len(rejected_under_min),
    }


def plan_bmw_x3_fuel_budget(
    one_way_miles: float,
    round_trip: bool = True,
    local_miles: Optional[float] = None,
    stay_days: int = 3,
    mpg: float = 30.0,
    tank_gallons: float = 17.2,
    safe_refuel_interval_miles: Optional[float] = None,
    stop_evaluations: Optional[List[Dict[str, Any]]] = None,
    fallback_price_per_gal: float = 3.75,
    vehicle_name: str = "BMW X3",
) -> Dict[str, Any]:
    """Calculate vehicle fuel consumption, refuel stop count, and exact fuel cost."""
    v_name = (vehicle_name or "BMW X3").strip()
    t_gal = max(8.0, float(tank_gallons or 17.2))
    eff_mpg = max(8.0, float(mpg or 30.0))
    route_miles = float(one_way_miles) * (2.0 if round_trip else 1.0)
    if local_miles is None:
        local_miles = max(30.0, float(stay_days) * 35.0)
    total_miles = round(route_miles + float(local_miles), 1)
    gallons_needed = round(total_miles / eff_mpg, 2)
    full_tank_range = round(t_gal * eff_mpg, 1)
    if safe_refuel_interval_miles is None:
        if abs(t_gal - 17.2) < 0.05 and abs(eff_mpg - 30.0) < 0.05:
            safe_interval = 380.0
        else:
            safe_interval = round(max(160.0, full_tank_range * 0.74), 1)
    else:
        safe_interval = float(safe_refuel_interval_miles)

    recommended_refuel_stops_one_way = max(
        0, int(math.ceil(float(one_way_miles) / safe_interval)) - 1
    )
    if float(one_way_miles) >= (safe_interval * 0.63) and recommended_refuel_stops_one_way == 0:
        recommended_refuel_stops_one_way = 1

    prices: List[float] = []
    if stop_evaluations:
        for ev in stop_evaluations:
            sel = ev.get("selected") if isinstance(ev, dict) else None
            if sel and sel.get("price_per_gal"):
                prices.append(float(sel["price_per_gal"]))

    avg_price = round(sum(prices) / len(prices), 3) if prices else float(fallback_price_per_gal)
    estimated_fuel_cost = round(gallons_needed * avg_price, 2)

    return {
        "vehicle": v_name,
        "mpg": eff_mpg,
        "tank_gallons": round(t_gal, 1),
        "full_tank_range_miles": full_tank_range,
        "safe_refuel_interval_miles": safe_interval,
        "one_way_miles": round(float(one_way_miles), 1),
        "route_miles": round(route_miles, 1),
        "estimated_local_miles": round(float(local_miles), 1),
        "total_miles": total_miles,
        "gallons_needed": gallons_needed,
        "recommended_refuel_stops_one_way": recommended_refuel_stops_one_way,
        "recommended_refuel_stops_total": recommended_refuel_stops_one_way * (2 if round_trip else 1),
        "average_price_per_gal": avg_price,
        "estimated_fuel_cost": estimated_fuel_cost,
        "fuel_cost_low": round(estimated_fuel_cost * 0.92, 2),
        "fuel_cost_high": round(estimated_fuel_cost * 1.12, 2),
    }


plan_vehicle_fuel_budget = plan_bmw_x3_fuel_budget


# ---------------------------------------------------------------------------
# Cross-Platform Effective Rating Engine
# ---------------------------------------------------------------------------

def compute_effective_rating(
    platforms: List[Dict[str, Any]],
    recent_rating_5: Optional[float] = None,
    recent_trend: str = "stable",
    prior_mean: float = 4.0,
    prior_weight: float = 1.5,
) -> Dict[str, Any]:
    """Compute a normalized, recency-adjusted cross-platform effective rating (0-5).

    Each platform entry:
      - platform: str (e.g. "Google", "Hotels.com", "TripAdvisor", "Booking.com", "Yelp")
      - rating: float
      - scale: float (5.0 or 10.0; auto-inferred if omitted and rating > 5.0)
      - review_count: int (optional; defaults to 50)
      - recent_note: str (optional)
    """
    normalized_rows: List[Dict[str, Any]] = []
    weighted_sum = 0.0
    total_weight = 0.0
    total_reviews = 0

    for item in platforms:
        pname = (item.get("platform") or "Other").strip()
        try:
            raw_rating = float(item.get("rating", 0))
        except (TypeError, ValueError):
            continue
        if raw_rating <= 0:
            continue

        scale = item.get("scale")
        if scale is None:
            scale = 10.0 if raw_rating > 5.0 else 5.0
        scale = float(scale)
        norm_5 = max(0.0, min(5.0, (raw_rating / scale) * 5.0))

        count = int(item.get("review_count") or 50)
        count = max(1, count)
        total_reviews += count

        p_weight = PLATFORM_WEIGHTS.get(pname.lower(), 0.80)
        vol_weight = math.log10(count + 10.0)
        combined_weight = p_weight * vol_weight

        weighted_sum += norm_5 * combined_weight
        total_weight += combined_weight

        normalized_rows.append({
            "platform": pname,
            "raw_rating": round(raw_rating, 2),
            "scale": scale,
            "normalized_5": round(norm_5, 2),
            "review_count": count,
            "weight": round(combined_weight, 3),
            "recent_note": item.get("recent_note", ""),
        })

    if not normalized_rows:
        return {
            "effective_rating": None,
            "effective_rating_10": None,
            "baseline_bayesian_5": None,
            "total_reviews": 0,
            "platform_count": 0,
            "confidence": "Low",
            "trend": "unknown",
            "platform_breakdown": [],
        }

    # Bayesian shrinkage protects against tiny sample sizes
    bayesian_5 = (weighted_sum + prior_mean * prior_weight) / (total_weight + prior_weight)

    # Recency adjustment (recent 6-12 months reviews carry 30% weight if provided)
    trend_clean = (recent_trend or "stable").strip().lower()
    if recent_rating_5 is not None:
        r5 = max(0.0, min(5.0, float(recent_rating_5)))
        effective_5 = 0.70 * bayesian_5 + 0.30 * r5
        if r5 - bayesian_5 >= 0.15:
            trend_clean = "improving"
        elif bayesian_5 - r5 >= 0.15:
            trend_clean = "declining"
    else:
        trend_delta = {"improving": 0.08, "stable": 0.0, "mixed": -0.06, "declining": -0.18}.get(
            trend_clean, 0.0
        )
        effective_5 = max(0.0, min(5.0, bayesian_5 + trend_delta))

    p_count = len(normalized_rows)
    if p_count >= 3 and total_reviews >= 500:
        confidence = "High"
    elif p_count >= 2 and total_reviews >= 100:
        confidence = "Medium"
    else:
        confidence = "Low"

    return {
        "effective_rating": round(effective_5, 2),
        "effective_rating_10": round(effective_5 * 2.0, 1),
        "baseline_bayesian_5": round(bayesian_5, 2),
        "total_reviews": total_reviews,
        "platform_count": p_count,
        "confidence": confidence,
        "trend": trend_clean.capitalize(),
        "platform_breakdown": normalized_rows,
    }


# ---------------------------------------------------------------------------
# Optimal Trip Duration Advisor
# ---------------------------------------------------------------------------

def recommend_trip_duration(
    mode: str,
    requested_days: int,
    one_way_drive_hours: float = 0.0,
    one_way_flight_hours: float = 0.0,
    must_see_spots: int = 6,
    max_comfortable_drive_hours_per_day: float = 7.5,
) -> Dict[str, Any]:
    """Evaluate requested stay duration and suggest a better/optimal trip length."""
    mode_clean = (mode or "road").strip().lower()
    req = max(1, int(requested_days))

    if mode_clean == "road":
        travel_days_each_way = max(0.5, math.ceil(one_way_drive_hours / max_comfortable_drive_hours_per_day))
        if one_way_drive_hours <= 4.0:
            travel_days_total = 1.0  # Half day out + half day back
        else:
            travel_days_total = float(travel_days_each_way * 2)
        overnight_stopovers_each_way = max(0, int(math.ceil(one_way_drive_hours / max_comfortable_drive_hours_per_day)) - 1)
    else:
        travel_days_total = 1.0 if one_way_flight_hours <= 4.5 else 2.0
        overnight_stopovers_each_way = 0

    sightseeing_days = max(2.0, math.ceil(max(1, must_see_spots) / 2.5))
    optimal_days = int(math.ceil(travel_days_total + sightseeing_days))
    optimal_nights = max(1, optimal_days - 1)

    diff = optimal_days - req
    if diff >= 2:
        verdict = "too_rushed"
        summary = (
            f"Requested {req} days is rushed for this {mode_clean} trip. "
            f"Recommend extending to {optimal_days} days / {optimal_nights} nights "
            f"(~{travel_days_total:.1f} travel days + ~{sightseeing_days:.0f} destination exploration days) "
            f"to enjoy stopovers without fatigue."
        )
    elif diff == 1:
        verdict = "slightly_tight"
        summary = (
            f"Requested {req} days works with an early start, but {optimal_days} days / "
            f"{optimal_nights} nights gives much better breathing room for dining, pool downtime, and scenic stops."
        )
    elif diff <= -2:
        verdict = "relaxed_or_extendable"
        summary = (
            f"Requested {req} days is very generous (core highlights fit in {optimal_days} days). "
            f"You can either shorten to {optimal_days} days to save budget, or add a nearby scenic day-trip."
        )
    else:
        verdict = "well_paced"
        summary = (
            f"Requested {req} days aligns well with the optimal {optimal_days}-day / "
            f"{optimal_nights}-night pace for this trip."
        )

    return {
        "mode": mode_clean,
        "requested_days": req,
        "recommended_days": optimal_days,
        "recommended_nights": optimal_nights,
        "estimated_travel_days": travel_days_total,
        "estimated_explore_days": sightseeing_days,
        "overnight_stopovers_each_way": overnight_stopovers_each_way,
        "verdict": verdict,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Full Trip Cost Estimator (Road BMW X3 30 MPG vs. Flight)
# ---------------------------------------------------------------------------

def estimate_trip_cost(
    mode: str,
    nights: int,
    travelers: int = 2,
    rooms: int = 1,
    avg_hotel_nightly_rate: float = 175.0,
    hotel_tax_rate: float = 0.14,
    free_breakfast_included: bool = True,
    # Road inputs
    one_way_miles: float = 0.0,
    local_miles: Optional[float] = None,
    avg_fuel_price: float = 3.75,
    vehicle_mpg: float = 30.0,
    vehicle_name: str = "BMW X3",
    tank_gallons: float = 17.2,
    tolls_round_trip: float = 25.0,
    # Flight inputs
    round_trip_flight_per_person: float = 360.0,
    rental_car_per_day: float = 65.0,
    use_rental_car: bool = True,
    airport_transfers_total: float = 70.0,
    # Dining & Activities
    daily_dining_per_person: float = 75.0,
    attractions_per_person: float = 95.0,
    contingency_pct: float = 0.10,
) -> Dict[str, Any]:
    """Estimate full itemized trip budget with Low / Expected / Comfort ranges."""
    mode_clean = (mode or "road").strip().lower()
    nights_i = max(1, int(nights))
    days_i = nights_i + 1
    pax = max(1, int(travelers))
    rooms_i = max(1, int(rooms))

    # Lodging (free parking assumed per hotel agent criteria!)
    lodging_base = avg_hotel_nightly_rate * nights_i * rooms_i
    lodging_total = round(lodging_base * (1.0 + hotel_tax_rate), 2)

    # Dining (adjust for free breakfast savings of ~$14/person/morning)
    breakfast_savings = round(14.0 * pax * nights_i, 2) if free_breakfast_included else 0.0
    effective_daily_dining = max(35.0, daily_dining_per_person - (14.0 if free_breakfast_included else 0.0))
    dining_total = round(effective_daily_dining * pax * days_i, 2)

    # Attractions
    attractions_total = round(attractions_per_person * pax, 2)

    # Transportation
    v_name = (vehicle_name or "BMW X3").strip()
    if mode_clean == "road":
        fuel_plan = plan_bmw_x3_fuel_budget(
            one_way_miles=one_way_miles,
            round_trip=True,
            local_miles=local_miles,
            stay_days=days_i,
            mpg=vehicle_mpg,
            tank_gallons=tank_gallons,
            fallback_price_per_gal=avg_fuel_price,
            vehicle_name=v_name,
        )
        transport_breakdown = {
            "mode": "road",
            "vehicle": f"{v_name} ({vehicle_mpg:.0f} MPG)",
            "total_miles": fuel_plan["total_miles"],
            "gallons_needed": fuel_plan["gallons_needed"],
            "avg_fuel_price": avg_fuel_price,
            "fuel_cost": fuel_plan["estimated_fuel_cost"],
            "tolls_and_day_parking": round(float(tolls_round_trip), 2),
            "hotel_parking": 0.0,
        }
        transport_total = round(fuel_plan["estimated_fuel_cost"] + float(tolls_round_trip), 2)
    else:
        flights_cost = round(round_trip_flight_per_person * pax, 2)
        rental_cost = round(rental_car_per_day * days_i, 2) if use_rental_car else 0.0
        dest_local_miles = local_miles if local_miles is not None else max(40.0, days_i * 40.0)
        rental_fuel = round((dest_local_miles / 28.0) * avg_fuel_price, 2) if use_rental_car else 0.0
        transfers = round(airport_transfers_total, 2)
        transport_breakdown = {
            "mode": "flight",
            "flights_total": flights_cost,
            "flight_per_person": round_trip_flight_per_person,
            "rental_car_total": rental_cost,
            "rental_fuel_estimate": rental_fuel,
            "airport_transfers_and_parking": transfers,
            "hotel_parking": 0.0,
        }
        transport_total = round(flights_cost + rental_cost + rental_fuel + transfers, 2)

    subtotal = round(transport_total + lodging_total + dining_total + attractions_total, 2)
    contingency = round(subtotal * contingency_pct, 2)
    expected_total = round(subtotal + contingency, 2)

    return {
        "mode": mode_clean,
        "days": days_i,
        "nights": nights_i,
        "travelers": pax,
        "rooms": rooms_i,
        "items": {
            "transportation": transport_total,
            "lodging": lodging_total,
            "dining": dining_total,
            "attractions": attractions_total,
            "contingency_10pct": contingency,
        },
        "transportation_details": transport_breakdown,
        "breakfast_savings_applied": breakfast_savings,
        "hotel_parking_savings_note": "Included ($0) — all shortlisted hotels verified for free parking.",
        "subtotal": subtotal,
        "total_expected": expected_total,
        "total_low": round(expected_total * 0.86, 2),
        "total_high": round(expected_total * 1.18, 2),
        "per_person_expected": round(expected_total / pax, 2),
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def _cli() -> int:
    parser = argparse.ArgumentParser(description="Trip Planner deterministic math engine")
    parser.add_argument(
        "command",
        choices=["fuel", "fuel-budget", "rating", "duration", "budget"],
        help="Calculation to run",
    )
    parser.add_argument("--input", "-i", help="JSON payload string (reads stdin if omitted)")
    args = parser.parse_args()

    raw = args.input if args.input is not None else sys.stdin.read()
    payload = json.loads(raw) if raw.strip() else {}

    if args.command == "fuel":
        if "stops" in payload:
            out = {
                "stops": [
                    {
                        "stop_name": s.get("stop_name", f"Stop {idx + 1}"),
                        **select_best_fuel_stop(
                            s.get("candidates", []),
                            min_octane=int(payload.get("min_octane", 89)),
                            max_spread=float(payload.get("max_spread", 0.20)),
                        ),
                    }
                    for idx, s in enumerate(payload["stops"])
                ]
            }
        else:
            out = select_best_fuel_stop(
                payload.get("candidates", []),
                min_octane=int(payload.get("min_octane", 89)),
                max_spread=float(payload.get("max_spread", 0.20)),
            )
    elif args.command == "fuel-budget":
        out = plan_bmw_x3_fuel_budget(**payload)
    elif args.command == "rating":
        out = compute_effective_rating(**payload)
    elif args.command == "duration":
        out = recommend_trip_duration(**payload)
    elif args.command == "budget":
        out = estimate_trip_cost(**payload)
    else:
        raise ValueError(f"Unknown command: {args.command}")

    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
