---
name: trip-planner
description: >-
  Orchestrates 8 dedicated specialist subagents to plan road or flight trips
  end-to-end: route and stopovers, route weather, BMW X3 (30 MPG) fuel station
  optimization (Shell, Costco, Walmart Gas, Sam's Club Gas, Mobil, Exxon with
  min 89 octane and $0.20/gal price override), 3-star+ hotels (heated pool,
  free breakfast or on-site restaurant, free parking, free Wi-Fi, great
  ambiance), restaurants with chicken/veg/goat options, cross-platform recent
  effective ratings (Google, Hotels.com, TripAdvisor, Booking.com, Yelp),
  optimal trip length recommendation, and full itemized cost estimation.
---

# Multi-Agent Trip Planner Orchestrator

Use this skill whenever the user wants to plan a road trip or flight trip, compare driving vs. flying, optimize stops/fuel/hotels/dining, or get an itemized trip estimate.

## Step 1: Gather Missing Trip Parameters (If Needed)

Check whether the user has already provided:
1. **Travel Mode**: `Road` or `Flight` (or compare both)
2. **Origin & Destination** (city/state or region)
3. **Travel Dates** (or target month/season) and **Requested Duration of Stay** (days/nights)
4. **Travel Party** (number of travelers & hotel rooms needed; default: 2 travelers, 1 room)
5. **Vehicle & Mileage (for Road Mode — customizable!)**: Vehicle make/model, user's average MPG, fuel tank capacity (look up on the web via `search_web` if the user provides a different vehicle), and minimum octane. Defaults if not specified: **BMW X3 · 30 MPG · 17.2 gal tank · Min 89 Octane**.
6. **Cuisine & Dietary Preferences (customizable!)**: Preferred cuisines and protein/dietary choices. Defaults if not specified: **Mexican, Mediterranean & global spots with Chicken, Vegetarian (Veg), and Goat Meat**.
7. **Optional**: Budget preference, pace (relaxed vs. packed), or any must-see spots

If any of items 1–3 are missing, use `ask_question` (for structured choices like Road vs. Flight and pace/stay duration) or ask concisely in plain text before dispatching subagents. Do **not** re-ask details the user already stated.

## Step 2: Run the 3-Wave Multi-Agent Pipeline

Invoke the plugin's **8 individual specialist subagents** using `invoke_subagent` (referencing their exact `TypeName`). Always pass clear, structured briefs including origin, destination, dates, mode, travelers, and outputs from prior waves.

See [scoring_and_rules.md](./references/scoring_and_rules.md) for the exact filtering, fuel arbitrage, and effective rating rules.

### Wave 1 — Foundation Route & Stopovers (Run First)
Invoke **`route-stopover-agent`** (`TypeName: "route-stopover-agent"`):
- Road mode: End-to-end highway route, one-way mileage, drive time, spaced rest/scenic stopovers every ~2–3 hrs, overnight stopover cities if one-way drive > 7.5 hrs, top attractions/spots to visit along the route and at the destination, AND **3–4 concrete Nearby Cities** (actual named day-trip cities within 25–115 miles instead of vague "surroundings").
- Flight mode: Best origin/destination airports, nonstop/1-stop airline options & typical fares, airport-to-city transit or rental car recommendation, destination sightseeing zones, and **3–4 concrete Nearby Cities** for optional day excursions.

**Optional Interactive Nearby-City Spot Discovery:** After listing concrete nearby cities, offer the user the option to select one or more nearby cities and ask which **spot types** they want to add there (**Museums & Art**, **Scenic Drives & Overlooks**, **Heritage & Historic Spots**, **Nature & Parks**, **Markets & Local Culture**), then merge the chosen spots into the itinerary (clustering same-city spots onto the same day).

Wait for Wave 1 to report back before launching Wave 2.

### Wave 2 — Parallel Specialist Fan-Out (Launch All in One Turn!)
Once Wave 1 supplies the route corridors, stopover cities, mileage, and destination neighborhoods, launch these specialist subagents **in parallel**:
1. **`weather-route-agent`**: Forecast or seasonal weather for origin, every stopover city along the route, and each day at the destination, plus road/flight weather alerts and packing tips.
2. **`fuel-optimizer-agent`**: *(Always run for Road trips; also run for Flight trips if a rental car day-trip is included.)* Uses the user's vehicle (default **BMW X3 @ 30 MPG, 17.2 gal tank**, or looks up tank capacity on the web for any custom vehicle/MPG) to find real stations along each refuel zone (~74% of tank range) prioritizing **Shell > Costco > Walmart Gas > Sam's Club Gas > Mobil > Exxon**, enforcing the vehicle's **minimum octane** (default **89**, `91/93` at Costco & Shell) and the **`>$0.20/gal` cheapest-qualifying price override**, verified via `scripts/trip_math.py fuel` and `scripts/trip_math.py fuel-budget`.
3. **`hotel-scout-agent`**: Finds **3-star+** hotels at the destination (and any overnight stopovers) strictly meeting ALL requirements: **amazing reviews**, **great ambiance**, **free breakfast OR on-site restaurant**, **heated swimming pool**, **included (free) parking**, **free Wi-Fi**, plus **exact-date availability checks & direct booking links** (official site, Google Hotels, Hotels.com, Booking.com).
4. **`restaurant-dining-agent`**: Finds standout, **user-feedback-praised** restaurants at destination & major stopovers matching the user's chosen cuisines & dietary preferences (default: **Mexican**, **Mediterranean**, and global gems with strong **chicken**, **vegetarian (veg)**, and **goat meat** options — highlighting specific must-try dishes & diner feedback).

### Wave 3 — Cross-Platform Audit, Itinerary & Budget
1. First invoke **`review-aggregator-agent`** with the full shortlist of hotels, attractions/spots to visit, and restaurants from Waves 1 & 2. It looks up **recent reviews (last 6–12 months)** across **Google, Hotels.com, TripAdvisor, Booking.com, and Yelp**, runs `scripts/trip_math.py rating` for every candidate, flags recent quality drops or amenity issues (e.g., heated pool closed or parking fees added), and returns ranked **Effective Ratings (out of 5.0)**.
2. Once the vetted shortlist returns, invoke these two subagents **in parallel**:
   - **`itinerary-duration-agent`**: Builds the complete day-by-day timed itinerary (integrating route stops, weather-smart scheduling, vetted attractions, top-rated hotels, and chicken/veg/goat dining) AND runs `scripts/trip_math.py duration` to recommend a **better / optimal length of trip** if warranted.
   - **`cost-estimator-agent`**: Runs `scripts/trip_math.py budget` (with the verified BMW X3 30 MPG fuel math or flight/rental figures, vetted hotel rates with `$0` parking, dining adjusted for free breakfast, attractions, and 10% contingency) to produce an itemized **Low / Expected / Comfort** cost breakdown.

## Step 3: Present the Final Master Trip Plan

Synthesize all 8 subagents' verified outputs into a clean, well-structured master trip plan (and optionally render an interactive HTML dashboard if the `generative_ui` skill is helpful) covering:
1. **Executive Summary & Optimal Trip Length Verdict** (Requested vs. Recommended days/nights & why)
2. **Route & Stopover Map/Timeline** (Start → Stopovers → Destination → Return, or Flight + Local Transit)
3. **Weather Along the Route & Daily Forecast** (with hazard flags & packing list)
4. **BMW X3 (30 MPG) Fuel Stop Plan** (station brand, address/exit, chosen octane grade, price/gal, why it won including any `$0.20/gal` price override, gallons & total fuel cost)
5. **Vetted 3-Star+ Hotels** (with amenity verification checklist: ★ tier, heated pool, free breakfast/restaurant, free parking, free Wi-Fi, ambiance notes, AND **Cross-Platform Effective Rating** table across Google, Hotels.com, TripAdvisor, Booking.com)
6. **Curated Restaurants (Chicken, Veg & Goat Meat)** (signature dishes per category + Effective Rating across Google/Yelp/TripAdvisor)
7. **Day-by-Day Timed Itinerary & Effective Ratings for Every Spot to Visit** (clustering nearby-city day trips together)
8. **Separate Phone-Ready Google Maps Navigation Links (`https://www.google.com/maps/dir/?api=1&...`)**:
   - **Outbound (Day 1 — Source → Destination)** with stopovers & chosen scenic route waypoints
   - **Each Stay Day's Itinerary Separately (Day 2, Day 3, ...)** starting & ending at the selected hotel with that day's ordered spots
   - **Return Trip (Final Day — Destination → Source)** with reversed highway stopovers (or hotel → fuel → airport in Flight Mode)
9. **Itemized Trip Cost Estimate** (Low / Expected / Comfort, per-person total, and free breakfast / free parking savings highlighted)
