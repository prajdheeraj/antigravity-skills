# Antigravity Skills & Multi-Agent Apps

A shareable collection of custom **Google Antigravity** plugins, multi-agent skills, and standalone companion web apps.

## Repository Structure

```text
antigravity-skills/
├── plugins/
│   └── trip-planner/          # Native Antigravity Plugin (orchestrator skill + 8 specialist subagents + math CLI)
└── apps/
    └── trip-planner-web/      # Standalone Interactive Map & 8-Agent Trip Planner Web App (Python 3.9+)
```

---

## Featured Bundle: 8-Agent Road & Flight Trip Planner (`trip-planner`)

Plans road and flight trips end-to-end using **8 dedicated specialist agents** orchestrated across a **3-wave parallel pipeline**:

| Wave | Specialist Agent | What It Does |
| :--- | :--- | :--- |
| **Wave 1** | `route-stopover-agent` | Start-to-end road route with well-spaced rest/scenic/overnight stops (plus selectable Fastest vs. Scenic corridors) or flight airports & local hubs. |
| **Wave 2** | `weather-route-agent` | Forecasts or seasonal climate normals along every route leg, stopover city, and stay day, flagging hazards and packing essentials. |
| **Wave 2** | `fuel-optimizer-agent` | Optimizes fuel stops for **any selected vehicle, mileage (MPG), web-fetched tank capacity & min octane** (default: **BMW X3 · 30 MPG · 17.2 gal · Min 89 Octane**) across **Shell → Costco → Walmart Gas → Sam's Club Gas → Mobil → Exxon** with a **`>$0.20/gal` cheapest-qualifying price override**. |
| **Wave 2** | `hotel-scout-agent` | Filters **3-star+** hotels with great reviews, inviting ambiance, **free breakfast or on-site restaurant**, **heated swimming pool**, **free parking**, **free Wi-Fi**, exact-date availability, and direct booking links. |
| **Wave 2** | `restaurant-dining-agent` | Curates user-feedback-backed restaurants tailored to **your chosen cuisines & dietary options** (default: **Mexican**, **Mediterranean**, and global gems with standout **chicken**, **vegetarian (veg)**, and **goat meat** dishes). |
| **Wave 3A** | `review-aggregator-agent` | Audits recent reviews across **Google, Hotels.com, TripAdvisor, Booking.com, and Yelp** into a normalized, recency-adjusted **Effective Rating (/5.0)**. |
| **Wave 3B** | `itinerary-duration-agent` | Builds a weather-smart day-by-day itinerary (with closed-day avoidance & ticket links) and recommends a **better / optimal trip length**. |
| **Wave 3B** | `cost-estimator-agent` | Produces an itemized Low / Expected / Comfort budget factoring BMW X3 30 MPG fuel (or flights + rental), `$0` hotel parking, free breakfast savings, and 10% contingency. |

---

## Option 1: Install the Native Antigravity Plugin (No API Key Required)

Works directly inside **Google Antigravity** using built-in web search and parallel subagents.

### macOS / Linux
```bash
git clone https://github.com/prajdheeraj/antigravity-skills.git
mkdir -p ~/.gemini/config/plugins
cp -R antigravity-skills/plugins/trip-planner ~/.gemini/config/plugins/trip-planner
```

### Windows (PowerShell)
```powershell
git clone https://github.com/prajdheeraj/antigravity-skills.git
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.gemini\config\plugins"
Copy-Item -Recurse -Force "antigravity-skills\plugins\trip-planner" "$env:USERPROFILE\.gemini\config\plugins\trip-planner"
```

### Verify & Use
1. Start a new Antigravity turn (or refresh/restart the desktop app to see **Trip Planner Multi-Agent** in **Plugins**).
2. Try a prompt such as:
   - *"Plan a 5-day road trip from Dallas to Santa Fe in my BMW X3 with fuel stops, heated-pool hotels, and Mexican/Mediterranean/goat dining"*
   - *"Plan a 4-day flight trip from Austin to Seattle with 3-star+ heated-pool hotels, cross-platform ratings, day availability, and booking links"*

---

## Option 2: Run the Standalone Interactive Map Web App

Runs immediately on **Python 3.9+ with zero `pip install` required**.

```bash
cd apps/trip-planner-web
python3 app.py
```

Open **http://127.0.0.1:8765** in your browser.

### Key Web App Features
- **Customizable Vehicle, Mileage & Web Tank Lookup**: Pick from 24 popular vehicles in the main-form dropdown (default: **BMW X3, 30 MPG, 17.2 gal**) or enter any custom vehicle, type your real-world **mileage (MPG)**, choose min octane (`87`/`89`/`91`/`93`), and click **🌐 Web Tank** to pull fuel tank capacity from the web (live Gemini Google Search or public Wikipedia/web lookup with verified catalog fallback) to auto-compute full-tank range and safe refuel intervals.
- **Customizable Cuisines & Dietary Toggles**: Clickable main-form chips for cuisines (`Mexican`, `Mediterranean`, `Indian / Asian`, `African / Caribbean`, `Italian`, `Thai`, `Japanese`, `American / BBQ`, `Seafood` + custom input) and dietary/protein options (`Chicken`, `Vegetarian (Veg)`, `Goat Meat`, `Seafood`, `Vegan`, `Halal`, `Gluten-Free`, `Lamb` + custom notes).
- **Live 3-Wave Agent Pipeline**: Watch all 8 specialist agents stream progress in real time over Server-Sent Events (SSE).
- **Interactive Route & Proximity Map (Zero Map API Key Needed)**: Free built-in map switcher with **OpenStreetMap Interactive Pins**, **Google Maps Keyless Embed View**, **CARTO Voyager**, **Esri Satellite Imagery**, and an **Offline Built-in Vector Map** — plus one-click **Open Route in Google Maps ↗** turn-by-turn navigation synced to your selected hotel, scenic route, and spots.
- **Real-Time Customization**: Click any hotel, switch Fastest vs. Scenic corridors, adjust trip pace, or check/uncheck spots to instantly recalculate driving distances, customized daily itinerary, fuel gallons/cost, optimal trip length, and budget.
- **Day-Specific Availability & Direct Booking Links**: Selecting any hotel or attraction checks date/weekday availability (automatically avoiding closed days like museum closures) and provides pre-filled booking links (**Official Site**, **Google Hotels**, **Hotels.com**, **Booking.com**, **TripAdvisor**, **Official Tickets**, **Viator**, **Google Maps Hours**).
- **Interactive Demo Mode vs. Live Gemini Mode**:
  - Works out of the box with **no API key** in Interactive Demo Mode (using real deterministic math calculators).
  - For live Google Search grounding on any destination worldwide, get an API key from [Google AI Studio](https://aistudio.google.com/app/api-keys) and enter it in the UI's **⚙ Settings** drawer (or copy `.env.example` to `.env` and set `GEMINI_API_KEY`). Optionally install the official SDK via `pip install -r requirements.txt`.

### Share on Local Wi-Fi
```bash
cd apps/trip-planner-web
python3 app.py --host 0.0.0.0 --port 8765
```

### Run Unit Tests
```bash
cd apps/trip-planner-web
python3 -m unittest discover -s tests -v
```

---

## Adding More Skills Later

Place new Antigravity plugins under `plugins/<plugin-name>/` (with a `plugin.json`, `skills/`, and optional `agents/` or `rules/` folders) and any companion applications under `apps/<app-name>/`.
