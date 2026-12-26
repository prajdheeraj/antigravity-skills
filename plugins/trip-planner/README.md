# Trip Planner Multi-Agent Plugin

A modular, multi-agent travel planning bundle for Google Antigravity with **8 dedicated specialist subagents** and a deterministic Python calculation engine (`scripts/trip_math.py`).

## Specialist Subagents Included

1. **`route-stopover-agent`** — Plans end-to-end driving routes with comfortable stopovers (plus Fastest vs. Scenic route options) or flight corridors with airport transfers, operating hours, and official ticket links.
2. **`weather-route-agent`** — Forecasts weather along every route leg, stopover city, and stay day, flagging hazards and packing tips.
3. **`fuel-optimizer-agent`** — Optimizes BMW X3 (30 MPG) fuel stops across **Shell → Costco → Walmart Gas → Sam's Club Gas → Mobil → Exxon** using **minimum 89 octane** (`91`/`93` at Costco & Shell, `89` elsewhere) and the **`>$0.20/gal` price override** rule.
4. **`hotel-scout-agent`** — Filters **3-star+** hotels with amazing reviews, great ambiance, **free breakfast or on-site restaurant**, **heated swimming pool**, **included free parking**, **free Wi-Fi**, exact-date availability, and direct booking links.
5. **`restaurant-dining-agent`** — Curates user-feedback-backed **Mexican**, **Mediterranean**, and global restaurants along the route and at the destination featuring **chicken**, **vegetarian (veg)**, and **goat meat** options.
6. **`review-aggregator-agent`** — Audits **recent reviews** across Google, Hotels.com, TripAdvisor, Booking.com, and Yelp to compute a normalized **Effective Rating (out of 5.0)**.
7. **`itinerary-duration-agent`** — Builds a balanced day-by-day itinerary (checking closed days & linking direct bookings) and recommends a **better / optimal trip length**.
8. **`cost-estimator-agent`** — Calculates itemized Low / Expected / Comfort budgets (BMW X3 30 MPG fuel or flights + rental car, hotels with `$0` parking, free breakfast savings, attractions, and 10% contingency).

## Installation

Copy this folder into your Antigravity plugins directory:
- **macOS / Linux:** `~/.gemini/config/plugins/trip-planner`
- **Windows:** `%USERPROFILE%\.gemini\config\plugins\trip-planner`
