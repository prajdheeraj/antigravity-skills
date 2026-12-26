# Waypoint — Multi-Agent Trip Planner Web App (Interactive Map, Vehicle Fuel & Flight)

A standalone, modular multi-agent travel planning web app featuring **8 dedicated specialist agents** orchestrated in a **3-wave parallel pipeline** with real-time Server-Sent Events (SSE) progress tracking, an **interactive Leaflet map**, **main-form vehicle dropdown + editable mileage (MPG) + live web fuel tank capacity lookup**, **clickable cuisine & dietary preferences** (defaulting to **BMW X3 30 MPG** & **Mexican / Mediterranean / Chicken / Veg / Goat**), live **Hotel / Scenic Route / Spot customization**, **day-specific availability & direct booking links**, and a deterministic Python math engine.

## Quick Start (Zero Installs Required on Python 3.9+)

```bash
cd apps/trip-planner-web
python3 app.py
```

Open **http://127.0.0.1:8765** in your browser.

- **Interactive Demo & Calculator Mode** works immediately with **no API key and no `pip install`** — explore full Road (BMW X3) and Flight multi-agent trips, customize your base hotel, scenic route option, and spots on the interactive map, check day availability & pre-filled booking links, and test the Fuel Arbitrage & Effective Rating sandboxes.
- **Live Gemini Multi-Agent Mode** (any origin & destination worldwide with real-time Google Search grounding):
  1. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/api-keys).
  2. Copy `.env.example` to `.env` and set `GEMINI_API_KEY=...`, **or** paste your key in the web UI's **⚙ Settings** drawer (kept in browser session only).
  3. *(Optional)* Install the official SDK: `pip install -r requirements.txt`. Even without installing `google-genai`, the backend automatically uses the official Gemini Interactions REST API (`gemini-helium` + `google_search`).

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```
