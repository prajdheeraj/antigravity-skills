"""Rich realistic sample scenarios for Interactive Demo Mode (when no GEMINI_API_KEY is set).

Includes real GPS coordinates (lat/lng) for interactive mapping, selectable Fastest vs.
Scenic route options with polylines, hotels, restaurants, fuel stops, and spots to visit.

All fuel arbitrage selections, BMW X3 30 MPG fuel costs, cross-platform Effective Ratings,
hotel-to-spot distances, custom itineraries, optimal trip durations, and itemized budgets
are calculated live by `engine.trip_math` and `engine.customizer`.
"""

from __future__ import annotations

from typing import Any, Dict, List


def _normalize_pref_list(raw: Any, default: List[str]) -> List[str]:
    if isinstance(raw, list):
        items = [str(x).strip() for x in raw if str(x).strip()]
        return items if items else list(default)
    if isinstance(raw, str) and raw.strip():
        items = [x.strip() for x in raw.split(",") if x.strip()]
        return items if items else list(default)
    return list(default)


def _select_demo_restaurants(
    all_restaurants: List[Dict[str, Any]],
    cuisines: List[str],
    destination: str,
    dest_lat: float,
    dest_lng: float,
) -> List[Dict[str, Any]]:
    """Filter/prioritize demo restaurants to match the user's chosen cuisines."""
    if not cuisines:
        return all_restaurants

    wanted_low = [c.lower() for c in cuisines]

    def _matches(rest: Dict[str, Any], target_low: str) -> bool:
        grp = (rest.get("cuisine_group") or "").lower()
        cui = (rest.get("cuisine") or "").lower()
        tokens = [t.strip() for t in target_low.replace("&", "/").split("/") if t.strip()]
        if target_low in grp or target_low in cui or grp in target_low:
            return True
        return any(tok in grp or tok in cui for tok in tokens if len(tok) >= 3)

    matched: List[Dict[str, Any]] = []
    seen_names = set()
    missing_cuisines: List[str] = []

    for idx, c_label in enumerate(cuisines):
        c_low = wanted_low[idx]
        found_for_cuisine = False
        for r in all_restaurants:
            if _matches(r, c_low):
                found_for_cuisine = True
                if r["name"] not in seen_names:
                    matched.append(r)
                    seen_names.add(r["name"])
        if not found_for_cuisine:
            missing_cuisines.append(c_label)

    # Synthesize helpful demo previews for any custom cuisine not in the built-in sample list
    for idx, custom_c in enumerate(missing_cuisines[:3]):
        offset = 0.008 * (idx + 1)
        matched.append({
            "name": f"{custom_c} Kitchen & Bistro ({destination})",
            "cuisine": f"Authentic {custom_c}",
            "cuisine_group": custom_c,
            "location": f"Central {destination}",
            "lat": round(dest_lat + offset, 4),
            "lng": round(dest_lng - offset * 0.7, 4),
            "price_tier": "$$",
            "avg_per_person": 27.0,
            "chicken_pick": f"Signature {custom_c} Spiced Grilled Chicken Entree",
            "veg_pick": f"Chef's Seasonal Vegetarian {custom_c} Specialty Platter",
            "goat_pick": f"Slow-Braised {custom_c} Goat / Lamb House Special (or ask for daily special)",
            "seafood_pick": f"Pan-Seared {custom_c} Coastal Catch",
            "ambiance": f"Lively local favorite showcasing authentic {custom_c} flavors (Demo Mode preview — add a Gemini API key for live Google Search restaurant picks).",
            "user_feedback_summary": f"Demo preview for your custom '{custom_c}' preference. Connect a Gemini API key in Settings to pull live top-reviewed {custom_c} spots in {destination}.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 920},
                    {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 410},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 215},
                ],
                "recent_rating_5": 4.64,
                "recent_trend": "stable",
                "pros": [f"Matches your custom {custom_c} preference", "Strong chicken & vegetarian balance"],
                "red_flags": ["Demo placeholder — enable Live Gemini Search for real-time local venues"],
            },
        })

    return matched if matched else all_restaurants


def build_demo_bundle(req: Dict[str, Any]) -> Dict[str, Any]:
    """Return realistic per-agent base findings tailored to road or flight mode."""
    mode = (req.get("mode") or "road").strip().lower()
    origin = (req.get("origin") or ("Dallas, TX" if mode == "road" else "Austin, TX")).strip()
    destination = (req.get("destination") or ("Santa Fe, NM" if mode == "road" else "Seattle, WA")).strip()
    requested_days = max(1, int(req.get("days") or 4))
    start_date = (req.get("start_date") or "2026-05-15").strip()
    vehicle_name = (req.get("vehicle_name") or "BMW X3").strip()
    cuisines = _normalize_pref_list(
        req.get("cuisines"),
        ["Mexican", "Mediterranean", "Indian / Asian", "African / Caribbean"],
    )
    dietary_options = _normalize_pref_list(
        req.get("dietary_options"),
        ["Chicken", "Vegetarian (Veg)", "Goat Meat"],
    )

    if mode == "road":
        return _road_demo(origin, destination, requested_days, start_date, vehicle_name, cuisines, dietary_options)
    return _flight_demo(origin, destination, requested_days, start_date, vehicle_name, cuisines, dietary_options)


def _road_demo(
    origin: str,
    destination: str,
    requested_days: int,
    start_date: str,
    vehicle_name: str = "BMW X3",
    cuisines: List[str] = None,
    dietary_options: List[str] = None,
) -> Dict[str, Any]:
    is_default = ("dallas" in origin.lower() and "santa fe" in destination.lower())
    one_way_miles = 640.0 if is_default else 560.0
    one_way_hours = 9.5 if is_default else 8.4

    route = {
        "mode": "road",
        "origin": origin,
        "destination": destination,
        "origin_coords": {"lat": 32.7767, "lng": -96.7970},
        "destination_coords": {"lat": 35.6870, "lng": -105.9378},
        "primary_corridor": (
            "US-287 N → I-40 W → US-285 N (via Wichita Falls, Amarillo & Santa Rosa)"
            if is_default
            else f"Primary Interstate Corridor ({origin} → {destination})"
        ),
        "alternative_route": (
            "Scenic Turquoise Trail & Palo Duro Rim Route (US-287 → Palo Duro → I-40 → NM-14 Turquoise Trail)"
            if is_default
            else "Scenic Mountain & Canyon Byway (+45 mi, sweeping overlooks)"
        ),
        "one_way_miles": one_way_miles,
        "one_way_drive_hours": one_way_hours,
        "one_way_flight_hours": 0.0,
        "time_zone_note": "Mountain Time (-1 hr gained westbound)" if is_default else "Check local time zone shift along corridor",
        "tolls_round_trip_estimate": 12.0 if is_default else 22.0,
        "route_options": [
            {
                "id": "fastest",
                "name": "Fastest Interstate Corridor",
                "badge": "Balanced · Direct",
                "corridor": "US-287 N → I-40 W → US-285 N" if is_default else f"Direct Highway ({origin} → {destination})",
                "one_way_miles": one_way_miles,
                "one_way_drive_hours": one_way_hours,
                "scenic_score": 3.8,
                "description": "Most direct highway pace with clean stops in Wichita Falls, Amarillo, and Santa Rosa.",
                "waypoints": [
                    [32.7767, -96.7970],  # Dallas
                    [33.9137, -98.4934],  # Wichita Falls
                    [35.2220, -101.8313], # Amarillo
                    [35.1717, -103.7250], # Tucumcari
                    [34.9387, -104.6825], # Santa Rosa
                    [35.4250, -105.7500], # Clines Corners / US-285
                    [35.6870, -105.9378], # Santa Fe
                ],
                "highlight_spots": ["Santa Fe Plaza & Loretto Chapel", "Meow Wolf Santa Fe (House of Eternal Return)"],
            },
            {
                "id": "scenic",
                "name": "Scenic Canyons & Turquoise Trail",
                "badge": "Most Scenic · +58 mi",
                "corridor": "US-287 → Palo Duro Rim → I-40 → NM-14 Turquoise Trail National Scenic Byway" if is_default else "Scenic Canyon & Ridge National Byway",
                "one_way_miles": one_way_miles + 58.0,
                "one_way_drive_hours": round(one_way_hours + 1.2, 1),
                "scenic_score": 4.9,
                "description": f"Adds red-rock Palo Duro Canyon rim vistas, artistic mining town Madrid, and twisty NM-14 Turquoise Trail curves tailor-made for your {vehicle_name}.",
                "waypoints": [
                    [32.7767, -96.7970],  # Dallas
                    [33.9137, -98.4934],  # Wichita Falls
                    [34.9400, -101.6600], # Palo Duro Canyon
                    [35.2220, -101.8313], # Amarillo
                    [34.9387, -104.6825], # Santa Rosa
                    [35.1000, -106.1500], # Tijeras / NM-14 South
                    [35.4061, -106.1536], # Madrid (Turquoise Trail)
                    [35.6870, -105.9378], # Santa Fe
                ],
                "highlight_spots": [
                    "Palo Duro Canyon Overlook (En-Route Detour)",
                    "Turquoise Trail & Madrid Scenic Byway",
                    "Hyde Memorial State Park & Ski Basin Overlook",
                    "Bandelier National Monument",
                ],
            },
            {
                "id": "scenic_alpine",
                "name": "High Road to Taos & Alpine Loop",
                "badge": "Epic Mountain Drive · +105 mi",
                "corridor": "US-287 → I-40 → Las Vegas NM → High Road Alpine Foothills → Santa Fe" if is_default else "High-Elevation Mountain Loop",
                "one_way_miles": one_way_miles + 105.0,
                "one_way_drive_hours": round(one_way_hours + 2.0, 1),
                "scenic_score": 5.0,
                "description": "Sweeping Sangre de Cristo mountain passes, historic Chimayo adobe villages, and pine-forest switchbacks (recommend adding +1 day).",
                "waypoints": [
                    [32.7767, -96.7970],  # Dallas
                    [33.9137, -98.4934],  # Wichita Falls
                    [35.2220, -101.8313], # Amarillo
                    [34.9387, -104.6825], # Santa Rosa
                    [35.5939, -105.2239], # Las Vegas NM
                    [36.0006, -105.9397], # Chimayo / High Road
                    [35.7565, -105.8140], # Hyde Park / Ski Basin
                    [35.6870, -105.9378], # Santa Fe
                ],
                "highlight_spots": [
                    "Hyde Memorial State Park & Ski Basin Overlook",
                    "Bandelier National Monument",
                    "Turquoise Trail & Madrid Scenic Byway",
                ],
            },
        ],
        "stopovers": [
            {
                "order": 1,
                "city": "Wichita Falls, TX" if is_default else f"Mid-Leg Stop 1 ({origin} corridor)",
                "lat": 33.9137,
                "lng": -98.4934,
                "cumulative_miles": 140,
                "cumulative_hours": 2.1,
                "stop_type": "Rest & Coffee",
                "dwell_minutes": 25,
                "why": "Clean stretch-your-legs stop with Lucy Park waterfall views & easy highway re-entry.",
            },
            {
                "order": 2,
                "city": "Amarillo, TX" if is_default else "Midpoint Hub & Fuel Stop",
                "lat": 35.2220,
                "lng": -101.8313,
                "cumulative_miles": 365,
                "cumulative_hours": 5.4,
                "stop_type": "Fuel Zone + Lunch + Scenic",
                "dwell_minutes": 75,
                "why": f"Ideal {vehicle_name} refuel window (~365 mi), Palo Duro Canyon rim detour, and top stopover lunch.",
            },
            {
                "order": 3,
                "city": "Santa Rosa / Tucumcari, NM" if is_default else "Scenic Overlook & Stretch",
                "lat": 34.9387,
                "lng": -104.6825,
                "cumulative_miles": 515,
                "cumulative_hours": 7.6,
                "stop_type": "Scenic & Rest",
                "dwell_minutes": 30,
                "why": "Historic Route 66 neon corridor and Blue Hole crystal-clear artesian swimming hole.",
            },
            {
                "order": 4,
                "city": destination,
                "lat": 35.6870,
                "lng": -105.9378,
                "cumulative_miles": one_way_miles,
                "cumulative_hours": one_way_hours,
                "stop_type": "Destination Arrival + Top-Off Fuel",
                "dwell_minutes": 0,
                "why": "Arrive with plenty of daylight to check in, relax at the heated pool, and head to dinner.",
            },
        ],
        "spots_to_visit": [
            {
                "id": "spot-meow-wolf",
                "name": "Meow Wolf Santa Fe (House of Eternal Return)" if is_default else f"{destination} Signature Immersive Museum",
                "area": f"Midtown {destination}",
                "address": "1352 Rufina Cir, Santa Fe, NM 87507" if is_default else "",
                "lat": 35.6540,
                "lng": -105.9965,
                "category": "Art & Immersive",
                "is_scenic": False,
                "default_selected": True,
                "estimated_hours": 2.5,
                "ticket_estimate": 42.0,
                "best_time": "Afternoon (indoor)",
                "hours": "Daily 10:00 AM – 8:00 PM (Fri–Sat until 9:00 PM)",
                "closed_days": [],
                "timed_entry_required": True,
                "booking_note": "Timed-entry slots sell out 3–7 days ahead on weekends — reserve online.",
                "official_booking_url": "https://meowwolf.com/visit/santa-fe" if is_default else "",
                "why": "World-famous multi-sensory interactive art installation — book timed entry early.",
            },
            {
                "id": "spot-canyon-rd",
                "name": "Canyon Road Arts District" if is_default else f"{destination} Historic Arts & Walkable District",
                "area": f"Eastside {destination}",
                "address": "Canyon Rd, Santa Fe, NM 87501" if is_default else "",
                "lat": 35.6815,
                "lng": -105.9255,
                "category": "Culture & Stroll",
                "is_scenic": True,
                "default_selected": True,
                "estimated_hours": 2.5,
                "ticket_estimate": 0.0,
                "best_time": "Afternoon",
                "hours": "Galleries open daily ~10:00 AM – 5:00 PM (stroll anytime)",
                "closed_days": [],
                "timed_entry_required": False,
                "booking_note": "Free open-air walk; optional guided art walk tours available.",
                "official_booking_url": "https://visitcanyonroad.com/" if is_default else "",
                "why": "Half-mile adobe lane lined with 80+ galleries, sculpture gardens, and sunlit courtyards.",
            },
            {
                "id": "spot-bandelier",
                "name": "Bandelier National Monument" if is_default else f"{destination} Scenic National Park / Canyon",
                "area": "45 min NW of Santa Fe" if is_default else f"40 min from {destination}",
                "city": "Los Alamos, NM" if is_default else destination,
                "address": "15 Entrance Rd, Los Alamos, NM 87544" if is_default else "",
                "lat": 35.7789,
                "lng": -106.2710,
                "category": "Nature & Scenic",
                "is_scenic": True,
                "default_selected": True,
                "estimated_hours": 3.5,
                "ticket_estimate": 25.0,
                "best_time": "Morning (before 9:30 AM)",
                "hours": "Dawn to Dusk daily (Visitor Center 9:00 AM – 5:00 PM)",
                "closed_days": [],
                "timed_entry_required": False,
                "booking_note": "$25/vehicle pass (valid 7 days); mid-May to Oct shuttle runs 9 AM–3 PM — arrive before 9 AM to drive straight in.",
                "official_booking_url": "https://www.nps.gov/band/planyourvisit/fees.htm" if is_default else "",
                "secondary_official_url": "https://www.nps.gov/band/index.htm" if is_default else "",
                "secondary_official_label": "NPS Official Park Guide",
                "why": "Ancestral cliff dwellings, wooden ladders into kivas, and dramatic canyon trails.",
            },
            {
                "id": "spot-plaza",
                "name": "Santa Fe Plaza & Loretto Chapel" if is_default else f"{destination} Old Town Plaza & Landmarks",
                "area": f"Downtown {destination}",
                "address": "207 Old Santa Fe Trail, Santa Fe, NM 87501" if is_default else "",
                "lat": 35.6870,
                "lng": -105.9378,
                "category": "Historic Landmark",
                "is_scenic": False,
                "default_selected": True,
                "estimated_hours": 2.0,
                "ticket_estimate": 6.0,
                "best_time": "Morning",
                "hours": "Plaza open 24/7 · Loretto Chapel 9:00 AM – 5:00 PM (Sun from 10:30 AM)",
                "closed_days": [],
                "timed_entry_required": False,
                "booking_note": "Loretto Chapel tickets purchased at door (~$5–$6); Plaza is free.",
                "official_booking_url": "https://www.lorettochapel.com/" if is_default else "",
                "why": "400-year-old adobe plaza, Palace of the Governors artisan market, and miraculous spiral staircase.",
            },
            {
                "id": "spot-okeeffe",
                "name": "Georgia O'Keeffe Museum & Railyard Market" if is_default else f"{destination} Botanical Gardens & Local Market",
                "area": f"Downtown {destination}",
                "address": "217 Johnson St, Santa Fe, NM 87501" if is_default else "",
                "lat": 35.6889,
                "lng": -105.9415,
                "category": "Museum & Market",
                "is_scenic": False,
                "default_selected": True,
                "estimated_hours": 2.5,
                "ticket_estimate": 22.0,
                "best_time": "Midday (indoor)",
                "hours": "Thu–Mon 10:00 AM – 5:00 PM (Closed Tuesdays & Wednesdays)",
                "closed_days": ["Tuesday", "Wednesday"],
                "timed_entry_required": True,
                "booking_note": "Advance timed tickets strongly recommended; museum closes Tue/Wed.",
                "official_booking_url": "https://www.okeeffemuseum.org/tickets-tours/" if is_default else "",
                "why": "Iconic Southwest art paired with vibrant local artisan market & coffee roasters.",
            },
            {
                "id": "spot-hyde-park",
                "name": "Hyde Memorial State Park & Ski Basin Overlook" if is_default else f"{destination} Sunset Mountain Overlook",
                "area": "Sangre de Cristo Foothills" if is_default else f"{destination} Scenic Ridge",
                "address": "740 Hyde Park Rd, Santa Fe, NM 87501" if is_default else "",
                "lat": 35.7354,
                "lng": -105.8364,
                "category": "Scenic Drive & Sunset",
                "is_scenic": True,
                "default_selected": True,
                "estimated_hours": 2.0,
                "ticket_estimate": 5.0,
                "best_time": "Golden Hour / Sunset",
                "hours": "Daily 7:00 AM – 9:00 PM",
                "closed_days": [],
                "timed_entry_required": False,
                "booking_note": "$5 day-use parking fee at self-pay station; no reservation needed for scenic overlooks.",
                "official_booking_url": "https://www.emnrd.nm.gov/spd/states-parks/hyde-memorial-state-park/" if is_default else "",
                "why": f"Twisty scenic alpine drive in your {vehicle_name} up to 10,000 ft pines with sweeping sunset vistas.",
            },
            {
                "id": "spot-palo-duro",
                "name": "Palo Duro Canyon Overlook (En-Route Detour)" if is_default else "En-Route Scenic Canyon Overlook",
                "area": "Amarillo Stopover" if is_default else "Midpoint Stopover",
                "city": "Canyon, TX" if is_default else "Midpoint Stopover",
                "address": "11450 Park Rd 5, Canyon, TX 79015" if is_default else "",
                "lat": 34.9372,
                "lng": -101.6592,
                "category": "Scenic Route Gem",
                "is_scenic": True,
                "default_selected": True,
                "estimated_hours": 1.5,
                "ticket_estimate": 8.0,
                "best_time": "En-Route Midday",
                "hours": "Daily 7:00 AM – 9:00 PM",
                "closed_days": [],
                "timed_entry_required": True,
                "booking_note": "Texas State Parks day pass ($8/adult) often reaches capacity on Fri–Sun — reserve online beforehand.",
                "official_booking_url": "https://texasstateparks.reserveamerica.com/camping/palo-duro-canyon-state-park/r/deDetails.do?contractCode=TX&parkId=1200105" if is_default else "",
                "secondary_official_url": "https://tpwd.texas.gov/state-parks/palo-duro-canyon" if is_default else "",
                "secondary_official_label": "Texas Parks & Wildlife Info",
                "why": "Second-largest canyon in the US — unforgettable red-rock break midway through the drive.",
            },
            {
                "id": "spot-turquoise-trail",
                "name": "Turquoise Trail & Madrid Scenic Byway" if is_default else f"{destination} Scenic Backroad & Artisan Village",
                "area": "NM-14 South Approach" if is_default else "Scenic South Loop",
                "city": "Madrid, NM" if is_default else destination,
                "address": "NM-14, Madrid, NM 87010" if is_default else "",
                "lat": 35.4061,
                "lng": -106.1536,
                "category": "Scenic Byway",
                "is_scenic": True,
                "default_selected": False,
                "estimated_hours": 2.0,
                "ticket_estimate": 0.0,
                "best_time": "Afternoon Scenic Drive",
                "hours": "Scenic highway open 24/7 · Madrid galleries typically open Thu–Mon 10 AM – 5 PM",
                "closed_days": [],
                "timed_entry_required": False,
                "booking_note": "Free scenic drive; stop in Madrid for artisan shops & coffee.",
                "official_booking_url": "https://www.turquoisetrail.org/" if is_default else "",
                "secondary_official_url": "https://fhwaapps.fhwa.dot.gov/bywaysp/view/byway.aspx?byway=2094" if is_default else "",
                "secondary_official_label": "National Scenic Byways Guide",
                "why": "Colorful historic turquoise-mining town of Madrid nestled along dramatic desert mountain curves.",
            },
        ],
    }

    weather = {
        "forecast_basis": f"Seasonal Climate Normals (around {start_date})",
        "route_segments": [
            {"location": origin, "high_f": 84, "low_f": 64, "conditions": "Partly sunny, light south breeze", "precip_pct": 20, "impact": "Smooth morning departure; watch afternoon pop-up showers."},
            {"location": "Amarillo, TX (Midpoint)" if is_default else "Midpoint Corridor", "high_f": 79, "low_f": 52, "conditions": "Sunny & breezy (15–22 mph crosswinds)", "precip_pct": 15, "impact": "Clear highway visibility; moderate plains crosswinds on US-287/I-40."},
            {"location": "Santa Rosa / Glorieta Pass" if is_default else "High Elevation Approach", "high_f": 73, "low_f": 46, "conditions": "Crisp mountain air, clear skies", "precip_pct": 10, "impact": "Cooler air at 7,000+ ft; excellent visibility and dry roads."},
            {"location": destination, "high_f": 74, "low_f": 45, "conditions": "Bright high-desert sunshine, cool evenings", "precip_pct": 10, "impact": "Ideal sightseeing weather; heated hotel pool feels amazing in crisp 48°F evenings!"},
        ],
        "daily_outlook": [
            {"day": f"Day {i + 1}", "high_f": 73 + (i % 3), "low_f": 44 + (i % 3), "conditions": "Sunny & crisp" if i != 2 else "Partly cloudy afternoon", "best_window": "8:30 AM – 4:30 PM"}
            for i in range(max(requested_days, 5))
        ],
        "hazards": [
            "High-elevation UV & dry air (7,000 ft): hydrate well and pack lip balm + SPF.",
            "Large day/night temperature swing (~30°F drop after sunset) — bring a light jacket for evening walks.",
            "Afternoon plains gusts near Amarillo; keep both hands steady when passing semis.",
        ],
        "packing_tips": [
            "Layered outfits (breathable tee for 75°F sun + fleece/jacket for 45°F evenings)",
            "Swimwear & sandals for the heated hotel pool after sunset",
            "Refillable water bottles, sunglasses, and comfortable walking shoes for adobe/trail terrain",
        ],
    }

    fuel_stops_raw = [
        {
            "stop_name": "Stop 1 — Amarillo, TX (I-40 / Soncy Rd — ~365 mi)",
            "mile_marker": 365,
            "lat": 35.1903,
            "lng": -101.9389,
            "hours_note": "Costco Gas open 6:00 AM – 8:30 PM; Shell & Exxon open 24/7.",
            "candidates": [
                {"brand": "Shell", "name": "Shell — I-40 Exit 64 & Soncy Rd", "location": "Amarillo, TX", "address": "7401 I-40 W, Amarillo, TX", "lat": 35.1930, "lng": -101.9360, "detour_miles": 0.4, "grades": {"87": 3.19, "89": 3.69, "93": 3.89}},
                {"brand": "Costco", "name": "Costco Gas — Soncy Rd", "location": "Amarillo, TX", "address": "2500 S Soncy Rd, Amarillo, TX", "lat": 35.1865, "lng": -101.9420, "detour_miles": 1.2, "grades": {"87": 2.95, "93": 3.45}},
                {"brand": "Walmart Gas", "name": "Walmart / Murphy USA — Coulter St", "location": "Amarillo, TX", "address": "4215 Canyon Dr, Amarillo, TX", "lat": 35.1710, "lng": -101.8690, "detour_miles": 0.9, "grades": {"87": 2.99, "89": 3.49, "93": 3.79}},
                {"brand": "Sam's Club Gas", "name": "Sam's Club Fuel — I-40", "location": "Amarillo, TX", "address": "2201 Ross-Osage Dr, Amarillo, TX", "lat": 35.1890, "lng": -101.8120, "detour_miles": 0.7, "grades": {"87": 2.97, "89": 3.48, "93": 3.69}},
                {"brand": "Exxon", "name": "Exxon — I-40 Exit 66", "location": "Amarillo, TX", "address": "5601 I-40 W, Amarillo, TX", "lat": 35.1912, "lng": -101.9010, "detour_miles": 0.3, "grades": {"87": 3.12, "89": 3.62, "93": 3.92}},
            ],
        },
        {
            "stop_name": f"Stop 2 — {destination} Arrival / Return Top-Off (~640 mi)",
            "mile_marker": one_way_miles,
            "lat": 35.6395,
            "lng": -106.0125,
            "hours_note": "Shell & Mobil open 24/7 along Cerrillos Rd; Sam's Club open 6:00 AM – 9:00 PM.",
            "candidates": [
                {"brand": "Shell", "name": "Shell V-Power — Cerrillos Rd & I-25", "location": destination, "address": "3990 Cerrillos Rd, Santa Fe, NM" if is_default else f"I-25 Exit, {destination}", "lat": 35.6395, "lng": -106.0125, "detour_miles": 0.5, "grades": {"87": 3.29, "89": 3.62, "91": 3.74}},
                {"brand": "Sam's Club Gas", "name": "Sam's Club Gas — Cerrillos Rd", "location": destination, "address": "4201 Rodeo Rd, Santa Fe, NM" if is_default else f"Warehouse Pkwy, {destination}", "lat": 35.6352, "lng": -106.0190, "detour_miles": 1.1, "grades": {"87": 3.15, "89": 3.55, "91": 3.72}},
                {"brand": "Walmart Gas", "name": "Walmart / Murphy USA — Herrera Dr", "location": destination, "address": "5701 Herrera Dr, Santa Fe, NM" if is_default else f"South Plaza, {destination}", "lat": 35.6228, "lng": -106.0385, "detour_miles": 0.8, "grades": {"87": 3.19, "89": 3.58, "91": 3.78}},
                {"brand": "Mobil", "name": "Mobil — St Francis Dr", "location": destination, "address": "1610 St Francis Dr, Santa Fe, NM" if is_default else f"Central Blvd, {destination}", "lat": 35.6685, "lng": -105.9612, "detour_miles": 0.6, "grades": {"87": 3.31, "89": 3.69, "91": 3.95}},
            ],
        },
        {
            "stop_name": "Stop 3 — Return Leg Midpoint (Wichita Falls Corridor — ~1,020 mi)",
            "mile_marker": 1020,
            "lat": 33.8965,
            "lng": -98.5340,
            "hours_note": "Walmart Gas & Exxon open 24/7 right off US-287.",
            "candidates": [
                {"brand": "Shell", "name": "Shell — US-287 Travel Plaza", "location": "Wichita Falls, TX" if is_default else "Return Midpoint", "address": "US-287 Exit 3A, Wichita Falls, TX" if is_default else "Highway Exit 14", "lat": 33.9142, "lng": -98.4981, "detour_miles": 0.2, "grades": {"87": 3.25, "89": 3.79, "93": 4.05}},
                {"brand": "Walmart Gas", "name": "Walmart Gas / Murphy USA — Lawrence Rd", "location": "Wichita Falls, TX" if is_default else "Return Midpoint", "address": "3130 Lawrence Rd, Wichita Falls, TX" if is_default else "West Commerce Blvd", "lat": 33.8965, "lng": -98.5340, "detour_miles": 0.6, "grades": {"87": 2.98, "89": 3.44, "93": 3.74}},
                {"brand": "Exxon", "name": "Exxon — Central Fwy", "location": "Wichita Falls, TX" if is_default else "Return Midpoint", "address": "2601 Central Fwy, Wichita Falls, TX" if is_default else "Central Fwy Exit", "lat": 33.9255, "lng": -98.4902, "detour_miles": 0.3, "grades": {"87": 3.09, "89": 3.57, "93": 3.87}},
            ],
        },
    ]

    hotels = [
        {
            "id": "hotel-el-rey",
            "name": "El Rey Court" if is_default else f"{destination} Boutique Courtyard Inn & Spa",
            "star_rating": 3.5,
            "location": f"Cerrillos Arts Corridor, {destination}",
            "address": "1862 Cerrillos Rd, Santa Fe, NM 87505" if is_default else "",
            "lat": 35.6621,
            "lng": -105.9746,
            "nightly_rate": 188.0,
            "tax_rate": 0.15,
            "official_booking_url": "https://www.elreycourt.com/" if is_default else "",
            "ambiance": "Renovated adobe boutique oasis with desert gardens, kiva fireplaces, craft mezcal lounge, and serene courtyards.",
            "amenities": {
                "three_star_plus": True,
                "heated_pool": "Verified — Year-round heated outdoor saltwater pool + hot tub",
                "dining": "Complimentary continental breakfast + on-site lounge/kitchen",
                "free_breakfast": True,
                "free_parking": "Verified — Free surface parking right outside rooms",
                "free_wifi": "Verified — High-speed free Wi-Fi",
            },
            "best_for": "Best Ambiance & Boutique Character (Near Meow Wolf & Jambo Cafe)",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 1840, "recent_note": "Guests rave about warm adobe style and heated pool"},
                    {"platform": "Hotels.com", "rating": 9.2, "scale": 10, "review_count": 720, "recent_note": "High marks for cleanliness and free parking"},
                    {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 1190, "recent_note": "Consistent praise for cozy vibe and friendly staff"},
                    {"platform": "Booking.com", "rating": 9.0, "scale": 10, "review_count": 510, "recent_note": "Great value vs pricey downtown parking hotels"},
                ],
                "recent_rating_5": 4.65,
                "recent_trend": "improving",
                "pros": ["Heated pool stays warm even in cool evenings", "Zero parking fees", "Stylish adobe ambiance & firepits"],
                "red_flags": ["Rooms near Cerrillos Rd can get slight traffic hum — request a garden courtyard room"],
            },
        },
        {
            "id": "hotel-hyatt-place",
            "name": "Hyatt Place Santa Fe" if is_default else f"Hyatt Place {destination} South",
            "star_rating": 3.5,
            "location": f"Southside / Easy Highway & NM-14 Access, {destination}",
            "address": "4320 Cerrillos Rd, Santa Fe, NM 87507" if is_default else "",
            "lat": 35.6378,
            "lng": -106.0175,
            "nightly_rate": 164.0,
            "tax_rate": 0.15,
            "official_booking_url": "https://www.hyatt.com/hyatt-place/en-US/safzs-hyatt-place-santa-fe" if is_default else "",
            "ambiance": "Bright, spacious modern suites with mountain views, quiet hallways, and airy lobby lounge.",
            "amenities": {
                "three_star_plus": True,
                "heated_pool": "Verified — Heated indoor swimming pool (open year-round)",
                "dining": "Free hot breakfast buffet + on-site Placery restaurant/bar",
                "free_breakfast": True,
                "free_parking": "Verified — Free spacious self-parking lot",
                "free_wifi": "Verified — Free Wi-Fi included",
            },
            "best_for": "Best Value + Guaranteed Indoor Heated Pool + Fastest Turquoise Trail Access",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.5, "scale": 5, "review_count": 1320, "recent_note": "Clean indoor heated pool and hearty free breakfast"},
                    {"platform": "Hotels.com", "rating": 9.0, "scale": 10, "review_count": 640, "recent_note": "Spacious sofa-bed suites and effortless free parking"},
                    {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 580, "recent_note": "Quiet and great for BMW road-trippers"},
                    {"platform": "Booking.com", "rating": 8.9, "scale": 10, "review_count": 430, "recent_note": "Fast check-in and solid Wi-Fi"},
                ],
                "recent_rating_5": 4.52,
                "recent_trend": "stable",
                "pros": ["Indoor heated pool unaffected by wind or cool nights", "Free hot breakfast saves ~$28+/day for 2", "Large easy-access lot for SUVs"],
                "red_flags": ["10-minute drive to historic downtown plaza"],
            },
        },
        {
            "id": "hotel-lodge-sf",
            "name": "Hotel Glorieta (formerly The Lodge at Santa Fe)" if is_default else f"{destination} Hilltop Heritage Lodge",
            "star_rating": 4.0,
            "location": f"Hilltop Scenic Overlook (North Plaza / Hyde Park Side), {destination}",
            "address": "750 N St Francis Dr, Santa Fe, NM 87501" if is_default else "",
            "lat": 35.7042,
            "lng": -105.9482,
            "nightly_rate": 195.0,
            "tax_rate": 0.15,
            "official_booking_url": "https://www.hotelglorietasantafe.com/" if is_default else "",
            "ambiance": "Elevated Pueblo-Revival hilltop retreat with sweeping Sangre de Cristo mountain sunsets and firelit patio.",
            "amenities": {
                "three_star_plus": True,
                "heated_pool": "Verified — Heated outdoor pool & jacuzzi (confirm winter schedule)",
                "dining": "On-site full-service restaurant & bar (breakfast/dinner)",
                "free_breakfast": False,
                "free_parking": "Verified — Complimentary on-site parking included",
                "free_wifi": "Verified — Complimentary Wi-Fi",
            },
            "best_for": "Best Mountain Views, 4-Star Resort Feel & Closest to Plaza / Bandelier / Hyde Park",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.4, "scale": 5, "review_count": 1560, "recent_note": "Incredible sunset views and peaceful hilltop setting"},
                    {"platform": "Hotels.com", "rating": 8.8, "scale": 10, "review_count": 890, "recent_note": "Great ambiance and no parking fees"},
                    {"platform": "TripAdvisor", "rating": 4.3, "scale": 5, "review_count": 1040, "recent_note": "Recent room refreshes praised; restaurant portions generous"},
                ],
                "recent_rating_5": 4.45,
                "recent_trend": "improving",
                "pros": ["4-star hilltop views 5 min from Plaza", "Free parking (rare near downtown)", "On-site restaurant & sunset terrace"],
                "red_flags": ["Breakfast is à la carte rather than free buffet"],
            },
        },
    ]

    restaurants = [
        {
            "name": "El Comal Restaurant" if is_default else f"Casa Birria & Comal ({destination})",
            "cuisine": "Authentic Mexican",
            "cuisine_group": "Mexican",
            "location": f"Cerrillos / Midtown, {destination}",
            "address": "3571 Cerrillos Rd, Santa Fe, NM 87507" if is_default else "",
            "phone": "(505) 471-3224" if is_default else "",
            "official_url": "",
            "accepts_opentable": False,
            "lat": 35.6582,
            "lng": -105.9845,
            "price_tier": "$$",
            "avg_per_person": 22.0,
            "chicken_pick": "Chicken Mole Poblano & Pollo Asado Tacos (house-pressed tortillas)",
            "veg_pick": "Stuffed Chile Relleno, Calabacitas & Nopales Veggie Plate",
            "goat_pick": "Traditional Birria de Chivo (slow-braised goat birria with rich consommé)",
            "ambiance": "Beloved neighborhood Mexican kitchen buzzing with locals, bright murals, and warm service.",
            "user_feedback_summary": "Diners on Google & Yelp repeatedly praise the authentic Jalisco-style birria de chivo, hand-pressed corn tortillas, and generous chile rellenos.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 1920},
                    {"platform": "Yelp", "rating": 4.6, "scale": 5, "review_count": 760},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 310},
                ],
                "recent_rating_5": 4.74,
                "recent_trend": "improving",
                "pros": ["Authentic slow-simmered goat birria & rich consommé", "Hand-pressed tortillas & fresh salsas", "Outstanding value"],
                "red_flags": ["Peak lunch & Friday dinner lines move quickly — arrive 20 min early"],
            },
        },
        {
            "name": "Cleopatra Cafe" if is_default else f"Olive & Cedar Mediterranean Kitchen ({destination})",
            "cuisine": "Mediterranean & Middle Eastern",
            "cuisine_group": "Mediterranean",
            "location": f"Downtown / Cerrillos, {destination}",
            "address": "3482 Zafarano Dr, Santa Fe, NM 87507" if is_default else "",
            "official_url": "https://cleopatrasantafe.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.6894,
            "lng": -105.9522,
            "price_tier": "$$",
            "avg_per_person": 25.0,
            "chicken_pick": "Chargrilled Chicken Shish Tawook & Chicken Shawarma Plate",
            "veg_pick": "Mediterranean Mezze Platter (crispy falafel, creamy hummus, baba ghanoush, dolmas & warm pita)",
            "goat_pick": "Slow-Braised Spiced Goat / Lamb Kafta & Gyro Platter (ask for weekend goat special)",
            "ambiance": "Cozy, aromatic Mediterranean cafe with warm hospitality and sunny patio seating.",
            "user_feedback_summary": "Recent reviewers consistently highlight the silky house hummus, freshly fried herb falafel, juicy grilled chicken kabobs, and generous platter portions.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 1340},
                    {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 620},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 410},
                ],
                "recent_rating_5": 4.64,
                "recent_trend": "stable",
                "pros": ["Crisp falafel & warm house-baked pita", "Tender marinated chicken & spiced meat kabobs", "Easy casual seating"],
                "red_flags": ["Closed Sundays — great for Friday or Saturday lunch/dinner"],
            },
        },
        {
            "name": "Paper Dosa" if is_default else f"Spice & Saffron Kitchen ({destination})",
            "cuisine": "South Indian Contemporary",
            "cuisine_group": "Indian / Asian",
            "location": f"Midtown / Railyard South, {destination}",
            "address": "551 W Cordova Rd, Santa Fe, NM 87505" if is_default else "",
            "phone": "(505) 930-5521" if is_default else "",
            "official_url": "https://paper-dosa.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.6725,
            "lng": -105.9632,
            "price_tier": "$$",
            "avg_per_person": 32.0,
            "chicken_pick": "Chettinad Chicken Curry & Crispy Chicken 65",
            "veg_pick": "Masala Dosa, Paneer Tikka & Dal Tadka (huge dedicated veg menu)",
            "goat_pick": "Slow-Braised Kerala Goat Curry (bone-in tender spice gravy)",
            "ambiance": "Vibrant, modern, warm lighting — one of the highest-rated dining rooms in town (reserve ahead).",
            "user_feedback_summary": "Guests call the Kerala goat curry and crisp paper dosas 'worth driving to Santa Fe for' with polished service and inventive mocktails.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 2150},
                    {"platform": "Yelp", "rating": 4.6, "scale": 5, "review_count": 1120},
                    {"platform": "TripAdvisor", "rating": 4.7, "scale": 5, "review_count": 640},
                ],
                "recent_rating_5": 4.75,
                "recent_trend": "improving",
                "pros": ["Unmatched goat curry & crispy dosas", "Outstanding ambiance and cocktail/mocktail program"],
                "red_flags": ["Popular dinner spot — book 3–5 days ahead"],
            },
        },
        {
            "name": "Jambo Cafe" if is_default else f"Afro-Caribbean Flame Grill ({destination})",
            "cuisine": "African & Caribbean Fusion",
            "cuisine_group": "African / Caribbean",
            "location": f"Cerrillos Corridor, {destination}",
            "address": "2010 Cerrillos Rd, Santa Fe, NM 87505" if is_default else "",
            "official_url": "https://jambocafe.net/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.6615,
            "lng": -105.9788,
            "price_tier": "$$",
            "avg_per_person": 26.0,
            "chicken_pick": "Jerk Chicken & Cinnamon-Spiced Grilled Chicken",
            "veg_pick": "African Peanut Stew (Veg), Plantains & Curried Chickpeas",
            "goat_pick": "Signature Caribbean & East African Goat Stew (melt-in-your-mouth)",
            "ambiance": "Lively, colorful James Beard-recognized neighborhood gem with warm hospitality.",
            "user_feedback_summary": "Over 3,000 Google reviewers rave about the tender slow-cooked goat stew, vibrant jerk chicken, and hearty vegetarian peanut stew.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 3100},
                    {"platform": "Yelp", "rating": 4.7, "scale": 5, "review_count": 1540},
                    {"platform": "TripAdvisor", "rating": 4.8, "scale": 5, "review_count": 980},
                ],
                "recent_rating_5": 4.82,
                "recent_trend": "stable",
                "pros": ["Legendary slow-simmered goat stew", "Generous portions and awesome veg stews"],
                "red_flags": ["Closed Sundays — plan lunch or dinner Mon–Sat"],
            },
        },
        {
            "name": "India Palace" if is_default else f"Royal Tandoor & Biryani House ({destination})",
            "cuisine": "North Indian / Mughlai",
            "cuisine_group": "Indian / Asian",
            "location": f"Near Plaza, {destination}",
            "address": "227 Don Gaspar Ave, Santa Fe, NM 87501" if is_default else "",
            "official_url": "https://www.indiapalacesantafe.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.6852,
            "lng": -105.9395,
            "price_tier": "$$",
            "avg_per_person": 28.0,
            "chicken_pick": "Tandoori Chicken & Butter Chicken",
            "veg_pick": "Saag Paneer, Baingan Bharta & Garlic Naan",
            "goat_pick": "Rogan Josh Goat & Hyderabadi-Style Goat Biryani",
            "ambiance": "Cozy courtyard patio and traditional candlelit dining room.",
            "user_feedback_summary": "Travelers praise the fragrant bone-in goat biryani, smoky tandoori chicken, and leafy downtown patio.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.5, "scale": 5, "review_count": 1480},
                    {"platform": "Yelp", "rating": 4.3, "scale": 5, "review_count": 690},
                    {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 510},
                ],
                "recent_rating_5": 4.55,
                "recent_trend": "stable",
                "pros": ["Tender bone-in goat biryani", "Great patio seating & rich vegetarian curries"],
                "red_flags": ["Dinner service can be slightly slower on Friday nights"],
            },
        },
        {
            "name": "Indian Oven (Amarillo Stopover Lunch)" if is_default else "Highway Midpoint Tandoor & Grill",
            "cuisine": "Indian & Pakistani",
            "cuisine_group": "Indian / Asian",
            "location": "Amarillo, TX (Route Stopover)" if is_default else "Midpoint Stopover",
            "city": "Amarillo, TX" if is_default else "Midpoint Stopover",
            "address": "2406 Paramount Blvd, Amarillo, TX 79109" if is_default else "",
            "official_url": "https://www.indian-oven.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.1905,
            "lng": -101.8685,
            "price_tier": "$$",
            "avg_per_person": 22.0,
            "chicken_pick": "Chicken Tikka Masala & Chicken Biryani",
            "veg_pick": "Chana Masala, Aloo Gobi & Veg Samosas",
            "goat_pick": "Authentic Bone-In Goat Curry (medium or spicy on request)",
            "ambiance": "Clean, welcoming stop right near I-40 — great road-trip lunch recharge.",
            "user_feedback_summary": "Road-trippers consistently rate it the #1 I-40 Amarillo lunch stop for fresh naan and authentic bone-in goat curry.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.5, "scale": 5, "review_count": 860},
                    {"platform": "Yelp", "rating": 4.4, "scale": 5, "review_count": 340},
                    {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 190},
                ],
                "recent_rating_5": 4.50,
                "recent_trend": "stable",
                "pros": ["Easy 5-min off I-40 near Costco/Shell stop", "Freshly cooked goat curry & hot naan"],
                "red_flags": ["Closes between lunch and dinner (2:30–5:00 PM)"],
            },
        },
        {
            "name": "Andiamo!" if is_default else f"Trattoria Bellavista ({destination})",
            "cuisine": "Artisan Italian",
            "cuisine_group": "Italian",
            "location": f"Railyard District, {destination}",
            "address": "322 Garfield St, Santa Fe, NM 87501" if is_default else "",
            "official_url": "https://andiamosantafe.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.6812,
            "lng": -105.9488,
            "price_tier": "$$$",
            "avg_per_person": 36.0,
            "chicken_pick": "Herb-Roasted Free-Range Chicken Piccata with Capers & Polenta",
            "veg_pick": "House-Made Wild Mushroom Ravioli & Roasted Eggplant Parmigiana",
            "goat_pick": "Slow-Braised Tuscan Goat / Lamb Ragù Pappardelle (seasonal special)",
            "seafood_pick": "Saffron Seafood Cioppino with Garlic Crostini",
            "ambiance": "Intimate, lively neighborhood trattoria with candlelit tables and handmade pasta.",
            "user_feedback_summary": "Diners across Google & TripAdvisor rave about the silky handmade pastas, cozy Railyard charm, and attentive servers.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 1240},
                    {"platform": "Yelp", "rating": 4.6, "scale": 5, "review_count": 690},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 580},
                ],
                "recent_rating_5": 4.72,
                "recent_trend": "stable",
                "pros": ["Fresh handmade pasta & vibrant vegetarian options", "Warm, romantic ambiance"],
                "red_flags": ["Book 3–5 days ahead for Fri–Sat dinner"],
            },
        },
        {
            "name": "Thai Cafe & Noodle Treats" if is_default else f"Saffron Lotus Thai & Sushi ({destination})",
            "cuisine": "Thai & Japanese",
            "cuisine_group": "Thai",
            "location": f"Midtown, {destination}",
            "address": "3482 Zafarano Dr Ste A, Santa Fe, NM 87507" if is_default else "",
            "official_url": "https://www.thaicafesantafenm.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.6645,
            "lng": -105.9702,
            "price_tier": "$$",
            "avg_per_person": 24.0,
            "chicken_pick": "Crispy Basil Chicken Pad Kra Pao & Green Curry Chicken",
            "veg_pick": "Tofu Pad See Ew, Panang Vegetable Curry & Fresh Summer Rolls",
            "goat_pick": "Spiced Massaman Curry (ask for braised goat/lamb special)",
            "seafood_pick": "Chili Lime Garlic Shrimp & Salmon Teriyaki Bowl",
            "ambiance": "Relaxed, aromatic kitchen prized by locals for made-to-order spice levels.",
            "user_feedback_summary": "Local regulars praise the authentic Thai heat levels, generous tofu/veg curries, and crisp basil stir-fries.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 980},
                    {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 510},
                    {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 210},
                ],
                "recent_rating_5": 4.62,
                "recent_trend": "improving",
                "pros": ["Customizable spice levels & crisp fresh vegetables", "Great value & quick seating"],
                "red_flags": ["Cozy dining room fills quickly at peak dinner"],
            },
        },
        {
            "name": "Cowgirl BBQ & Grill" if is_default else f"Oak & Ember Smokehouse & Seafood ({destination})",
            "cuisine": "American BBQ & Seafood",
            "cuisine_group": "American / BBQ",
            "location": f"Railyard, {destination}",
            "address": "319 S Guadalupe St, Santa Fe, NM 87501" if is_default else "",
            "official_url": "https://cowgirlsantafe.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 35.6805,
            "lng": -105.9465,
            "price_tier": "$$",
            "avg_per_person": 26.0,
            "chicken_pick": "Hickory-Smoked Half Chicken with Green Chile Honey Glaze",
            "veg_pick": "Smoked Portobello Fajitas, Black Bean Quinoa Burger & Grilled Corn",
            "goat_pick": "Slow-Smoked Cabrito / Brisket & Rib Platter (weekend special)",
            "seafood_pick": "Cedar-Planked Rainbow Trout & Blackened Fish Tacos",
            "ambiance": "Festive indoor/patio smokehouse with live acoustic music and spacious courtyard.",
            "user_feedback_summary": "Reviewers highlight the sunny live-music patio, juicy smoked chicken, and surprisingly strong vegetarian & grilled trout choices.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.5, "scale": 5, "review_count": 4300},
                    {"platform": "Yelp", "rating": 4.3, "scale": 5, "review_count": 1950},
                    {"platform": "TripAdvisor", "rating": 4.4, "scale": 5, "review_count": 1620},
                ],
                "recent_rating_5": 4.52,
                "recent_trend": "stable",
                "pros": ["Fun outdoor courtyard with live music", "Huge menu covering BBQ, seafood & vegetarian"],
                "red_flags": ["Lively patio gets loud on Friday nights"],
            },
        },
    ]

    restaurants = _select_demo_restaurants(
        restaurants,
        cuisines or ["Mexican", "Mediterranean", "Indian / Asian", "African / Caribbean"],
        destination,
        35.6870,
        -105.9378,
    )

    spot_reviews = [
        {"name": route["spots_to_visit"][0]["name"], "platforms": [{"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 14800}, {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 3900}, {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 1750}], "recent_rating_5": 4.65, "recent_trend": "stable", "pros": ["Unforgettable immersive art for all ages"], "red_flags": ["Gets crowded midday — book 10 AM opening slot"]},
        {"name": route["spots_to_visit"][1]["name"], "platforms": [{"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 4200}, {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 3100}], "recent_rating_5": 4.72, "recent_trend": "stable", "pros": ["Free to stroll, gorgeous adobe galleries & courtyards"], "red_flags": ["Many galleries close around 5 PM"]},
        {"name": route["spots_to_visit"][2]["name"], "platforms": [{"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 6900}, {"platform": "TripAdvisor", "rating": 4.8, "scale": 5, "review_count": 2800}, {"platform": "AllTrails", "rating": 4.8, "scale": 5, "review_count": 1950}], "recent_rating_5": 4.85, "recent_trend": "improving", "pros": ["Jaw-dropping cliff dwellings and easy paved main loop"], "red_flags": ["Shuttle required in peak summer midday — arrive before 9:30 AM"]},
        {"name": route["spots_to_visit"][3]["name"], "platforms": [{"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 11200}, {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 4200}], "recent_rating_5": 4.58, "recent_trend": "stable", "pros": ["Lively historic heart with native jewelry artisans"], "red_flags": ["Downtown street parking fills fast — use morning arrival"]},
        {"name": route["spots_to_visit"][4]["name"], "platforms": [{"platform": "Google", "rating": 4.5, "scale": 5, "review_count": 5100}, {"platform": "TripAdvisor", "rating": 4.4, "scale": 5, "review_count": 2400}], "recent_rating_5": 4.52, "recent_trend": "stable", "pros": ["Crisp curated collection & vibrant Saturday Railyard market"], "red_flags": ["Reserve museum tickets online to skip queue"]},
        {"name": route["spots_to_visit"][5]["name"], "platforms": [{"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 2300}, {"platform": "AllTrails", "rating": 4.7, "scale": 5, "review_count": 1100}], "recent_rating_5": 4.75, "recent_trend": "stable", "pros": ["Spectacular BMW X3 mountain curves and sunset overlook"], "red_flags": ["Drops 15°F cooler at summit — bring a jacket"]},
        {"name": route["spots_to_visit"][6]["name"], "platforms": [{"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 9400}, {"platform": "TripAdvisor", "rating": 4.7, "scale": 5, "review_count": 2650}], "recent_rating_5": 4.80, "recent_trend": "stable", "pros": ["Stunning red-rock canyon right along the road trip midpoint"], "red_flags": ["Reserve Texas State Parks day pass online on weekends"]},
        {"name": route["spots_to_visit"][7]["name"], "platforms": [{"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 3100}, {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 1450}], "recent_rating_5": 4.74, "recent_trend": "improving", "pros": ["Colorful historic mining town galleries & scenic desert mountain curves"], "red_flags": ["Small shops close early on Tuesdays/Wednesdays"]},
    ]

    itinerary_days = [
        {
            "day": 1,
            "title": f"Outbound Drive: {origin} → {destination} (via Amarillo Fuel & Lunch)",
            "weather": "79°F Sunny plains → 48°F Crisp evening",
            "blocks": [
                {"time": "7:00 AM", "activity": f"Depart {origin} in {vehicle_name} on full tank (89+ octane).", "tag": "Route"},
                {"time": "9:15 AM", "activity": "25-min coffee & stretch break in Wichita Falls (140 mi).", "tag": "Stopover"},
                {"time": "12:30 PM", "activity": "Amarillo Fuel Stop (Costco 93 @ $3.45/gal — >$0.20 price-override beat Shell!) + Goat/Chicken/Veg lunch at Indian Oven.", "tag": "Fuel + Dining"},
                {"time": "2:00 PM", "activity": "Optional 45-min scenic rim overlook detour at Palo Duro Canyon (4.8★).", "tag": "Scenic Spot"},
                {"time": "5:15 PM (MT)", "activity": f"Arrive {destination}, check in at El Rey Court (free parking!), and unwind in the heated swimming pool.", "tag": "Hotel"},
                {"time": "7:30 PM", "activity": "Welcome dinner at India Palace (Rogan Josh Goat, Tandoori Chicken & Saag Paneer).", "tag": "Dining"},
            ],
        },
        {
            "day": 2,
            "title": "Cliff Dwellings, Immersive Art & Award-Winning Goat Stew",
            "weather": "74°F Bright sunshine, low 45°F",
            "blocks": [
                {"time": "8:00 AM", "activity": "Complimentary hotel breakfast & coffee.", "tag": "Hotel"},
                {"time": "9:00 AM", "activity": "Morning drive to Bandelier National Monument (4.8★) — hike Main Loop cliff dwellings before midday sun.", "tag": "Spot"},
                {"time": "1:15 PM", "activity": "Lunch at Jambo Cafe (4.8★) — must-try Goat Stew, Jerk Chicken & African Peanut Veg Stew.", "tag": "Dining"},
                {"time": "3:00 PM", "activity": "Timed entry at Meow Wolf House of Eternal Return (4.7★) — beat outdoor afternoon breeze indoors.", "tag": "Spot"},
                {"time": "6:30 PM", "activity": "Relax by the heated pool & courtyard firepit, then light mezcal lounge bites.", "tag": "Relax"},
            ],
        },
        {
            "day": 3,
            "title": "Canyon Road Galleries, Historic Plaza & Alpine Sunset Drive",
            "weather": "75°F Clear skies, low 46°F",
            "blocks": [
                {"time": "8:30 AM", "activity": "Free hotel breakfast + unhurried morning.", "tag": "Hotel"},
                {"time": "10:00 AM", "activity": "Explore Santa Fe Plaza, Loretto Chapel & Georgia O'Keeffe Museum (4.5★–4.6★).", "tag": "Spot"},
                {"time": "1:30 PM", "activity": "Stroll Canyon Road Arts District (4.7★) with local espresso & artisan galleries.", "tag": "Spot"},
                {"time": "4:45 PM", "activity": f"Scenic {vehicle_name} drive up Hyde Memorial State Park / Ski Basin Overlook (4.7★) for golden-hour views.", "tag": "Scenic Drive"},
                {"time": "7:30 PM", "activity": "Signature farewell dinner at Paper Dosa (4.7★) — Kerala Goat Curry, Chettinad Chicken & Crispy Masala Dosa.", "tag": "Dining"},
            ],
        },
        {
            "day": 4,
            "title": f"Top-Off Fuel & Return Drive: {destination} → {origin}",
            "weather": "73°F → 83°F Clear highway travel",
            "blocks": [
                {"time": "8:00 AM", "activity": "Final heated-pool soak or breakfast, check out, and top off fuel (Shell 91 Top Tier within $0.20 of Sam's Club!).", "tag": "Fuel"},
                {"time": "10:30 AM", "activity": "Quick Route 66 neon photo stop & coffee at Santa Rosa Blue Hole.", "tag": "Stopover"},
                {"time": "2:45 PM (CT)", "activity": "Midpoint refuel (Walmart Gas 89 @ $3.44/gal — >$0.20 price override saved $0.35/gal vs Shell!) + lunch stretch.", "tag": "Fuel"},
                {"time": "7:00 PM", "activity": f"Arrive home in {origin} safely.", "tag": "Arrival"},
            ],
        },
    ]

    return {
        "route": route,
        "weather": weather,
        "fuel_stops_raw": fuel_stops_raw,
        "hotels": hotels,
        "restaurants": restaurants,
        "spot_reviews": spot_reviews,
        "itinerary_days": itinerary_days,
        "flight_benchmark_per_person": 385.0,
    }


def _flight_demo(
    origin: str,
    destination: str,
    requested_days: int,
    start_date: str,
    vehicle_name: str = "BMW X3",
    cuisines: List[str] = None,
    dietary_options: List[str] = None,
) -> Dict[str, Any]:
    is_default = ("austin" in origin.lower() and "seattle" in destination.lower())
    flight_hours = 4.3 if is_default else 3.5

    route = {
        "mode": "flight",
        "origin": origin,
        "destination": destination,
        "origin_coords": {"lat": 30.1975, "lng": -97.6664},
        "destination_coords": {"lat": 47.6062, "lng": -122.3321},
        "primary_corridor": (
            "Nonstop AUS → SEA (Alaska Airlines / Delta, ~4h 15m; Rental SUV from SEA-TAC)"
            if is_default
            else f"Direct / 1-Stop Commercial Flight ({origin} → {destination})"
        ),
        "alternative_route": (
            "Scenic Puget Sound Ferry + Snoqualmie Falls + Cascade Overlook Loop"
            if is_default
            else "Scenic Coastal & Mountain Regional Loop"
        ),
        "one_way_miles": 1770.0 if is_default else 1250.0,
        "one_way_drive_hours": 0.0,
        "one_way_flight_hours": flight_hours,
        "round_trip_flight_per_person": 345.0 if is_default else 360.0,
        "time_zone_note": "Pacific Time (-2 hrs gained westbound)" if is_default else "Account for airport boarding + time zone shift",
        "tolls_round_trip_estimate": 15.0,
        "route_options": [
            {
                "id": "fastest",
                "name": "City Highlights + Waterfront Loop",
                "badge": "Compact · Low Driving",
                "corridor": "SEA-TAC → Bellevue Base → Downtown Seattle Waterfront & Queen Anne",
                "one_way_miles": 1770.0 if is_default else 1250.0,
                "local_loop_miles": 95.0,
                "one_way_drive_hours": 0.0,
                "scenic_score": 4.2,
                "description": "Minimal local driving focusing on Pike Place, Chihuly/Space Needle, Kerry Park, and Museum of Flight.",
                "waypoints": [
                    [47.4502, -122.3088], # SEA-TAC
                    [47.5782, -122.1319], # Embassy Suites Bellevue
                    [47.6097, -122.3422], # Pike Place
                    [47.6205, -122.3493], # Space Needle / Chihuly
                    [47.6295, -122.3599], # Kerry Park
                ],
                "highlight_spots": ["Pike Place Market & Waterfront", "Chihuly Garden and Glass + Space Needle", "Kerry Park Sunset Viewpoint"],
            },
            {
                "id": "scenic",
                "name": "Scenic Waterfalls, Ferry & Evergreen Loop",
                "badge": "Most Scenic · +75 local mi",
                "corridor": "SEA-TAC → Snoqualmie Falls → Bainbridge Scenic Ferry → Alki / Kerry Park",
                "one_way_miles": 1770.0 if is_default else 1250.0,
                "local_loop_miles": 175.0,
                "one_way_drive_hours": 0.0,
                "scenic_score": 4.9,
                "description": "Combines misty Snoqualmie Falls cedar trails, Puget Sound ferry crossing to Bainbridge Island, and waterfront skyline viewpoints.",
                "waypoints": [
                    [47.4502, -122.3088], # SEA-TAC
                    [47.5782, -122.1319], # Bellevue
                    [47.5417, -121.8377], # Snoqualmie Falls
                    [47.6026, -122.3385], # Colman Dock Ferry
                    [47.6231, -122.5108], # Bainbridge Island
                    [47.6295, -122.3599], # Kerry Park
                ],
                "highlight_spots": ["Snoqualmie Falls & Salish Overlook", "Bainbridge Island Scenic Ferry", "Kerry Park Sunset Viewpoint", "Mt. Rainier Sunrise / Paradise Foothills Scenic Detour"],
            },
        ],
        "stopovers": [
            {"order": 1, "city": f"{origin} Airport Departure", "lat": 30.1975, "lng": -97.6664, "cumulative_miles": 0, "cumulative_hours": 0.0, "stop_type": "Flight Departure", "dwell_minutes": 90, "why": "Arrive 90 min pre-boarding; morning flights have highest on-time reliability."},
            {"order": 2, "city": "SEA-TAC Airport → Bellevue Hub" if is_default else f"{destination} Airport Arrival Hub", "lat": 47.4502, "lng": -122.3088, "cumulative_miles": 1770 if is_default else 1250, "cumulative_hours": flight_hours, "stop_type": "Arrival & Rental Pickup", "dwell_minutes": 45, "why": "Pick up rental car (free hotel parking in Bellevue/SeaTac saves $55/night vs downtown garages!)."},
            {"order": 3, "city": "Snoqualmie Falls Scenic Excursion" if is_default else f"{destination} Scenic Half-Day Loop", "lat": 47.5417, "lng": -121.8377, "cumulative_miles": 32, "cumulative_hours": 0.7, "stop_type": "Scenic Day-Trip Stop", "dwell_minutes": 120, "why": "268-foot waterfall overlook + misty cedar trail just 30 min east of Bellevue."},
        ],
        "spots_to_visit": [
            {"id": "spot-pike", "name": "Pike Place Market & Waterfront" if is_default else f"{destination} Iconic Waterfront Market", "area": f"Downtown {destination}", "address": "85 Pike St, Seattle, WA 98101" if is_default else "", "lat": 47.6097, "lng": -122.3422, "category": "Market & Culture", "is_scenic": False, "default_selected": True, "estimated_hours": 2.5, "ticket_estimate": 0.0, "best_time": "Morning (before 10:30 AM)", "hours": "Daily 9:00 AM – 6:00 PM", "closed_days": [], "timed_entry_required": False, "booking_note": "Free entry; food walking tours can be booked online.", "official_booking_url": "https://www.pikeplacemarket.org/" if is_default else "", "why": "Iconic artisan stalls, flower bouquets, and Elliott Bay views."},
            {"id": "spot-chihuly", "name": "Chihuly Garden and Glass + Space Needle" if is_default else f"{destination} Signature Skyline Observatory", "area": f"Seattle Center, {destination}", "address": "305 Harrison St, Seattle, WA 98109" if is_default else "", "lat": 47.6205, "lng": -122.3493, "category": "Art & Views", "is_scenic": True, "default_selected": True, "estimated_hours": 2.5, "ticket_estimate": 59.0, "best_time": "Afternoon", "hours": "Daily 9:00 AM – 8:00 PM", "closed_days": [], "timed_entry_required": True, "booking_note": "Combo timed tickets save ~$12 and guarantee sunset/afternoon slots.", "official_booking_url": "https://www.chihulygardenandglass.com/" if is_default else "", "why": "Breathtaking blown-glass conservatory next to 360° skyline views."},
            {"id": "spot-snoqualmie", "name": "Snoqualmie Falls & Salish Overlook" if is_default else f"{destination} Waterfall & Nature Trail", "area": "35 min East" if is_default else "Day Trip", "city": "Snoqualmie, WA" if is_default else destination, "address": "6501 Railroad Ave SE, Snoqualmie, WA 98065" if is_default else "", "lat": 47.5417, "lng": -121.8377, "category": "Nature & Scenic", "is_scenic": True, "default_selected": True, "estimated_hours": 2.5, "ticket_estimate": 0.0, "best_time": "Morning", "hours": "Daily Dawn to Dusk", "closed_days": [], "timed_entry_required": False, "booking_note": "Free park access; free parking lot fills by 11 AM on sunny weekends.", "official_booking_url": "https://www.snoqualmiefalls.com/" if is_default else "", "why": "Dramatic 268-ft cascade with lush Pacific Northwest evergreen trails."},
            {"id": "spot-bainbridge", "name": "Bainbridge Island Scenic Ferry" if is_default else f"{destination} Scenic Bay Cruise", "area": "Puget Sound" if is_default else "Harbor", "address": "801 Alaskan Way, Seattle, WA 98104" if is_default else "", "lat": 47.6231, "lng": -122.5108, "category": "Scenic Ferry", "is_scenic": True, "default_selected": True, "estimated_hours": 3.0, "ticket_estimate": 11.0, "best_time": "Midday / Golden Hour", "hours": "Sailings every ~50 min from 5:30 AM – 11:30 PM", "closed_days": [], "timed_entry_required": False, "booking_note": "Walk-on passenger tickets (~$11 round trip; free westbound return) — buy online or at Colman Dock terminal.", "official_booking_url": "https://wsdot.com/ferries/schedule/scheduledetails.aspx?route=sea-bi" if is_default else "", "secondary_official_url": "https://wsdot.wa.gov/travel/washington-state-ferries/schedules" if is_default else "", "secondary_official_label": "WSDOT Ferries Schedules", "why": "Best skyline photo vantage point in the region — walk on or drive aboard."},
            {"id": "spot-kerry", "name": "Kerry Park Sunset Viewpoint" if is_default else f"{destination} Sunset Overlook", "area": "Queen Anne" if is_default else "Hillside", "address": "211 W Highland Dr, Seattle, WA 98119" if is_default else "", "lat": 47.6295, "lng": -122.3599, "category": "Scenic Viewpoint", "is_scenic": True, "default_selected": True, "estimated_hours": 1.0, "ticket_estimate": 0.0, "best_time": "Sunset", "hours": "Daily 6:00 AM – 10:00 PM", "closed_days": [], "timed_entry_required": False, "booking_note": "Free public overlook; arrive 25 min before sunset for prime views.", "official_booking_url": "https://www.seattle.gov/parks/find/parks/kerry-park" if is_default else "", "why": "Postcard skyline & Mt. Rainier panorama at golden hour."},
            {"id": "spot-flight-museum", "name": "Museum of Flight" if is_default else f"{destination} Premier Science & Heritage Museum", "area": f"South {destination} (near Airport)", "address": "9404 E Marginal Way S, Seattle, WA 98108" if is_default else "", "lat": 47.5180, "lng": -122.2967, "category": "Museum (Indoor)", "is_scenic": False, "default_selected": True, "estimated_hours": 2.5, "ticket_estimate": 26.0, "best_time": "Afternoon (rain-proof)", "hours": "Daily 10:00 AM – 5:00 PM", "closed_days": [], "timed_entry_required": False, "booking_note": "Online tickets skip admission desk queues; free on-site parking.", "official_booking_url": "https://www.museumofflight.org/" if is_default else "", "why": "World-class indoor rain-proof backup with Concorde & Apollo exhibits."},
            {"id": "spot-rainier", "name": "Mt. Rainier Sunrise / Paradise Foothills Scenic Detour" if is_default else f"{destination} Alpine National Park Detour", "area": "90 min SE", "city": "Ashford, WA" if is_default else destination, "address": "Mount Rainier National Park, WA" if is_default else "", "lat": 46.7865, "lng": -121.7353, "category": "Scenic National Park", "is_scenic": True, "default_selected": False, "estimated_hours": 5.0, "ticket_estimate": 30.0, "best_time": "Full-Day Scenic Excursion", "hours": "Open 24/7 (Paradise road weather-dependent; Sunrise seasonal Jul–Sep)", "closed_days": [], "timed_entry_required": False, "booking_note": "$30/vehicle entrance pass valid 7 days; check NPS road conditions & Recreation.gov for permits/camping.", "official_booking_url": "https://www.nps.gov/mora/index.htm" if is_default else "", "secondary_official_url": "https://www.recreation.gov/camping/gateways/2835" if is_default else "", "secondary_official_label": "Recreation.gov Passes & Permits", "why": "Glacier-capped volcanic majesty, alpine meadows, and dramatic mountain roads."},
        ],
    }

    weather = {
        "forecast_basis": f"Seasonal Climate Normals (around {start_date})",
        "route_segments": [
            {"location": f"{origin} (Origin Airport)", "high_f": 85, "low_f": 65, "conditions": "Warm & mostly sunny", "precip_pct": 15, "impact": "Low departure delay risk."},
            {"location": f"{destination} (Arrival & Metro)", "high_f": 66, "low_f": 49, "conditions": "Mild marine layer clearing to afternoon sun", "precip_pct": 35, "impact": "Light drizzle possible mornings; keep indoor museum flexible."},
            {"location": "Snoqualmie Foothills" if is_default else "Scenic Day-Trip Corridor", "high_f": 61, "low_f": 45, "conditions": "Misty evergreen cool air", "precip_pct": 45, "impact": "Waterproof shell recommended for waterfall spray."},
        ],
        "daily_outlook": [
            {"day": f"Day {i + 1}", "high_f": 65 + (i % 3), "low_f": 48 + (i % 2), "conditions": "Morning mist, sunny afternoon" if i % 2 == 0 else "Partly cloudy, light shower chance", "best_window": "11:00 AM – 6:30 PM"}
            for i in range(max(requested_days, 4))
        ],
        "hazards": [
            "Marine fog can briefly delay early morning arrivals; build a 45-min check-in buffer.",
            "Light mist common — pack a compact rain shell and water-resistant walking shoes.",
        ],
        "packing_tips": [
            "Packable waterproof rain jacket & light sweater",
            "Swimwear for the indoor heated hotel pool",
            "Comfortable waterproof walking sneakers",
        ],
    }

    fuel_stops_raw = [
        {
            "stop_name": f"Destination Rental Top-Off ({destination} Eastside / Airport Corridor)",
            "mile_marker": 160,
            "lat": 47.4605,
            "lng": -122.2530,
            "hours_note": "Costco Tukwila open 6:00 AM – 9:30 PM; Shell open 24/7 near SEA.",
            "candidates": [
                {"brand": "Costco", "name": "Costco Gas — Tukwila (Near SEA Airport)", "location": destination, "address": "400 Costco Dr, Tukwila, WA" if is_default else f"Airport Corridor, {destination}", "lat": 47.4605, "lng": -122.2530, "detour_miles": 1.4, "grades": {"87": 3.89, "92": 4.29}},
                {"brand": "Shell", "name": "Shell — International Blvd (Airport Return)", "location": destination, "address": "17600 International Blvd, SeaTac, WA" if is_default else f"Airport Blvd, {destination}", "lat": 47.4445, "lng": -122.2962, "detour_miles": 0.4, "grades": {"87": 4.29, "89": 4.59, "92": 4.79}},
                {"brand": "Walmart Gas", "name": "Walmart / Murphy — Renton", "location": destination, "address": "743 Rainier Ave S, Renton, WA" if is_default else f"South Way, {destination}", "lat": 47.4728, "lng": -122.2185, "detour_miles": 2.1, "grades": {"87": 3.99, "89": 4.35, "92": 4.59}},
                {"brand": "Exxon", "name": "Exxon — Bellevue Way", "location": destination, "address": "10400 NE 8th St, Bellevue, WA" if is_default else f"Midtown, {destination}", "lat": 47.6175, "lng": -122.2010, "detour_miles": 0.7, "grades": {"87": 4.19, "89": 4.49, "92": 4.75}},
            ],
        }
    ]

    hotels = [
        {
            "id": "hotel-embassy-bellevue",
            "name": "Embassy Suites by Hilton Seattle-Bellevue" if is_default else f"Embassy Suites {destination} Eastside",
            "star_rating": 3.5,
            "location": f"Bellevue / 15 min from Downtown {destination}",
            "address": "3225 158th Ave SE, Bellevue, WA 98008" if is_default else "",
            "lat": 47.5782,
            "lng": -122.1319,
            "nightly_rate": 192.0,
            "tax_rate": 0.156,
            "official_booking_url": "https://www.hilton.com/en/hotels/seables-embassy-suites-seattle-bellevue/" if is_default else "",
            "ambiance": "Lush sky-lit atrium with koi/water features, spacious 2-room suites, and welcoming evening reception.",
            "amenities": {
                "three_star_plus": True,
                "heated_pool": "Verified — Heated indoor swimming pool + whirlpool",
                "dining": "Free made-to-order hot breakfast + on-site Cascades Grille restaurant",
                "free_breakfast": True,
                "free_parking": "Verified — Complimentary self-parking (saves $50+/night vs downtown!)",
                "free_wifi": "Verified — Free Wi-Fi in suites & atrium",
            },
            "best_for": "Best Value + Closest to Snoqualmie Falls & Kanishka Goat Biryani",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.4, "scale": 5, "review_count": 2980},
                    {"platform": "Hotels.com", "rating": 8.8, "scale": 10, "review_count": 1150},
                    {"platform": "TripAdvisor", "rating": 4.4, "scale": 5, "review_count": 1410},
                    {"platform": "Booking.com", "rating": 8.7, "scale": 10, "review_count": 690},
                ],
                "recent_rating_5": 4.48,
                "recent_trend": "improving",
                "pros": ["Cooked-to-order omelets & complimentary evening drinks", "Warm indoor heated pool", "Spacious suites + free parking"],
                "red_flags": ["15–20 min drive across I-90 bridge to downtown Seattle"],
            },
        },
        {
            "id": "hotel-cedarbrook",
            "name": "Cedarbrook Lodge" if is_default else f"{destination} Garden Sanctuary Lodge",
            "star_rating": 4.0,
            "location": f"18-Acre Natural Oasis near SEA Airport & Museum of Flight, {destination}",
            "address": "18525 36th Ave S, SeaTac, WA 98188" if is_default else "",
            "lat": 47.4368,
            "lng": -122.2836,
            "nightly_rate": 238.0,
            "tax_rate": 0.156,
            "official_booking_url": "https://www.cedarbrooklodge.com/" if is_default else "",
            "ambiance": "Award-winning Pacific Northwest timber-and-stone sanctuary surrounded by wetlands, firepits, and spa calm.",
            "amenities": {
                "three_star_plus": True,
                "heated_pool": "Verified — Heated outdoor spa tub & serenity grounds (confirm pool seasonal temp)",
                "dining": "Acclaimed on-site Copperleaf Restaurant + complimentary snack lounges",
                "free_breakfast": False,
                "free_parking": "Verified — Free parking + free airport shuttle",
                "free_wifi": "Verified — High-speed free Wi-Fi",
            },
            "best_for": "Best 4-Star Sanctuary Ambiance (Closest to Airport, Museum of Flight & Mt. Rainier)",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 2410},
                    {"platform": "Hotels.com", "rating": 9.4, "scale": 10, "review_count": 980},
                    {"platform": "TripAdvisor", "rating": 4.7, "scale": 5, "review_count": 1820},
                ],
                "recent_rating_5": 4.72,
                "recent_trend": "stable",
                "pros": ["Unbelievable resort ambiance minutes from airport", "Free parking & shuttle", "Phenomenal farm-to-table on-site restaurant"],
                "red_flags": ["Higher nightly rate; hot tub/spa focus rather than large lap pool"],
            },
        },
    ]

    restaurants = [
        {
            "name": "Fogón Cocina Mexicana" if is_default else f"Fogón Artisan Mexican ({destination})",
            "cuisine": "Authentic Mexican",
            "cuisine_group": "Mexican",
            "location": f"Capitol Hill, {destination}",
            "address": "600 E Pine St, Seattle, WA 98122" if is_default else "",
            "official_url": "https://www.fogonseattle.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 47.6152,
            "lng": -122.3248,
            "price_tier": "$$",
            "avg_per_person": 27.0,
            "chicken_pick": "Pollo a la Crema & Mesquite-Grilled Chicken Fajitas",
            "veg_pick": "Roasted Poblano Chile Relleno & Vegetarian Enchiladas Verdes",
            "goat_pick": "Slow-Braised Birria de Chivo / Jalisco Goat Birria Tacos with Consommé",
            "ambiance": "High-energy, colorful dining room famous across Seattle for warm handmade tortillas and welcoming hospitality.",
            "user_feedback_summary": "Over 3,900 Google diners rave about the warm complimentary fresh-pressed tortillas, rich birria consommé, and vibrant vegetarian chile rellenos.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 3950},
                    {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 2610},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 520},
                ],
                "recent_rating_5": 4.66,
                "recent_trend": "stable",
                "pros": ["Fresh handmade tortillas & complimentary chips/salsa", "Incredible birria & pollo a la crema", "Fast, festive service"],
                "red_flags": ["Very popular on Fri/Sat evenings — go before 6 PM or join waitlist"],
            },
        },
        {
            "name": "Cafe Munir" if is_default else f"Cedar & Saffron Mediterranean ({destination})",
            "cuisine": "Lebanese & Mediterranean",
            "cuisine_group": "Mediterranean",
            "location": f"Ballard, {destination}",
            "address": "2408 NW 80th St, Seattle, WA 98117" if is_default else "",
            "yelp_url": "https://www.yelp.com/biz/cafe-munir-seattle" if is_default else "",
            "accepts_opentable": False,
            "lat": 47.6762,
            "lng": -122.3871,
            "price_tier": "$$$",
            "avg_per_person": 34.0,
            "chicken_pick": "Charcoal-Grilled Chicken Shish Tawook with Garlic Toum",
            "veg_pick": "Grand Vegetarian Mezze (crispy falafel, muhammara, smoky baba ghanoush, warm flatbread & mujadara)",
            "goat_pick": "Spiced Braised Goat / Lamb Kibbeh & Hand-Minced Kafta Skewers",
            "ambiance": "Intimate, candlelit Ballard dining room celebrated as Seattle's premier Levantine Mediterranean destination.",
            "user_feedback_summary": "Reviewers across Google, Yelp, and Reddit call the muhammara, fluffy garlic toum, charcoal-grilled chicken tawook, and tender braised meats unforgettable.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 1180},
                    {"platform": "Yelp", "rating": 4.6, "scale": 5, "review_count": 790},
                    {"platform": "TripAdvisor", "rating": 4.7, "scale": 5, "review_count": 265},
                ],
                "recent_rating_5": 4.75,
                "recent_trend": "improving",
                "pros": ["Best Lebanese mezze & garlic toum in the Pacific Northwest", "Intimate date-night ambiance", "Superb veg + grilled meat balance"],
                "red_flags": ["Dinner-only Wed–Sun — reserve a table ahead of time"],
            },
        },
        {
            "name": "Kanishka Cuisine of India (Redmond/Bellevue)" if is_default else f"Deccan Spice & Grill ({destination})",
            "cuisine": "Hyderabadi & Pan-Indian",
            "cuisine_group": "Indian / Asian",
            "location": f"Eastside, {destination}",
            "city": "Redmond, WA" if is_default else destination,
            "address": "16651 Redmond Way, Redmond, WA 98052" if is_default else "",
            "official_url": "https://www.kanishkacuisine.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 47.6695,
            "lng": -122.1190,
            "price_tier": "$$",
            "avg_per_person": 30.0,
            "chicken_pick": "Vijayawada Chicken Biryani & Chicken 65",
            "veg_pick": "Paneer Butter Masala, Gutti Vankaya & Veg Dum Biryani",
            "goat_pick": "Hyderabadi Goat Dum Biryani & Spicy Goat Sukka",
            "ambiance": "Polished, lively modern dining room beloved by locals for authentic spice depth.",
            "user_feedback_summary": "Over 4,600 reviewers highlight the aromatic Hyderabadi goat dum biryani and huge vegetarian menu.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.5, "scale": 5, "review_count": 4600},
                    {"platform": "Yelp", "rating": 4.4, "scale": 5, "review_count": 1820},
                    {"platform": "TripAdvisor", "rating": 4.5, "scale": 5, "review_count": 410},
                ],
                "recent_rating_5": 4.56,
                "recent_trend": "stable",
                "pros": ["Arguably the best goat biryani in the metro area", "Huge vegetarian selection"],
                "red_flags": ["Weekend waits — join waitlist online 30 min prior"],
            },
        },
        {
            "name": "Jebena Cafe" if is_default else f"Addis Heritage Kitchen ({destination})",
            "cuisine": "Ethiopian",
            "cuisine_group": "African / Caribbean",
            "location": f"North {destination}",
            "address": "15105 15th Ave NE, Shoreline, WA 98155" if is_default else "",
            "official_url": "https://jebenacafe.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 47.7082,
            "lng": -122.3135,
            "price_tier": "$$",
            "avg_per_person": 25.0,
            "chicken_pick": "Doro Wat (slow-simmered berbere chicken)",
            "veg_pick": "7-Dish Vegetarian Injera Combo (misir wat, gomen, shiro)",
            "goat_pick": "Yebeg Tibs (sizzling spiced sautéed goat with rosemary & onions)",
            "ambiance": "Warm, intimate family-run gem with traditional coffee ceremony.",
            "user_feedback_summary": "Diners give near-perfect marks for the sizzling goat tibs, comforting vegetarian injera sampler, and heartfelt family hospitality.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 1350},
                    {"platform": "Yelp", "rating": 4.7, "scale": 5, "review_count": 780},
                    {"platform": "TripAdvisor", "rating": 4.8, "scale": 5, "review_count": 210},
                ],
                "recent_rating_5": 4.80,
                "recent_trend": "improving",
                "pros": ["Incredible goat tibs & vegetarian platter for sharing", "Warm personal hospitality"],
                "red_flags": ["Cozy dining room — reserve for dinner"],
            },
        },
        {
            "name": "Kathmandu MoMoCha" if is_default else f"Himalayan Peak Kitchen ({destination})",
            "cuisine": "Nepali & Himalayan",
            "cuisine_group": "Indian / Asian",
            "location": f"Central {destination}",
            "official_url": "https://www.kathmandumomocha.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 47.6148,
            "lng": -122.3208,
            "price_tier": "$$",
            "avg_per_person": 24.0,
            "chicken_pick": "Jhol Chicken Momos & Himalayan Chicken Sekuwa",
            "veg_pick": "Paneer Chili, Aloo Tama & Veg Thali",
            "goat_pick": "Khasi Ko Masu (traditional slow-cooked Nepali bone-in goat curry)",
            "ambiance": "Casual, cozy, fragrant spice-forward atmosphere.",
            "user_feedback_summary": "Local fans praise the authentic bone-in Nepali khasi goat curry and handmade steamed/jhol momos.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 1120},
                    {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 590},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 175},
                ],
                "recent_rating_5": 4.65,
                "recent_trend": "stable",
                "pros": ["Authentic bone-in goat curry & handmade dumplings", "Great spice balance"],
                "red_flags": ["Limited street parking — easy evening lot"],
            },
        },
        {
            "name": "Tavolàta Belltown" if is_default else f"Osteria Corso ({destination})",
            "cuisine": "Handmade Italian",
            "cuisine_group": "Italian",
            "location": f"Belltown, {destination}",
            "address": "2323 2nd Ave, Seattle, WA 98121" if is_default else "",
            "official_url": "https://tavolata.com/locations/belltown" if is_default else "",
            "accepts_opentable": False,
            "lat": 47.6142,
            "lng": -122.3468,
            "price_tier": "$$$",
            "avg_per_person": 38.0,
            "chicken_pick": "Wood-Fired Herb Chicken with Lemon Jus & Polenta",
            "veg_pick": "Fresh Burrata, Rigatoni Pomodoro & Truffle Mushroom Tagliatelle",
            "goat_pick": "Braised Tuscan Goat / Lamb Ragù Rigatoni",
            "seafood_pick": "Dungeness Crab & Manila Clam Linguine",
            "ambiance": "Sleek industrial-warm Italian kitchen famed for fresh extruded pasta made daily.",
            "user_feedback_summary": "Diners rave about the handmade pasta texture, lively communal tables, and attentive hospitality.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 2180},
                    {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 1410},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 590},
                ],
                "recent_rating_5": 4.64,
                "recent_trend": "stable",
                "pros": ["Fresh handmade pasta & Pacific Northwest seafood pasta", "Great happy hour value"],
                "red_flags": ["Book dinner reservations 4–7 days in advance"],
            },
        },
        {
            "name": "Pestle Rock Isan Thai" if is_default else f"Lotus Flame Thai & Japanese ({destination})",
            "cuisine": "Northern Thai & Japanese",
            "cuisine_group": "Thai",
            "location": f"Ballard, {destination}",
            "address": "2305 NW Market St, Seattle, WA 98107" if is_default else "",
            "official_url": "https://pestlerock.com/" if is_default else "",
            "accepts_opentable": False,
            "lat": 47.6660,
            "lng": -122.3845,
            "price_tier": "$$",
            "avg_per_person": 28.0,
            "chicken_pick": "Charcoal-Grilled Kai Yang Chicken & Crispy Spicy Chicken Larb",
            "veg_pick": "Wok-Charred Mushroom Pad Kee Mao, Papaya Salad & Green Curry Veg",
            "goat_pick": "Slow-Simmered Spicy Herbal Goat / Beef Curry (house special)",
            "seafood_pick": "Steamed Chili-Lime Wild Salmon & Garlic Prawns",
            "ambiance": "Vibrant Ballard Thai dining room recognized for bold, authentic Isan recipes.",
            "user_feedback_summary": "Over 1,800 Google reviewers praise the smoky kai yang grilled chicken, bold wok flavors, and vibrant vegetarian options.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 1890},
                    {"platform": "Yelp", "rating": 4.5, "scale": 5, "review_count": 1220},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 310},
                ],
                "recent_rating_5": 4.68,
                "recent_trend": "improving",
                "pros": ["Bold, authentic regional Thai dishes", "Easy vegetarian & gluten-free swaps"],
                "red_flags": ["Walk-ins wait 25–35 min on weekends"],
            },
        },
        {
            "name": "Duke's Seafood & Woodfire Grill" if is_default else f"Harbor Grill & Smokehouse ({destination})",
            "cuisine": "Pacific Northwest Seafood & American BBQ",
            "cuisine_group": "Seafood",
            "location": f"South Lake Union / Waterfront, {destination}",
            "address": "1111 Fairview Ave N, Seattle, WA 98109" if is_default else "",
            "official_url": "https://dukesseafood.com/" if is_default else "",
            "accepts_opentable": True,
            "lat": 47.6269,
            "lng": -122.3376,
            "price_tier": "$$$",
            "avg_per_person": 36.0,
            "chicken_pick": "Alder-Smoked Free-Range Chicken with Roasted Garlic Mash",
            "veg_pick": "Harvest Wild Mushroom Bowl, Roasted Heirloom Carrots & Quinoa Salad",
            "goat_pick": "Slow-Braised Northwest Pasture Lamb / Goat Shank (seasonal)",
            "seafood_pick": "Wild Alaskan King Salmon & Award-Winning Clam Chowder",
            "ambiance": "Sunlit lakefront dining room with sustainable seafood, warm timber decor, and patio views.",
            "user_feedback_summary": "Guests praise the ultra-fresh wild Alaskan salmon, scenic Lake Union patio, and warm Pacific Northwest service.",
            "reviews_raw": {
                "platforms": [
                    {"platform": "Google", "rating": 4.6, "scale": 5, "review_count": 3450},
                    {"platform": "Yelp", "rating": 4.4, "scale": 5, "review_count": 1680},
                    {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 1120},
                ],
                "recent_rating_5": 4.63,
                "recent_trend": "stable",
                "pros": ["100% sustainable wild seafood & scenic waterfront patio", "Great gluten-free & chicken options"],
                "red_flags": ["Reserve patio seating for sunny sunset evenings"],
            },
        },
    ]

    restaurants = _select_demo_restaurants(
        restaurants,
        cuisines or ["Mexican", "Mediterranean", "Indian / Asian", "African / Caribbean"],
        destination,
        47.6062,
        -122.3321,
    )

    spot_reviews = [
        {"name": route["spots_to_visit"][0]["name"], "platforms": [{"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 98000}, {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 29500}], "recent_rating_5": 4.68, "recent_trend": "stable", "pros": ["Iconic vibrant market energy"], "red_flags": ["Arrive before 10:30 AM to beat peak crowds"]},
        {"name": route["spots_to_visit"][1]["name"], "platforms": [{"platform": "Google", "rating": 4.7, "scale": 5, "review_count": 34000}, {"platform": "TripAdvisor", "rating": 4.7, "scale": 5, "review_count": 16200}], "recent_rating_5": 4.74, "recent_trend": "stable", "pros": ["Dazzling indoor/outdoor glass art — shines even on cloudy days"], "red_flags": ["Bundle tickets online to save ~$12"]},
        {"name": route["spots_to_visit"][2]["name"], "platforms": [{"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 21000}, {"platform": "TripAdvisor", "rating": 4.6, "scale": 5, "review_count": 4800}, {"platform": "AllTrails", "rating": 4.7, "scale": 5, "review_count": 2600}], "recent_rating_5": 4.80, "recent_trend": "stable", "pros": ["Free overlook & roaring misty falls"], "red_flags": ["Bring a jacket for mist"]},
        {"name": route["spots_to_visit"][3]["name"], "platforms": [{"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 8400}, {"platform": "TripAdvisor", "rating": 4.7, "scale": 5, "review_count": 3900}], "recent_rating_5": 4.78, "recent_trend": "stable", "pros": ["Unbeatable skyline views for ~$11 round trip"], "red_flags": ["Check sailing timetable before walking down"]},
        {"name": route["spots_to_visit"][4]["name"], "platforms": [{"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 15400}, {"platform": "TripAdvisor", "rating": 4.7, "scale": 5, "review_count": 2800}], "recent_rating_5": 4.79, "recent_trend": "stable", "pros": ["Best free sunset view in the city"], "red_flags": ["Small park — arrive 25 min before sunset"]},
        {"name": route["spots_to_visit"][5]["name"], "platforms": [{"platform": "Google", "rating": 4.8, "scale": 5, "review_count": 14900}, {"platform": "TripAdvisor", "rating": 4.8, "scale": 5, "review_count": 5600}], "recent_rating_5": 4.82, "recent_trend": "improving", "pros": ["Extraordinary rain-proof indoor experience"], "red_flags": ["Allow at least 2.5 hours"]},
        {"name": route["spots_to_visit"][6]["name"], "platforms": [{"platform": "Google", "rating": 4.9, "scale": 5, "review_count": 28500}, {"platform": "TripAdvisor", "rating": 4.8, "scale": 5, "review_count": 6200}, {"platform": "AllTrails", "rating": 4.9, "scale": 5, "review_count": 9400}], "recent_rating_5": 4.90, "recent_trend": "improving", "pros": ["Jaw-dropping alpine glaciers and wildflower overlooks"], "red_flags": ["Timed entry reservation required in peak summer; allow full day"]},
    ]

    itinerary_days = [
        {
            "day": 1,
            "title": f"Fly {origin} → {destination}, Waterfront & Goat Biryani Welcome",
            "weather": "66°F Afternoon clearing, low 49°F",
            "blocks": [
                {"time": "8:00 AM", "activity": f"Morning nonstop flight {origin} → {destination} (~{flight_hours:.1f} hrs; gain time zone buffer).", "tag": "Flight"},
                {"time": "11:30 AM", "activity": "Pick up rental SUV & check in at Embassy Suites Bellevue (free parking + indoor heated pool).", "tag": "Hotel"},
                {"time": "2:00 PM", "activity": "Explore Pike Place Market & Waterfront (4.7★) while afternoon sun breaks through.", "tag": "Spot"},
                {"time": "6:30 PM", "activity": "Welcome dinner at Kanishka (4.5★) — Hyderabadi Goat Dum Biryani, Chicken 65 & Paneer Butter Masala.", "tag": "Dining"},
            ],
        },
        {
            "day": 2,
            "title": "Snoqualmie Falls Excursion, Glass Art & Sunset Overlook",
            "weather": "65°F Misty morning → bright afternoon",
            "blocks": [
                {"time": "8:00 AM", "activity": "Free cooked-to-order hotel breakfast buffet.", "tag": "Hotel"},
                {"time": "9:30 AM", "activity": "Scenic drive to Snoqualmie Falls (4.8★) — upper/lower viewpoints & evergreen trail.", "tag": "Spot"},
                {"time": "1:00 PM", "activity": "Lunch at Kathmandu MoMoCha (4.6★) — Khasi Goat Curry, Chicken Momos & Veg Thali.", "tag": "Dining"},
                {"time": "3:15 PM", "activity": "Chihuly Garden and Glass + Space Needle (4.7★).", "tag": "Spot"},
                {"time": "7:15 PM", "activity": "Golden hour panorama at Kerry Park (4.8★), then unwind in the indoor heated pool.", "tag": "View + Pool"},
            ],
        },
        {
            "day": 3,
            "title": "Bainbridge Scenic Ferry, Rain-Proof Museum & Ethiopian Feast",
            "weather": "67°F Partly cloudy, pleasant breeze",
            "blocks": [
                {"time": "8:30 AM", "activity": "Complimentary hot breakfast at hotel.", "tag": "Hotel"},
                {"time": "10:00 AM", "activity": "Scenic Bainbridge Island Ferry (4.8★) & walkable Winslow village coffee stroll.", "tag": "Spot"},
                {"time": "2:00 PM", "activity": "Museum of Flight (4.8★) — world-class indoor highlight.", "tag": "Spot"},
                {"time": "6:30 PM", "activity": "Farewell feast at Jebena Cafe (4.8★) — Yebeg Goat Tibs, Doro Wat Chicken & 7-dish Veg Combo.", "tag": "Dining"},
            ],
        },
        {
            "day": 4,
            "title": f"Heated Pool Morning, Low-Cost Fuel Top-Off & Return Flight to {origin}",
            "weather": "66°F Mild",
            "blocks": [
                {"time": "8:30 AM", "activity": "Relaxing indoor heated pool swim & free breakfast before checkout.", "tag": "Hotel"},
                {"time": "11:00 AM", "activity": "Rental fuel top-off at Costco Tukwila (92 oct @ $4.29/gal — >$0.20 price-override beat Shell by $0.50/gal!).", "tag": "Fuel"},
                {"time": "1:30 PM", "activity": f"Return rental car & depart {destination} → {origin}.", "tag": "Flight"},
            ],
        },
    ]

    return {
        "route": route,
        "weather": weather,
        "fuel_stops_raw": fuel_stops_raw,
        "hotels": hotels,
        "restaurants": restaurants,
        "spot_reviews": spot_reviews,
        "itinerary_days": itinerary_days,
        "flight_benchmark_per_person": route["round_trip_flight_per_person"],
    }
