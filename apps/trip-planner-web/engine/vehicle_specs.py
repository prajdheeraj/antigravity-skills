"""Vehicle Catalog & Live Web Fuel Tank Capacity Lookup (Python 3.9+ stdlib only).

Provides:
1. A curated dropdown catalog of popular road-trip vehicles with verified tank
   capacity (US gallons), typical highway/combined MPG, and recommended min octane.
2. Live web lookup (`lookup_vehicle_specs`) that queries:
   - Tier 1: Gemini Google Search grounding (when a GEMINI_API_KEY is available)
   - Tier 2: Direct public web lookup via Wikipedia MediaWiki API + EPA FuelEconomy.gov
             (zero API key required, graceful timeout/offline fallback)
   - Tier 3: Built-in verified catalog fallback when offline or unrecognized
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from engine.gemini_client import GeminiInteractionsRunner

USER_AGENT = "WaypointTripPlanner/1.0 (https://github.com/prajdheeraj/antigravity-skills)"

VEHICLE_CATALOG: List[Dict[str, Any]] = [
    {"id": "bmw-x3", "name": "BMW X3", "category": "Luxury Compact SUV", "mpg": 30.0, "tank_gallons": 17.2, "min_octane": 89},
    {"id": "bmw-x5", "name": "BMW X5", "category": "Luxury Midsize SUV", "mpg": 25.0, "tank_gallons": 21.9, "min_octane": 89},
    {"id": "toyota-rav4", "name": "Toyota RAV4", "category": "Compact SUV", "mpg": 30.0, "tank_gallons": 14.5, "min_octane": 87},
    {"id": "toyota-rav4-hybrid", "name": "Toyota RAV4 Hybrid", "category": "Hybrid SUV", "mpg": 40.0, "tank_gallons": 14.5, "min_octane": 87},
    {"id": "toyota-camry", "name": "Toyota Camry", "category": "Midsize Sedan", "mpg": 34.0, "tank_gallons": 15.8, "min_octane": 87},
    {"id": "toyota-highlander", "name": "Toyota Highlander", "category": "3-Row SUV", "mpg": 25.0, "tank_gallons": 17.9, "min_octane": 87},
    {"id": "toyota-4runner", "name": "Toyota 4Runner", "category": "Off-Road SUV", "mpg": 19.0, "tank_gallons": 23.0, "min_octane": 87},
    {"id": "honda-crv", "name": "Honda CR-V", "category": "Compact SUV", "mpg": 30.0, "tank_gallons": 14.0, "min_octane": 87},
    {"id": "honda-crv-hybrid", "name": "Honda CR-V Hybrid", "category": "Hybrid SUV", "mpg": 40.0, "tank_gallons": 14.0, "min_octane": 87},
    {"id": "honda-accord", "name": "Honda Accord", "category": "Midsize Sedan", "mpg": 33.0, "tank_gallons": 14.8, "min_octane": 87},
    {"id": "honda-pilot", "name": "Honda Pilot", "category": "3-Row SUV", "mpg": 22.0, "tank_gallons": 18.5, "min_octane": 87},
    {"id": "subaru-outback", "name": "Subaru Outback", "category": "AWD Wagon / SUV", "mpg": 29.0, "tank_gallons": 18.5, "min_octane": 87},
    {"id": "mazda-cx5", "name": "Mazda CX-5", "category": "Compact SUV", "mpg": 28.0, "tank_gallons": 15.3, "min_octane": 87},
    {"id": "lexus-rx350", "name": "Lexus RX 350", "category": "Luxury Midsize SUV", "mpg": 25.0, "tank_gallons": 17.8, "min_octane": 89},
    {"id": "audi-q5", "name": "Audi Q5", "category": "Luxury Compact SUV", "mpg": 26.0, "tank_gallons": 18.5, "min_octane": 91},
    {"id": "mercedes-glc300", "name": "Mercedes-Benz GLC 300", "category": "Luxury Compact SUV", "mpg": 28.0, "tank_gallons": 17.4, "min_octane": 91},
    {"id": "porsche-macan", "name": "Porsche Macan", "category": "Performance SUV", "mpg": 22.0, "tank_gallons": 17.2, "min_octane": 91},
    {"id": "volvo-xc60", "name": "Volvo XC60", "category": "Luxury Compact SUV", "mpg": 26.0, "tank_gallons": 18.8, "min_octane": 91},
    {"id": "jeep-grand-cherokee", "name": "Jeep Grand Cherokee", "category": "Midsize SUV", "mpg": 23.0, "tank_gallons": 23.0, "min_octane": 87},
    {"id": "ford-explorer", "name": "Ford Explorer", "category": "3-Row SUV", "mpg": 24.0, "tank_gallons": 17.9, "min_octane": 87},
    {"id": "chevy-tahoe", "name": "Chevrolet Tahoe", "category": "Full-Size SUV", "mpg": 18.0, "tank_gallons": 24.0, "min_octane": 87},
    {"id": "hyundai-tucson", "name": "Hyundai Tucson", "category": "Compact SUV", "mpg": 28.0, "tank_gallons": 14.3, "min_octane": 87},
    {"id": "kia-telluride", "name": "Kia Telluride", "category": "3-Row SUV", "mpg": 23.0, "tank_gallons": 18.8, "min_octane": 87},
    {"id": "acura-mdx", "name": "Acura MDX", "category": "Luxury 3-Row SUV", "mpg": 22.0, "tank_gallons": 18.5, "min_octane": 91},
]


def compute_safe_refuel_interval(tank_gallons: float, mpg: float) -> float:
    """Target ~74% of full tank range so the driver keeps ~25% fuel reserve."""
    t_gal = max(8.0, float(tank_gallons or 17.2))
    eff_mpg = max(8.0, float(mpg or 30.0))
    return round(max(160.0, t_gal * eff_mpg * 0.74), 1)


def find_catalog_vehicle(vehicle_name: str) -> Optional[Dict[str, Any]]:
    """Match a vehicle name against the verified catalog (exact or token overlap)."""
    cleaned = (vehicle_name or "").strip().lower()
    if not cleaned:
        return None
    for v in VEHICLE_CATALOG:
        if v["name"].lower() == cleaned or v["id"] == cleaned:
            return dict(v)
    # Strip leading 4-digit year (e.g., "2024 BMW X3" -> "bmw x3")
    no_year = re.sub(r"^\s*(19|20)\d{2}\s+", "", cleaned).strip()
    for v in VEHICLE_CATALOG:
        v_low = v["name"].lower()
        if v_low == no_year or v_low in no_year or no_year in v_low:
            return dict(v)
    return None


def _parse_tank_gallons_from_text(text: str) -> Optional[float]:
    """Extract a plausible passenger-vehicle fuel tank size (8-40 US gal) from text."""
    if not text:
        return None
    # Priority 1: explicit US gallons near fuel/tank keywords
    near_gal = re.findall(
        r"(?:fuel(?:\s+tank)?(?:\s+capacity)?|tank(?:\s+capacity|\s+size)?|capacity)[^.\n]{0,65}?(\d{1,2}(?:\.\d{1,2})?)\s*(?:u\.?s\.?\s*)?(?:gal(?:lon)?s?)\b",
        text,
        flags=re.IGNORECASE,
    )
    for m in near_gal:
        val = float(m)
        if 8.0 <= val <= 42.0:
            return round(val, 1)

    # Priority 2: explicit "XX.X US gal" / "XX.X gallons" anywhere in snippet
    any_gal = re.findall(r"(\d{1,2}\.\d{1,2}|\d{2})\s*(?:u\.?s\.?\s*)?(?:gal(?:lon)?s?)\b", text, flags=re.IGNORECASE)
    for m in any_gal:
        val = float(m)
        if 9.0 <= val <= 42.0:
            return round(val, 1)

    # Priority 3: liters near fuel/tank keywords -> convert L to US gallons
    near_liters = re.findall(
        r"(?:fuel(?:\s+tank)?(?:\s+capacity)?|tank(?:\s+capacity|\s+size)?)[^.\n]{0,55}?(\d{2,3}(?:\.\d)?)\s*(?:l|liters?|litres?)\b",
        text,
        flags=re.IGNORECASE,
    )
    for m in near_liters:
        liters = float(m)
        if 32.0 <= liters <= 160.0:
            return round(liters * 0.264172, 1)

    return None


def _fetch_json(url: str, timeout: float = 4.5) -> Optional[Dict[str, Any]]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
        return json.loads(raw)


def _lookup_via_wikipedia_web(vehicle_name: str) -> Tuple[Optional[float], Optional[str], str]:
    """Query Wikipedia's public search + MediaWiki API for vehicle fuel tank capacity."""
    q = urllib.parse.quote(f"{vehicle_name} fuel tank capacity gallons")
    search_url = (
        f"https://en.wikipedia.org/w/api.php?action=query&list=search"
        f"&srsearch={q}&srlimit=3&format=json"
    )
    try:
        data = _fetch_json(search_url)
        results = ((data or {}).get("query") or {}).get("search") or []
        if not results:
            # Try broader search by vehicle name directly
            q2 = urllib.parse.quote(vehicle_name)
            data = _fetch_json(
                f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={q2}&srlimit=2&format=json"
            )
            results = ((data or {}).get("query") or {}).get("search") or []

        for hit in results:
            snippet = re.sub(r"<[^>]+>", " ", hit.get("snippet") or "")
            gal = _parse_tank_gallons_from_text(snippet)
            title = hit.get("title") or ""
            page_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
            if gal:
                return gal, page_url, f"Fetched {gal} gal from Wikipedia ({title})."

        # Fetch plain-text extract of the top matching vehicle article
        if results:
            title = results[0].get("title") or ""
            ext_url = (
                f"https://en.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1"
                f"&titles={urllib.parse.quote(title)}&format=json"
            )
            ext_data = _fetch_json(ext_url)
            pages = ((ext_data or {}).get("query") or {}).get("pages") or {}
            for page in pages.values():
                extract = page.get("extract") or ""
                gal = _parse_tank_gallons_from_text(extract)
                if gal:
                    page_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
                    return gal, page_url, f"Fetched {gal} gal from Wikipedia ({title})."
    except Exception:
        return None, None, ""
    return None, None, ""


def _lookup_via_duckduckgo_web(vehicle_name: str) -> Tuple[Optional[float], Optional[str], str]:
    """Query DuckDuckGo Instant Answer JSON API for fuel tank capacity snippets."""
    q = urllib.parse.quote(f"{vehicle_name} fuel tank capacity gallons")
    url = f"https://api.duckduckgo.com/?q={q}&format=json&no_html=1&skip_disambig=1"
    try:
        data = _fetch_json(url)
        if not data:
            return None, None, ""
        chunks = [
            data.get("AbstractText") or "",
            data.get("Answer") or "",
            " ".join((t.get("Text") or "") for t in (data.get("RelatedTopics") or []) if isinstance(t, dict)),
        ]
        combined = " ".join(chunks)
        gal = _parse_tank_gallons_from_text(combined)
        if gal:
            return gal, data.get("AbstractURL") or f"https://www.google.com/search?q={q}", f"Fetched {gal} gal from web specs."
    except Exception:
        return None, None, ""
    return None, None, ""


def _lookup_via_gemini(
    vehicle_name: str,
    runner: GeminiInteractionsRunner,
) -> Optional[Dict[str, Any]]:
    """Use Gemini Interactions API + Google Search grounding to retrieve exact tank & MPG specs."""
    schema = {
        "type": "object",
        "properties": {
            "tank_gallons": {"type": "number"},
            "typical_mpg": {"type": "number"},
            "recommended_min_octane": {"type": "integer"},
            "note": {"type": "string"},
        },
        "required": ["tank_gallons", "typical_mpg", "recommended_min_octane", "note"],
    }
    raw, citations = runner.run_json_agent(
        system_instruction=(
            "You are an automotive specification lookup assistant. Use Google Search to find the "
            "accurate US fuel tank capacity (in US gallons), typical combined/highway MPG, and "
            "manufacturer recommended minimum octane (87, 89, 91, or 93) for the requested vehicle. "
            "Return strictly valid JSON."
        ),
        user_prompt=(
            f"Look up the US fuel tank capacity in gallons, typical combined/highway MPG, and "
            f"recommended minimum fuel octane for: {vehicle_name}."
        ),
        json_schema=schema,
        use_google_search=True,
    )
    gal = float(raw.get("tank_gallons") or 0.0)
    mpg = float(raw.get("typical_mpg") or 0.0)
    oct_val = int(raw.get("recommended_min_octane") or 87)
    if oct_val not in (87, 89, 91, 93):
        oct_val = 91 if oct_val >= 91 else (89 if oct_val >= 89 else 87)
    if not (8.0 <= gal <= 45.0):
        return None
    src_url = citations[0]["url"] if citations else f"https://www.google.com/search?q={urllib.parse.quote(vehicle_name + ' fuel tank capacity gallons')}"
    return {
        "tank_gallons": round(gal, 1),
        "typical_mpg": round(mpg, 1) if 8.0 <= mpg <= 120.0 else None,
        "recommended_min_octane": oct_val,
        "source": f"Gemini Google Search ({runner.model})",
        "source_url": src_url,
        "note": raw.get("note") or f"Live web specs for {vehicle_name}.",
    }


def _lookup_epa_vehicle_page(vehicle_name: str) -> Tuple[Optional[str], Optional[float]]:
    """Resolve exact EPA FuelEconomy.gov vehicle page URL and combined MPG via official REST API (no key needed)."""
    cleaned = re.sub(r"^\s*(19|20)\d{2}\s+", "", (vehicle_name or "").strip())
    year_m = re.match(r"^\s*((?:19|20)\d{2})\s+", (vehicle_name or "").strip())
    years = [int(year_m.group(1))] if year_m else [2025, 2024, 2023]
    tokens = cleaned.split()
    if len(tokens) < 2:
        return None, None
    make_guess = tokens[0]
    model_guess = " ".join(tokens[1:]).lower()

    for yr in years:
        try:
            makes_data = _fetch_json(
                f"https://www.fueleconomy.gov/ws/rest/vehicle/menu/make?year={yr}",
                timeout=3.0,
            )
            raw_makes = (makes_data or {}).get("menuItem") or []
            if isinstance(raw_makes, dict):
                raw_makes = [raw_makes]
            make_val = None
            for m in raw_makes:
                v = str(m.get("value") or "")
                if v.lower() == make_guess.lower() or v.lower().startswith(make_guess.lower()):
                    make_val = v
                    break
            if not make_val:
                continue

            models_data = _fetch_json(
                f"https://www.fueleconomy.gov/ws/rest/vehicle/menu/model?year={yr}&make={urllib.parse.quote(make_val)}",
                timeout=3.0,
            )
            raw_models = (models_data or {}).get("menuItem") or []
            if isinstance(raw_models, dict):
                raw_models = [raw_models]
            model_val = None
            for md in raw_models:
                v = str(md.get("value") or "")
                v_low = v.lower()
                if v_low == model_guess or model_guess in v_low or v_low in model_guess:
                    model_val = v
                    break
            if not model_val:
                continue

            opts_data = _fetch_json(
                f"https://www.fueleconomy.gov/ws/rest/vehicle/menu/options?year={yr}&make={urllib.parse.quote(make_val)}&model={urllib.parse.quote(model_val)}",
                timeout=3.0,
            )
            raw_opts = (opts_data or {}).get("menuItem") or []
            if isinstance(raw_opts, dict):
                raw_opts = [raw_opts]
            if not raw_opts:
                continue
            epa_id = str(raw_opts[0].get("value") or "").strip()
            if not epa_id.isdigit():
                continue

            epa_url = f"https://www.fueleconomy.gov/feg/noframes/{epa_id}.shtml"
            veh_data = _fetch_json(f"https://www.fueleconomy.gov/ws/rest/vehicle/{epa_id}", timeout=3.0)
            comb_mpg = None
            if veh_data and veh_data.get("comb08"):
                try:
                    comb_mpg = float(veh_data["comb08"])
                except (ValueError, TypeError):
                    pass
            return epa_url, comb_mpg
        except Exception:
            continue
    return None, None


def lookup_vehicle_specs(
    vehicle_name: str,
    runner: Optional[GeminiInteractionsRunner] = None,
    use_live: bool = True,
    allow_network: bool = True,
) -> Dict[str, Any]:
    """Resolve fuel tank capacity (gal), typical MPG, and recommended octane for any vehicle."""
    cleaned = (vehicle_name or "BMW X3").strip()
    catalog_match = find_catalog_vehicle(cleaned)
    google_search_url = (
        "https://www.google.com/search?q="
        + urllib.parse.quote_plus(f"{cleaned} fuel tank capacity gallons specs")
    )
    fueleconomy_url = "https://www.fueleconomy.gov/feg/findacar.shtml"
    epa_exact_url: Optional[str] = None
    wiki_url: Optional[str] = None

    tank_gallons: Optional[float] = None
    typical_mpg: Optional[float] = catalog_match["mpg"] if catalog_match else None
    rec_octane: int = catalog_match["min_octane"] if catalog_match else 87
    source = "Verified Vehicle Catalog"
    source_url = fueleconomy_url
    note = ""
    web_fetched = False

    # 1. Try Gemini Google Search if configured
    if use_live and allow_network and runner is not None and runner.is_configured:
        try:
            gem = _lookup_via_gemini(cleaned, runner)
            if gem:
                tank_gallons = gem["tank_gallons"]
                if gem.get("typical_mpg"):
                    typical_mpg = gem["typical_mpg"]
                rec_octane = gem["recommended_min_octane"]
                source = gem["source"]
                source_url = gem["source_url"]
                note = gem["note"]
                web_fetched = True
        except Exception:
            pass

    # 2. Try direct public web lookup (Wikipedia + DuckDuckGo + Official EPA API) — no API key needed!
    if use_live and allow_network:
        epa_exact_url, epa_mpg = _lookup_epa_vehicle_page(cleaned)
        if epa_exact_url:
            fueleconomy_url = epa_exact_url
        if epa_mpg and typical_mpg is None:
            typical_mpg = epa_mpg

        if tank_gallons is None:
            gal, src_u, msg = _lookup_via_wikipedia_web(cleaned)
            if src_u and "wikipedia.org" in src_u:
                wiki_url = src_u
            if gal is None:
                gal, src_u, msg = _lookup_via_duckduckgo_web(cleaned)
            if gal is not None:
                tank_gallons = gal
                source = "Live Web Lookup (Wikipedia / EPA)"
                source_url = src_u or fueleconomy_url
                note = msg
                web_fetched = True

    # 3. Fallback to verified catalog or sensible SUV/sedan default
    if tank_gallons is None:
        if catalog_match:
            tank_gallons = float(catalog_match["tank_gallons"])
            typical_mpg = float(catalog_match["mpg"])
            rec_octane = int(catalog_match["min_octane"])
            source = "Verified Vehicle Catalog"
            source_url = epa_exact_url or fueleconomy_url
            note = (
                f"Matched {catalog_match['name']} ({catalog_match['category']}): "
                f"{tank_gallons:.1f} gal tank, ~{typical_mpg:.0f} MPG, min {rec_octane} octane."
            )
        else:
            tank_gallons = 16.5
            typical_mpg = typical_mpg or 28.0
            source = "Default Estimate (Edit Manually or Add Gemini Key)"
            source_url = epa_exact_url or google_search_url
            note = (
                f"Could not fetch live tank specs for '{cleaned}' — defaulted to 16.5 gal. "
                f"You can edit Tank (gal) & MPG directly or check specs online."
            )

    eff_mpg = float(typical_mpg or 28.0)
    full_range = round(tank_gallons * eff_mpg, 1)
    safe_interval = compute_safe_refuel_interval(tank_gallons, eff_mpg)

    verify_links: List[Dict[str, str]] = [
        {
            "label": "EPA Official Vehicle Specs" if epa_exact_url else "EPA FuelEconomy.gov",
            "url": fueleconomy_url,
        },
    ]
    if wiki_url:
        verify_links.append({"label": "Wikipedia Specs Page", "url": wiki_url})
    verify_links.append({"label": "Search Tank Specs on Google", "url": google_search_url})

    return {
        "vehicle_name": cleaned,
        "tank_gallons": round(float(tank_gallons), 1),
        "typical_mpg": round(eff_mpg, 1),
        "recommended_min_octane": rec_octane,
        "full_tank_range_miles": full_range,
        "safe_refuel_interval_miles": safe_interval,
        "web_fetched": web_fetched,
        "source": source,
        "source_url": source_url,
        "verify_links": verify_links,
        "note": note,
    }
