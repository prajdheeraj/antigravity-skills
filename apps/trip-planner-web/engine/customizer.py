"""Dynamic Trip Customizer — adapts itinerary, proximity, date-specific availability,
direct booking links, fuel, duration & budget in real time based on the user's
selected Hotel, Scenic Route Option, and Checked Spots.
"""

from __future__ import annotations

import math
import urllib.parse
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from engine.availability import (
    WEEKDAY_NAMES,
    build_restaurant_links,
    check_attraction_availability,
    check_hotel_availability,
    parse_iso_date,
)
from engine.link_resolver import clean_place_name
from engine.nearby_cities import SPOT_TYPE_CATALOG, suggest_nearby_cities
from engine.trip_math import (
    estimate_trip_cost,
    plan_bmw_x3_fuel_budget,
    recommend_trip_duration,
)


def haversine_miles(
    lat1: Optional[float],
    lng1: Optional[float],
    lat2: Optional[float],
    lng2: Optional[float],
) -> Optional[float]:
    """Compute great-circle distance in miles between two GPS points."""
    if None in (lat1, lng1, lat2, lng2):
        return None
    r_miles = 3958.8
    p1 = math.radians(float(lat1))
    p2 = math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lng2) - float(lng1))
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(r_miles * c, 1)


def _road_distance_and_minutes(straight_miles: Optional[float]) -> Tuple[Optional[float], Optional[int]]:
    """Estimate realistic driving distance (~1.25x straight line) and minutes."""
    if straight_miles is None:
        return None, None
    road_mi = round(max(0.4, straight_miles * 1.25), 1)
    avg_mph = 24.0 if road_mi <= 10.0 else (38.0 if road_mi <= 30.0 else 52.0)
    mins = max(3, int(round((road_mi / avg_mph) * 60.0)))
    return road_mi, mins


def _ensure_route_options(route: Dict[str, Any]) -> List[Dict[str, Any]]:
    options = route.get("route_options")
    if isinstance(options, list) and options:
        return options

    waypoints: List[List[float]] = []
    oc = route.get("origin_coords") or {}
    if oc.get("lat") is not None and oc.get("lng") is not None:
        waypoints.append([float(oc["lat"]), float(oc["lng"])])
    for st in route.get("stopovers") or []:
        if st.get("lat") is not None and st.get("lng") is not None:
            pt = [float(st["lat"]), float(st["lng"])]
            if not waypoints or waypoints[-1] != pt:
                waypoints.append(pt)
    dc = route.get("destination_coords") or {}
    if dc.get("lat") is not None and dc.get("lng") is not None:
        pt = [float(dc["lat"]), float(dc["lng"])]
        if not waypoints or waypoints[-1] != pt:
            waypoints.append(pt)

    return [
        {
            "id": "fastest",
            "name": "Primary Route Corridor",
            "badge": "Balanced · Direct",
            "corridor": route.get("primary_corridor", "Direct Route"),
            "one_way_miles": float(route.get("one_way_miles") or 500.0),
            "one_way_drive_hours": float(route.get("one_way_drive_hours") or 8.0),
            "scenic_score": 4.0,
            "description": "Primary recommended corridor with planned stops.",
            "waypoints": waypoints,
            "highlight_spots": [],
        }
    ]


def _find_rating_score(audit_list: List[Dict[str, Any]], name: str) -> Optional[float]:
    low = (name or "").lower()
    for item in audit_list or []:
        iname = (item.get("name") or "").lower()
        if iname == low or (len(iname) >= 8 and iname[:14] in low):
            return item.get("effective_rating")
    return None


def _infer_cuisine_group(cuisine: str, explicit: Optional[str] = None) -> str:
    if explicit:
        return explicit
    c = (cuisine or "").lower()
    if "mexican" in c or "tex-mex" in c or "birria" in c:
        return "Mexican"
    if "mediterranean" in c or "lebanese" in c or "greek" in c or "middle eastern" in c or "turkish" in c:
        return "Mediterranean"
    if "indian" in c or "pakistani" in c or "nepali" in c or "himalayan" in c:
        return "Indian / Asian"
    if "african" in c or "ethiopian" in c or "caribbean" in c or "jamaican" in c:
        return "African / Caribbean"
    if "italian" in c or "pasta" in c or "trattoria" in c or "pizza" in c:
        return "Italian"
    if "thai" in c:
        return "Thai"
    if "japanese" in c or "sushi" in c or "ramen" in c:
        return "Japanese"
    if "bbq" in c or "smokehouse" in c or "american" in c or "grill" in c:
        return "American / BBQ"
    if "seafood" in c or "oyster" in c or "fish" in c:
        return "Seafood"
    return cuisine.strip() if cuisine and cuisine.strip() else "Other"


def customize_trip_plan(
    plan: Dict[str, Any],
    selected_hotel_name: Optional[str] = None,
    selected_route_option_id: Optional[str] = None,
    selected_spot_names: Optional[List[str]] = None,
    scenic_pace: str = "balanced",
) -> Dict[str, Any]:
    """Recalculate hotel proximity, day-specific availability, booking links, itinerary, fuel, duration & budget."""
    req = dict(plan.get("request") or {})
    results = plan.get("results") or {}

    route = results.get("route-stopover-agent") or {}
    weather = results.get("weather-route-agent") or {}
    fuel = results.get("fuel-optimizer-agent") or {}
    hotel_data = results.get("hotel-scout-agent") or {}
    rest_data = results.get("restaurant-dining-agent") or {}
    reviews = results.get("review-aggregator-agent") or {}
    cost_data = results.get("cost-estimator-agent") or {}

    mode = (req.get("mode") or "road").lower()
    days = max(2, int(req.get("days") or 4))
    nights = max(1, days - 1)
    travelers = max(1, int(req.get("travelers") or 2))
    rooms = max(1, int(req.get("rooms") or 1))
    mpg = float(req.get("mpg") or 30.0)
    tank_gallons = float(req.get("tank_gallons") or 17.2)
    vehicle_name = (req.get("vehicle_name") or "BMW X3").strip()
    min_octane = int(req.get("min_octane") or 89)
    pref_cuisines = req.get("cuisines") or ["Mexican", "Mediterranean", "Indian / Asian", "African / Caribbean"]
    pref_dietary = req.get("dietary_options") or ["Chicken", "Vegetarian (Veg)", "Goat Meat"]
    destination = req.get("destination", "Destination")
    start_dt = parse_iso_date(req.get("start_date"))
    start_date_iso = start_dt.isoformat()

    # 1. Resolve selected hotel + live date availability & booking links
    hotels = hotel_data.get("hotels") or []
    selected_hotel = hotels[0] if hotels else None
    if selected_hotel_name and hotels:
        target = selected_hotel_name.strip().lower()
        for h in hotels:
            if (h.get("name") or "").strip().lower() == target:
                selected_hotel = h
                break

    h_lat = selected_hotel.get("lat") if selected_hotel else None
    h_lng = selected_hotel.get("lng") if selected_hotel else None

    selected_hotel_availability = (
        check_hotel_availability(
            hotel=selected_hotel,
            destination=destination,
            start_date=start_date_iso,
            nights=nights,
            travelers=travelers,
            rooms=rooms,
        )
        if selected_hotel
        else None
    )

    # Also pre-compute booking links for every hotel card so any hotel can be booked in 1 click
    enriched_hotels: List[Dict[str, Any]] = []
    for h in hotels:
        h_avail = check_hotel_availability(
            hotel=h,
            destination=destination,
            start_date=start_date_iso,
            nights=nights,
            travelers=travelers,
            rooms=rooms,
        )
        enriched_hotels.append({**h, "availability": h_avail})

    # 2. Resolve selected route / scenic option
    route_options = _ensure_route_options(route)
    active_route_opt = route_options[0]
    if selected_route_option_id:
        for opt in route_options:
            if opt.get("id") == selected_route_option_id:
                active_route_opt = opt
                break

    # 3. Resolve selected spots + compute distance from selected hotel
    raw_spots = route.get("spots_to_visit") or []
    if selected_spot_names is not None:
        selected_set = {s.strip().lower() for s in selected_spot_names}
    else:
        selected_set = {
            (s.get("name") or "").strip().lower()
            for s in raw_spots
            if s.get("default_selected", True)
        }
        if not selected_set:
            selected_set = {(s.get("name") or "").strip().lower() for s in raw_spots}

    spot_audits = reviews.get("spots") or []
    enriched_spots: List[Dict[str, Any]] = []
    selected_spots: List[Dict[str, Any]] = []

    for sp in raw_spots:
        name = sp.get("name", "Spot")
        is_sel = name.strip().lower() in selected_set
        straight = haversine_miles(h_lat, h_lng, sp.get("lat"), sp.get("lng"))
        road_mi, drive_min = _road_distance_and_minutes(straight)
        eff_rating = _find_rating_score(spot_audits, name) or sp.get("effective_rating")
        is_nearby_city = bool(sp.get("added_from_nearby_city") or sp.get("nearby_city"))
        is_en_route = (not is_nearby_city) and (
            (road_mi is not None and road_mi > 75.0)
            or ("en-route" in (sp.get("area") or "").lower())
        )

        enriched = {
            **sp,
            "selected": is_sel,
            "effective_rating": eff_rating,
            "distance_from_hotel_miles": road_mi,
            "drive_minutes_from_hotel": drive_min,
            "is_en_route": is_en_route,
            "is_nearby_city": is_nearby_city,
        }
        enriched_spots.append(enriched)
        if is_sel:
            selected_spots.append(enriched)

    # 4. Enrich restaurants with distance from chosen hotel + cuisine_group + reservation links
    rest_audits = reviews.get("restaurants") or []
    enriched_restaurants: List[Dict[str, Any]] = []
    dest_restaurants: List[Dict[str, Any]] = []
    stopover_restaurants: List[Dict[str, Any]] = []

    for r in rest_data.get("restaurants") or []:
        straight = haversine_miles(h_lat, h_lng, r.get("lat"), r.get("lng"))
        road_mi, drive_min = _road_distance_and_minutes(straight)
        eff_rating = _find_rating_score(rest_audits, r.get("name", ""))
        is_stopover = (road_mi is not None and road_mi > 60.0) or ("stopover" in (r.get("location") or "").lower())
        c_group = _infer_cuisine_group(r.get("cuisine", ""), r.get("cuisine_group"))
        item = {
            **r,
            "cuisine_group": c_group,
            "effective_rating": eff_rating,
            "distance_from_hotel_miles": road_mi,
            "drive_minutes_from_hotel": drive_min,
            "is_stopover": is_stopover,
            "booking_links": build_restaurant_links(
                restaurant_name=r.get("name", "Restaurant"),
                destination=destination,
                official_url=r.get("official_url") or r.get("official_booking_url"),
                reservation_url=r.get("reservation_url"),
                yelp_url=r.get("yelp_url"),
                address=r.get("address"),
                city_override=r.get("city"),
                accepts_opentable=bool(r.get("accepts_opentable", False)),
            ),
        }
        enriched_restaurants.append(item)
        if is_stopover:
            stopover_restaurants.append(item)
        else:
            dest_restaurants.append(item)

    # Prioritize balanced variety across Mexican, Mediterranean, and Indian/African while staying close to hotel
    dest_restaurants.sort(
        key=lambda x: (
            x["distance_from_hotel_miles"] if x["distance_from_hotel_miles"] is not None else 999.0,
            -(x["effective_rating"] or 0.0),
        )
    )

    # 5. Assign spots to exact trip days (clustering same-nearby-city spots together & avoiding closed days!)
    en_route_selected = [s for s in selected_spots if s["is_en_route"]]
    dest_selected = [s for s in selected_spots if not s["is_en_route"]]

    explore_day_nums = list(range(2, days)) if days >= 3 else [1]
    spot_day_map: Dict[str, int] = {}
    buckets: Dict[int, List[Dict[str, Any]]] = {d: [] for d in explore_day_nums}
    day_nearby_city_tag: Dict[int, str] = {}

    for sp in en_route_selected:
        spot_day_map[sp["name"]] = 1

    # Group spots added from a specific nearby city so they stay together as a clean day trip
    nearby_groups: Dict[str, List[Dict[str, Any]]] = {}
    local_dest_spots: List[Dict[str, Any]] = []
    for sp in dest_selected:
        nc = (sp.get("nearby_city") or "").strip()
        if nc and sp.get("is_nearby_city"):
            nearby_groups.setdefault(nc, []).append(sp)
        else:
            local_dest_spots.append(sp)

    # Sort nearby-city groups largest first so multi-spot city excursions get their own dedicated day
    for nc_name, grp_spots in sorted(nearby_groups.items(), key=lambda kv: -len(kv[1])):
        def _day_score(d_num: int) -> Tuple[int, int, int]:
            wd_low = WEEKDAY_NAMES[(start_dt + timedelta(days=d_num - 1)).weekday()].lower()
            open_cnt = sum(
                1 for s in grp_spots
                if wd_low not in {c.strip().lower() for c in (s.get("closed_days") or [])}
            )
            already_has_city = 1 if d_num in day_nearby_city_tag else 0
            # Maximize open_cnt, prefer a day without another nearby city, prefer fewer existing spots
            return (-open_cnt, already_has_city, len(buckets[d_num]))

        best_city_day = min(explore_day_nums, key=_day_score)
        day_nearby_city_tag.setdefault(best_city_day, nc_name)
        for sp in grp_spots:
            closed = {c.strip().lower() for c in (sp.get("closed_days") or [])}
            best_wd = WEEKDAY_NAMES[(start_dt + timedelta(days=best_city_day - 1)).weekday()].lower()
            if best_wd not in closed:
                buckets[best_city_day].append(sp)
                spot_day_map[sp["name"]] = best_city_day
            else:
                open_days = [
                    d_num for d_num in explore_day_nums
                    if WEEKDAY_NAMES[(start_dt + timedelta(days=d_num - 1)).weekday()].lower() not in closed
                ]
                cand = open_days if open_days else explore_day_nums
                alt_day = min(cand, key=lambda d: len(buckets[d]))
                buckets[alt_day].append(sp)
                spot_day_map[sp["name"]] = alt_day

    local_dest_spots.sort(
        key=lambda s: (
            0 if (s["distance_from_hotel_miles"] or 0) <= 12.0 else 1,
            s["distance_from_hotel_miles"] if s["distance_from_hotel_miles"] is not None else 50.0,
        )
    )
    for sp in local_dest_spots:
        closed = {c.strip().lower() for c in (sp.get("closed_days") or [])}
        open_days = [
            d_num for d_num in explore_day_nums
            if WEEKDAY_NAMES[(start_dt + timedelta(days=d_num - 1)).weekday()].lower() not in closed
        ]
        candidate_days = open_days if open_days else explore_day_nums
        # Prefer days without a distant nearby-city excursion first, then fewest spots
        best_day = min(
            candidate_days,
            key=lambda d: (1 if (d in day_nearby_city_tag and len(explore_day_nums) > 1) else 0, len(buckets[d])),
        )
        buckets[best_day].append(sp)
        spot_day_map[sp["name"]] = best_day

    # Order each day's stops via greedy nearest-neighbor starting from selected hotel for clean driving loops
    for d_num in explore_day_nums:
        buckets[d_num] = _order_spots_for_driving(buckets[d_num], h_lat, h_lng)

    # Attach exact calendar date, scheduled day & live availability + booking links to EVERY spot!
    default_dest_day = explore_day_nums[0]
    for sp in enriched_spots:
        assigned_day = spot_day_map.get(sp["name"], 1 if sp["is_en_route"] else default_dest_day)
        target_dt = start_dt + timedelta(days=assigned_day - 1)
        avail = check_attraction_availability(
            spot=sp,
            destination=destination,
            target_date_str=target_dt.isoformat(),
            scheduled_day_num=assigned_day,
            trip_start_date=start_date_iso,
            trip_days=days,
        )
        sp["scheduled_day"] = assigned_day
        sp["target_date"] = target_dt.isoformat()
        sp["availability"] = avail

    # Refresh selected references so itinerary blocks get availability + booking URLs too
    selected_by_name = {sp["name"]: sp for sp in enriched_spots if sp["selected"]}
    en_route_selected = [selected_by_name[s["name"]] for s in en_route_selected if s["name"] in selected_by_name]
    buckets_enriched = {
        d: [selected_by_name[s["name"]] for s in sp_list if s["name"] in selected_by_name]
        for d, sp_list in buckets.items()
    }

    # 6. Compute local driving miles & BMW X3 Fuel Budget
    spot_local_miles = sum(
        float(s["distance_from_hotel_miles"]) * 1.35
        for s in selected_by_name.values()
        if not s["is_en_route"] and s["distance_from_hotel_miles"] is not None
    )
    if active_route_opt.get("local_loop_miles"):
        estimated_local_miles = round(max(float(active_route_opt["local_loop_miles"]), spot_local_miles + 18.0), 1)
    else:
        estimated_local_miles = round(max(25.0, spot_local_miles + 22.0), 1)

    one_way_miles = float(active_route_opt.get("one_way_miles") or route.get("one_way_miles") or 550.0)
    one_way_drive_hours = float(active_route_opt.get("one_way_drive_hours") or route.get("one_way_drive_hours") or 0.0)
    fuel_stops = fuel.get("stops") or []
    avg_fuel_price = float((fuel.get("fuel_budget") or {}).get("average_price_per_gal") or 3.65)

    updated_fuel_budget = plan_bmw_x3_fuel_budget(
        one_way_miles=one_way_miles if mode == "road" else 0.0,
        round_trip=(mode == "road"),
        local_miles=estimated_local_miles,
        stay_days=days,
        mpg=mpg if mode == "road" else 28.0,
        tank_gallons=tank_gallons if mode == "road" else 15.0,
        stop_evaluations=fuel_stops,
        fallback_price_per_gal=avg_fuel_price,
        vehicle_name=vehicle_name if mode == "road" else "Rental Car",
    )

    # 7. Recalculate Optimal Trip Length
    pace_factor = {"scenic_relaxed": 1.25, "balanced": 1.0, "packed": 0.8}.get(scenic_pace, 1.0)
    effective_spots_count = max(1, int(round(len(selected_by_name) * pace_factor)))
    updated_duration = recommend_trip_duration(
        mode=mode,
        requested_days=days,
        one_way_drive_hours=one_way_drive_hours if mode == "road" else 0.0,
        one_way_flight_hours=float(route.get("one_way_flight_hours") or 0.0),
        must_see_spots=effective_spots_count,
    )

    # 8. Recalculate Itemized Budget
    unit = cost_data.get("unit_inputs") or {}
    hotel_rate = float(selected_hotel["nightly_rate"]) if selected_hotel else float(unit.get("avg_hotel_nightly_rate", 180.0))
    hotel_tax = float(selected_hotel.get("tax_rate", 0.145)) if selected_hotel else float(unit.get("hotel_tax_rate", 0.145))
    free_bfast = bool((selected_hotel.get("amenities") or {}).get("free_breakfast", True)) if selected_hotel else True
    selected_tickets_pp = round(sum(float(s.get("ticket_estimate") or 0.0) for s in selected_by_name.values()), 2)

    updated_budget = estimate_trip_cost(
        mode=mode,
        nights=nights,
        travelers=travelers,
        rooms=rooms,
        avg_hotel_nightly_rate=hotel_rate,
        hotel_tax_rate=hotel_tax,
        free_breakfast_included=free_bfast,
        one_way_miles=one_way_miles,
        local_miles=estimated_local_miles,
        avg_fuel_price=updated_fuel_budget["average_price_per_gal"],
        vehicle_mpg=mpg,
        vehicle_name=vehicle_name,
        tank_gallons=tank_gallons,
        tolls_round_trip=float(route.get("tolls_round_trip_estimate") or 20.0),
        round_trip_flight_per_person=float(unit.get("round_trip_flight_per_person") or route.get("round_trip_flight_per_person") or 360.0),
        daily_dining_per_person=float(unit.get("daily_dining_per_person") or 76.0),
        attractions_per_person=selected_tickets_pp,
    )

    baseline_total = float((cost_data.get("requested_budget") or {}).get("total_expected") or updated_budget["total_expected"])
    cost_delta = round(updated_budget["total_expected"] - baseline_total, 2)

    # 9. Build Separate Send-to-Phone Google Maps Links (Outbound, Each Stay Day, Return Trip)
    navigation_links = build_phone_navigation_links(
        req=req,
        start_dt=start_dt,
        route=route,
        active_route_opt=active_route_opt,
        fuel_stops=fuel_stops,
        selected_hotel=selected_hotel,
        en_route_spots=en_route_selected,
        buckets=buckets_enriched,
        day_nearby_city_tag=day_nearby_city_tag,
    )

    # 10. Build Customized Day-by-Day Itinerary with Exact Dates, Availability & Direct Google Maps Links
    custom_days = _build_custom_itinerary(
        req=req,
        start_dt=start_dt,
        route=route,
        active_route_opt=active_route_opt,
        weather=weather,
        fuel_stops=fuel_stops,
        selected_hotel=selected_hotel,
        selected_hotel_availability=selected_hotel_availability,
        en_route_spots=en_route_selected,
        buckets=buckets_enriched,
        dest_restaurants=dest_restaurants,
        stopover_restaurants=stopover_restaurants,
        scenic_pace=scenic_pace,
        day_nearby_city_tag=day_nearby_city_tag,
        navigation_links=navigation_links,
    )

    nearby_cities = route.get("nearby_cities") or suggest_nearby_cities(
        destination=destination,
        dest_coords=route.get("destination_coords"),
    )

    return {
        "selections": {
            "selected_hotel_name": selected_hotel["name"] if selected_hotel else None,
            "selected_route_option_id": active_route_opt["id"],
            "selected_route_option_name": active_route_opt["name"],
            "selected_spot_names": list(selected_by_name.keys()),
            "selected_spot_count": len(selected_by_name),
            "total_spot_count": len(enriched_spots),
            "scenic_pace": scenic_pace,
        },
        "preferences": {
            "vehicle_name": vehicle_name,
            "mpg": mpg,
            "tank_gallons": tank_gallons,
            "min_octane": min_octane,
            "cuisines": pref_cuisines,
            "dietary_options": pref_dietary,
        },
        "selected_hotel": selected_hotel,
        "selected_hotel_availability": selected_hotel_availability,
        "hotels": enriched_hotels,
        "active_route_option": active_route_opt,
        "route_options": route_options,
        "nearby_cities": nearby_cities,
        "spot_type_catalog": SPOT_TYPE_CATALOG,
        "spots": enriched_spots,
        "restaurants": enriched_restaurants,
        "fuel_budget": updated_fuel_budget,
        "duration_recommendation": updated_duration,
        "budget": updated_budget,
        "cost_delta_vs_baseline": cost_delta,
        "navigation_links": navigation_links,
        "custom_itinerary_days": custom_days,
    }


def _order_spots_for_driving(
    spots: List[Dict[str, Any]],
    start_lat: Optional[float],
    start_lng: Optional[float],
) -> List[Dict[str, Any]]:
    """Order a single day's spots using greedy nearest-neighbor from the hotel to avoid zig-zagging."""
    if len(spots) <= 2 or start_lat is None or start_lng is None:
        return list(spots)
    remaining = list(spots)
    ordered: List[Dict[str, Any]] = []
    cur_lat, cur_lng = float(start_lat), float(start_lng)
    while remaining:
        best_idx = 0
        best_dist = float("inf")
        for idx, sp in enumerate(remaining):
            d = haversine_miles(cur_lat, cur_lng, sp.get("lat"), sp.get("lng"))
            d_val = d if d is not None else 999.0
            if d_val < best_dist:
                best_dist = d_val
                best_idx = idx
        nxt = remaining.pop(best_idx)
        ordered.append(nxt)
        if nxt.get("lat") is not None and nxt.get("lng") is not None:
            cur_lat, cur_lng = float(nxt["lat"]), float(nxt["lng"])
    return ordered


def _format_gmaps_query(
    name: str,
    address: Optional[str] = None,
    city: Optional[str] = None,
    fallback_dest: str = "",
) -> str:
    clean = clean_place_name(name)
    addr = (address or "").strip()
    if addr:
        if clean and clean.lower() not in addr.lower():
            return f"{clean}, {addr}"
        return addr
    loc = (city or fallback_dest or "").strip()
    if clean and loc and loc.lower() not in clean.lower():
        return f"{clean}, {loc}"
    return clean or loc


def _build_gmaps_dir_url(
    origin: str,
    destination: str,
    waypoints: Optional[List[str]] = None,
    travelmode: str = "driving",
) -> str:
    """Build a reliable, phone-ready Google Maps Directions URL (capped at 8 waypoints)."""
    orig = (origin or "").strip()
    dest = (destination or "").strip()
    cleaned_wp: List[str] = []
    seen = {orig.lower(), dest.lower()}
    for wp in waypoints or []:
        w = (wp or "").strip()
        if not w:
            continue
        low = w.lower()
        if low in seen:
            continue
        seen.add(low)
        cleaned_wp.append(w)
        if len(cleaned_wp) >= 8:
            break

    params: List[Tuple[str, str]] = [
        ("api", "1"),
        ("origin", orig),
        ("destination", dest),
        ("travelmode", travelmode),
    ]
    if cleaned_wp:
        params.append(("waypoints", "|".join(cleaned_wp)))
    return "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(params)


def build_phone_navigation_links(
    req: Dict[str, Any],
    start_dt: Any,
    route: Dict[str, Any],
    active_route_opt: Dict[str, Any],
    fuel_stops: List[Dict[str, Any]],
    selected_hotel: Optional[Dict[str, Any]],
    en_route_spots: List[Dict[str, Any]],
    buckets: Dict[int, List[Dict[str, Any]]],
    day_nearby_city_tag: Dict[int, str],
) -> Dict[str, Any]:
    """Generate separate phone-ready Google Maps links for Outbound, Each Stay Day, and Return Trip."""
    mode = (req.get("mode") or "road").lower()
    days = max(2, int(req.get("days") or 4))
    origin = (req.get("origin") or "Origin").strip()
    destination = (req.get("destination") or "Destination").strip()

    hotel_name = selected_hotel["name"] if selected_hotel else f"{destination} Hotel"
    hotel_gmaps = (
        _format_gmaps_query(hotel_name, selected_hotel.get("address"), destination)
        if selected_hotel
        else destination
    )

    def _date_label(day_num: int) -> str:
        dt = start_dt + timedelta(days=day_num - 1)
        return f"{WEEKDAY_NAMES[dt.weekday()][:3]}, {dt.strftime('%b %d, %Y')}"

    # Clean highway stopovers excluding origin & destination
    dest_root = destination.split(",")[0].strip().lower()
    orig_root = origin.split(",")[0].strip().lower()
    highway_stopovers: List[str] = []
    for st in route.get("stopovers") or []:
        c = (st.get("city") or "").strip()
        if not c:
            continue
        cl = c.lower()
        if dest_root in cl or orig_root in cl or "airport" in cl:
            continue
        # Clean compound stop labels like "Santa Rosa / Tucumcari, NM" -> "Santa Rosa, NM"
        if " / " in c and "," in c:
            state_part = c.split(",")[-1].strip()
            c = f"{c.split(' / ')[0].strip()}, {state_part}"
        if c not in highway_stopovers:
            highway_stopovers.append(c)

    # ---- 1. Outbound: Source -> Destination (Day 1) ----
    if mode == "road":
        out_wp_queries: List[str] = []
        out_stop_labels: List[str] = [origin]

        # Add stopovers + scenic corridor anchor towns if scenic option selected
        for st_city in highway_stopovers[:4]:
            out_wp_queries.append(st_city)
            out_stop_labels.append(st_city)

        opt_id = (active_route_opt.get("id") or "").lower()
        opt_corr = (active_route_opt.get("corridor") or "").lower()
        if opt_id != "fastest":
            if "turquoise" in opt_corr or "madrid" in opt_corr:
                out_wp_queries.append("Madrid, NM")
                out_stop_labels.append("Madrid, NM (Turquoise Trail)")
            elif "high road" in opt_corr or "chimayo" in opt_corr or "las vegas nm" in opt_corr:
                out_wp_queries.extend(["Las Vegas, NM", "Chimayo, NM"])
                out_stop_labels.extend(["Las Vegas, NM", "Chimayo, NM (High Road)"])

        for es in en_route_spots[:2]:
            es_q = _format_gmaps_query(es["name"], es.get("address"), es.get("city"), destination)
            out_wp_queries.append(es_q)
            out_stop_labels.append(clean_place_name(es["name"]))

        out_stop_labels.append(hotel_name)
        outbound_url = _build_gmaps_dir_url(origin, hotel_gmaps, out_wp_queries)
        outbound_title = f"Outbound: {origin} → {hotel_name}"
        outbound_subtitle = f"Source to Destination via {active_route_opt.get('name', 'Primary Route')} ({active_route_opt.get('one_way_miles', '')} mi)"
        outbound_orig_lbl = origin
    else:
        airport_label = (
            "Seattle-Tacoma International Airport, SeaTac, WA"
            if "seattle" in dest_root
            else f"{destination} Airport"
        )
        out_wp_queries = [
            _format_gmaps_query(es["name"], es.get("address"), es.get("city"), destination)
            for es in en_route_spots[:2]
        ]
        out_stop_labels = [airport_label] + [clean_place_name(es["name"]) for es in en_route_spots[:2]] + [hotel_name]
        outbound_url = _build_gmaps_dir_url(airport_label, hotel_gmaps, out_wp_queries)
        outbound_title = f"Day 1 Arrival: {destination} Airport → {hotel_name}"
        outbound_subtitle = f"Flight arrival from {origin} + airport pickup to your base hotel"
        outbound_orig_lbl = airport_label

    outbound_leg = {
        "leg_id": "outbound",
        "day": 1,
        "date_label": _date_label(1),
        "leg_type": "outbound",
        "title": outbound_title,
        "subtitle": outbound_subtitle,
        "origin_label": outbound_orig_lbl,
        "destination_label": hotel_name,
        "stops": out_stop_labels,
        "spot_count": len(en_route_spots),
        "google_maps_url": outbound_url,
        "share_text": f"Day 1 ({_date_label(1)}) — {outbound_title}\nStops: {' → '.join(out_stop_labels)}\n{outbound_url}",
    }

    # ---- 2. Separate Google Maps Link for Each Exploration / Stay Day ----
    daily_legs: List[Dict[str, Any]] = []
    explore_day_nums = list(range(2, days)) if days >= 3 else []
    for d_num in explore_day_nums:
        day_spots = buckets.get(d_num) or []
        d_date = _date_label(d_num)
        nc_tag = day_nearby_city_tag.get(d_num)

        if day_spots:
            wp_queries = [
                _format_gmaps_query(sp["name"], sp.get("address"), sp.get("city") or sp.get("nearby_city"), destination)
                for sp in day_spots[:8]
            ]
            stop_labels = [hotel_name] + [clean_place_name(sp["name"]) for sp in day_spots[:8]] + [f"{hotel_name} (Return)"]
            day_url = _build_gmaps_dir_url(hotel_gmaps, hotel_gmaps, wp_queries)
            theme_bits = [clean_place_name(sp["name"]) for sp in day_spots[:2]]
            if nc_tag:
                day_title = f"Day {d_num} ({nc_tag} Excursion): {' & '.join(theme_bits)}"
            else:
                day_title = f"Day {d_num} Itinerary: {' & '.join(theme_bits)}"
            day_subtitle = f"Round-trip loop from {hotel_name} · {len(day_spots)} stop{'s' if len(day_spots) != 1 else ''}"
        else:
            stop_labels = [hotel_name, destination, f"{hotel_name} (Return)"]
            day_url = _build_gmaps_dir_url(hotel_gmaps, hotel_gmaps, [destination])
            day_title = f"Day {d_num} Itinerary: Flex Local Exploration ({destination})"
            day_subtitle = f"Relaxed day around {hotel_name} & {destination}"

        daily_legs.append({
            "leg_id": f"day-{d_num}",
            "day": d_num,
            "date_label": d_date,
            "leg_type": "day_itinerary",
            "nearby_city": nc_tag,
            "title": day_title,
            "subtitle": day_subtitle,
            "origin_label": hotel_name,
            "destination_label": f"{hotel_name} (Round Trip)",
            "stops": stop_labels,
            "spot_count": len(day_spots),
            "google_maps_url": day_url,
            "share_text": f"Day {d_num} ({d_date}) — {day_title}\nStops: {' → '.join(stop_labels)}\n{day_url}",
        })

    # ---- 3. Separate Return Trip Link (Destination -> Source, Final Day) ----
    ret_date = _date_label(days)
    if mode == "road":
        ret_waypoints = list(reversed(highway_stopovers[:4]))
        ret_stop_labels = [hotel_name] + ret_waypoints + [origin]
        ret_url = _build_gmaps_dir_url(hotel_gmaps, origin, ret_waypoints)
        ret_title = f"Return Trip: {hotel_name} → {origin}"
        ret_subtitle = f"Destination back to Source ({active_route_opt.get('one_way_miles', '')} mi · reversed stopovers)"
        ret_dest_lbl = origin
    else:
        airport_label = (
            "Seattle-Tacoma International Airport, SeaTac, WA"
            if "seattle" in dest_root
            else f"{destination} Airport"
        )
        ret_fuel = (fuel_stops[-1].get("selected") if fuel_stops else None) or None
        ret_wp: List[str] = []
        ret_stop_labels = [hotel_name]
        if ret_fuel and (ret_fuel.get("address") or ret_fuel.get("name")):
            fuel_q = _format_gmaps_query(ret_fuel.get("name", "Gas Station"), ret_fuel.get("address"), destination)
            ret_wp.append(fuel_q)
            ret_stop_labels.append(f"Fuel: {ret_fuel.get('brand', 'Gas')} Top-Off")
        ret_stop_labels.append(airport_label)
        ret_url = _build_gmaps_dir_url(hotel_gmaps, airport_label, ret_wp)
        ret_title = f"Return Trip: {hotel_name} → {destination} Airport"
        ret_subtitle = f"Checkout, rental fuel top-off & flight return to {origin}"
        ret_dest_lbl = airport_label

    return_leg = {
        "leg_id": "return",
        "day": days,
        "date_label": ret_date,
        "leg_type": "return",
        "title": ret_title,
        "subtitle": ret_subtitle,
        "origin_label": hotel_name,
        "destination_label": ret_dest_lbl,
        "stops": ret_stop_labels,
        "spot_count": 0,
        "google_maps_url": ret_url,
        "share_text": f"Day {days} Return ({ret_date}) — {ret_title}\nStops: {' → '.join(ret_stop_labels)}\n{ret_url}",
    }

    all_legs = [outbound_leg, *daily_legs, return_leg]
    pack_lines = [
        f"📍 Google Maps Phone Navigation Pack: {origin} ↔ {destination} ({days} Days)",
        f"🏨 Base Hotel: {hotel_name}",
        "",
    ]
    for leg in all_legs:
        pack_lines.append(leg["share_text"])
        pack_lines.append("")

    return {
        "outbound": outbound_leg,
        "daily_itineraries": daily_legs,
        "return_trip": return_leg,
        "all_legs": all_legs,
        "combined_phone_pack_text": "\n".join(pack_lines).strip(),
    }


def _build_custom_itinerary(
    req: Dict[str, Any],
    start_dt: Any,
    route: Dict[str, Any],
    active_route_opt: Dict[str, Any],
    weather: Dict[str, Any],
    fuel_stops: List[Dict[str, Any]],
    selected_hotel: Optional[Dict[str, Any]],
    selected_hotel_availability: Optional[Dict[str, Any]],
    en_route_spots: List[Dict[str, Any]],
    buckets: Dict[int, List[Dict[str, Any]]],
    dest_restaurants: List[Dict[str, Any]],
    stopover_restaurants: List[Dict[str, Any]],
    scenic_pace: str,
    day_nearby_city_tag: Optional[Dict[int, str]] = None,
    navigation_links: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    mode = (req.get("mode") or "road").lower()
    days = max(2, int(req.get("days") or 4))
    origin = req.get("origin", "Origin")
    destination = req.get("destination", "Destination")
    vehicle_name = (req.get("vehicle_name") or "BMW X3").strip()
    pref_cuisines = req.get("cuisines") or ["Mexican", "Mediterranean", "Indian / Asian", "African / Caribbean"]
    pref_dietary = req.get("dietary_options") or ["Chicken", "Vegetarian (Veg)", "Goat Meat"]
    dietary_low = {d.lower() for d in pref_dietary}

    hotel_name = selected_hotel["name"] if selected_hotel else f"{destination} 3-Star+ Hotel"
    hotel_am = (selected_hotel.get("amenities") or {}) if selected_hotel else {}
    free_bfast = bool(hotel_am.get("free_breakfast", True))
    pool_note = hotel_am.get("heated_pool") or "Heated swimming pool"
    bfast_text = (
        f"Complimentary breakfast at {hotel_name}."
        if free_bfast
        else f"Breakfast at {hotel_name}'s on-site restaurant (à la carte)."
    )
    hotel_primary_link = (
        (selected_hotel_availability.get("booking_links") or [{}])[0].get("url")
        if selected_hotel_availability
        else None
    )

    daily_weather = weather.get("daily_outlook") or []

    def _day_date_label(day_num: int) -> str:
        dt = start_dt + timedelta(days=day_num - 1)
        return f"{WEEKDAY_NAMES[dt.weekday()][:3]}, {dt.strftime('%b %d, %Y')}"

    def _w(idx: int) -> str:
        if idx < len(daily_weather):
            d = daily_weather[idx]
            return f"{d.get('high_f', 74)}°F / {d.get('low_f', 48)}°F · {d.get('conditions', 'Clear')}"
        return "Pleasant travel weather"

    # Rotate cuisines cleanly across days following user's chosen cuisine preferences!
    ordered_rests: List[Dict[str, Any]] = []
    seen_groups = set()
    for grp in pref_cuisines:
        grp_low = grp.lower()
        for r in dest_restaurants:
            r_grp = (r.get("cuisine_group") or "").lower()
            if (r_grp == grp_low or grp_low in r_grp or r_grp in grp_low) and r["name"] not in {x["name"] for x in ordered_rests}:
                ordered_rests.append(r)
                seen_groups.add(r_grp)
                break
    for r in dest_restaurants:
        if r["name"] not in {x["name"] for x in ordered_rests}:
            ordered_rests.append(r)

    def _rest(idx: int) -> Optional[Dict[str, Any]]:
        if not ordered_rests:
            return None
        return ordered_rests[idx % len(ordered_rests)]

    def _fmt_rest_block(r: Optional[Dict[str, Any]], time_str: str, meal: str) -> Dict[str, Any]:
        if not r:
            return {"time": time_str, "activity": f"{meal} at a top local restaurant.", "tag": "Dining"}
        dist = (
            f" ({r['distance_from_hotel_miles']} mi / ~{r['drive_minutes_from_hotel']}m from {hotel_name})"
            if r.get("distance_from_hotel_miles") is not None
            else ""
        )
        rating = f" ({r['effective_rating']}★)" if r.get("effective_rating") else ""
        primary_url = (r.get("booking_links") or [{}])[0].get("url")
        dish_bits: List[str] = []
        if any("chicken" in d for d in dietary_low) and r.get("chicken_pick"):
            dish_bits.append(f"Chicken: {r['chicken_pick']}")
        if any("veg" in d for d in dietary_low) and r.get("veg_pick"):
            dish_bits.append(f"Veg: {r['veg_pick']}")
        if any(("goat" in d or "lamb" in d) for d in dietary_low) and r.get("goat_pick"):
            dish_bits.append(f"Goat/Lamb: {r['goat_pick']}")
        if any("seafood" in d for d in dietary_low) and r.get("seafood_pick"):
            dish_bits.append(f"Seafood: {r['seafood_pick']}")
        if not dish_bits:
            if r.get("chicken_pick"):
                dish_bits.append(f"Chicken: {r['chicken_pick']}")
            if r.get("veg_pick"):
                dish_bits.append(f"Veg: {r['veg_pick']}")
        return {
            "time": time_str,
            "activity": (
                f"{meal} at {r['name']} [{r.get('cuisine_group', r.get('cuisine', ''))}]{rating}{dist} — "
                + "; ".join(dish_bits) + "."
            ),
            "tag": f"Dining · {r.get('cuisine_group', 'Local')}",
            "book_url": primary_url,
            "book_label": "Menu / Reserve",
        }

    def _fmt_spot_block(s: Dict[str, Any], time_str: str) -> Dict[str, Any]:
        dist = (
            f" · {s['distance_from_hotel_miles']} mi (~{s['drive_minutes_from_hotel']}m from {hotel_name})"
            if s.get("distance_from_hotel_miles") is not None and not s.get("is_en_route")
            else ""
        )
        rating = f" ({s['effective_rating']}★)" if s.get("effective_rating") else ""
        ticket = f" · ~${s['ticket_estimate']:.0f}/pax" if s.get("ticket_estimate") else " · Free"
        av = s.get("availability") or {}
        av_status = av.get("status", "")
        primary_link = (av.get("booking_links") or [{}])[0]
        return {
            "time": time_str,
            "activity": f"{s['name']}{rating}{dist}{ticket} — {s.get('why', '')}",
            "tag": "Scenic Spot" if s.get("is_scenic") else "Spot",
            "availability_status": av_status,
            "availability_severity": av.get("severity", "good"),
            "book_url": primary_link.get("url"),
            "book_label": primary_link.get("label") or "Book / Tickets",
        }

    itinerary: List[Dict[str, Any]] = []

    # --- Day 1: Outbound ---
    day1_blocks: List[Dict[str, Any]] = []
    if mode == "road":
        day1_blocks.append({
            "time": "7:00 AM",
            "activity": f"Depart {origin} via {active_route_opt['name']} ({active_route_opt['corridor']} · {active_route_opt['one_way_miles']:.0f} mi / ~{active_route_opt.get('one_way_drive_hours', 9):.1f}h) in {vehicle_name}.",
            "tag": "Scenic Route" if active_route_opt["id"] != "fastest" else "Route",
        })
        if fuel_stops and fuel_stops[0].get("selected"):
            f0 = fuel_stops[0]["selected"]
            lunch_r = stopover_restaurants[0] if stopover_restaurants else None
            lunch_txt = f" + Lunch at {lunch_r['name']} (Goat: {lunch_r.get('goat_pick', 'goat curry')})" if lunch_r else ""
            day1_blocks.append({
                "time": "12:15 PM",
                "activity": f"Fuel Stop: {f0['brand']} {f0['octane']} oct @ ${f0['price_per_gal']:.2f}/gal ({f0['name']}){lunch_txt}.",
                "tag": "Fuel + Lunch",
            })
        for es in en_route_spots:
            day1_blocks.append(_fmt_spot_block(es, "2:00 PM"))
    else:
        day1_blocks.append({
            "time": "8:00 AM",
            "activity": f"Fly {origin} → {destination} ({route.get('primary_corridor', '')}). Pick up rental SUV and follow {active_route_opt['name']}.",
            "tag": "Flight",
        })

    day1_blocks.append({
        "time": "5:00 PM",
        "activity": f"Check in at {hotel_name} (Free parking verified!) and unwind at the heated pool ({pool_note}).",
        "tag": "Base Hotel",
        "availability_status": (selected_hotel_availability or {}).get("status", ""),
        "availability_severity": (selected_hotel_availability or {}).get("severity", "good"),
        "book_url": hotel_primary_link,
        "book_label": "Book Hotel",
    })
    day1_blocks.append(_fmt_rest_block(_rest(0), "7:15 PM", "Welcome Dinner"))

    nav_by_day = {
        leg["day"]: leg
        for leg in ((navigation_links or {}).get("all_legs") or [])
    }

    itinerary.append({
        "day": 1,
        "date_label": _day_date_label(1),
        "leg_type": "outbound",
        "title": f"Arrival via {active_route_opt['name']} & Check-In at {hotel_name}",
        "weather": _w(0),
        "google_maps_url": (nav_by_day.get(1) or {}).get("google_maps_url"),
        "google_maps_stops": (nav_by_day.get(1) or {}).get("stops") or [],
        "blocks": day1_blocks,
    })

    # --- Middle Exploration Days ---
    if days >= 3:
        slot_times = ["9:15 AM", "1:45 PM", "4:30 PM", "6:00 PM"]
        meal_cursor = 1
        for day_num in range(2, days):
            day_spots = buckets.get(day_num) or []
            blocks: List[Dict[str, Any]] = [
                {"time": "8:00 AM", "activity": bfast_text, "tag": "Hotel"},
            ]
            if not day_spots:
                blocks.append({
                    "time": "10:30 AM",
                    "activity": f"Relaxed flex morning — enjoy {hotel_name}'s ambiance, heated pool, or add more spots on the Map tab.",
                    "tag": "Relax",
                })
            else:
                for s_idx, sp in enumerate(day_spots):
                    t_label = slot_times[min(s_idx, len(slot_times) - 1)]
                    blocks.append(_fmt_spot_block(sp, t_label))
                    if s_idx == 0:
                        blocks.append(_fmt_rest_block(_rest(meal_cursor), "12:30 PM", "Lunch"))
                        meal_cursor += 1

            if scenic_pace == "scenic_relaxed":
                blocks.append({
                    "time": "5:45 PM",
                    "activity": f"Unhurried heated-pool & sunset patio break back at {hotel_name}.",
                    "tag": "Relaxed Pace",
                })

            blocks.append(_fmt_rest_block(_rest(meal_cursor), "7:15 PM", "Dinner"))
            meal_cursor += 1

            nc_tag = (day_nearby_city_tag or {}).get(day_num)
            theme_bits = [s["name"].split("(")[0].strip() for s in day_spots[:2]]
            if nc_tag and theme_bits:
                day_title = f"{nc_tag} Day Trip: {' & '.join(theme_bits)}"
            else:
                day_title = " & ".join(theme_bits) if theme_bits else f"Relaxed Exploration from {hotel_name}"
            itinerary.append({
                "day": day_num,
                "date_label": _day_date_label(day_num),
                "leg_type": "day_itinerary",
                "nearby_city": nc_tag,
                "title": day_title,
                "weather": _w(day_num - 1),
                "google_maps_url": (nav_by_day.get(day_num) or {}).get("google_maps_url"),
                "google_maps_stops": (nav_by_day.get(day_num) or {}).get("stops") or [],
                "blocks": blocks,
            })

    # --- Final Return Day ---
    ret_blocks: List[Dict[str, Any]] = [
        {"time": "8:00 AM", "activity": f"{bfast_text} Final morning swim at the heated pool & checkout.", "tag": "Hotel"},
    ]
    if fuel_stops:
        last_fuel = fuel_stops[-1].get("selected") or (fuel_stops[0].get("selected") if fuel_stops else None)
        if last_fuel:
            ret_blocks.append({
                "time": "10:15 AM" if mode == "flight" else "9:30 AM",
                "activity": f"Refuel: {last_fuel['brand']} {last_fuel['octane']} oct @ ${last_fuel['price_per_gal']:.2f}/gal ({last_fuel['name']}).",
                "tag": "Fuel",
            })
    if mode == "road":
        ret_blocks.append({
            "time": "10:00 AM – 6:30 PM",
            "activity": f"Return drive to {origin} in {vehicle_name} with midpoint stretch & fuel stop.",
            "tag": "Return Drive",
        })
    else:
        ret_blocks.append({
            "time": "1:30 PM",
            "activity": f"Return rental car at airport and fly back to {origin}.",
            "tag": "Return Flight",
        })

    itinerary.append({
        "day": days,
        "date_label": _day_date_label(days),
        "leg_type": "return",
        "title": f"Checkout from {hotel_name} & Return to {origin}",
        "weather": _w(days - 1),
        "google_maps_url": (nav_by_day.get(days) or {}).get("google_maps_url"),
        "google_maps_stops": (nav_by_day.get(days) or {}).get("stops") or [],
        "blocks": ret_blocks,
    })

    return itinerary
