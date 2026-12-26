"""Real Official URL Sanitizer, Citation Matcher & Keyless OSM/Wikidata Link Resolver.

Ensures hotel, attraction, and restaurant links point to real, accurate official
websites instead of broken paths, hallucinated URLs, or irrelevant search pages.

Uses Python 3.9+ stdlib only (zero API key required).
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

USER_AGENT = "WaypointTripPlanner/1.0 (https://github.com/prajdheeraj/antigravity-skills)"

# Domains that should never be treated as a venue's own "Official Website"
BLOCKED_OFFICIAL_DOMAINS = {
    "vertexaisearch.cloud.google.com",
    "google.com",
    "www.google.com",
    "maps.google.com",
    "example.com",
    "www.example.com",
    "localhost",
    "127.0.0.1",
    "facebook.com",
    "www.facebook.com",
    "instagram.com",
    "www.instagram.com",
    "yelp.com",
    "www.yelp.com",
    "tripadvisor.com",
    "www.tripadvisor.com",
    "booking.com",
    "www.booking.com",
    "hotels.com",
    "www.hotels.com",
    "expedia.com",
    "www.expedia.com",
    "viator.com",
    "www.viator.com",
}

_OSM_CACHE: Dict[str, Dict[str, Optional[str]]] = {}


def clean_place_name(name: str) -> str:
    """Strip UI parentheticals like '(En-Route Detour)' or '(Amarillo Stopover Lunch)'."""
    raw = (name or "").strip()
    # Remove trailing parenthetical annotations we add for itinerary clarity
    cleaned = re.sub(
        r"\s*\((?:[^)]*(?:stopover|detour|lunch|dinner|formerly|en-route|house of eternal return|redmond/bellevue)[^)]*)\)\s*",
        " ",
        raw,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", cleaned).strip() or raw


def sanitize_url(url: Optional[str], allow_aggregators: bool = False) -> Optional[str]:
    """Validate and clean an HTTP(S) URL, rejecting malformed or redirect-wrapper links."""
    if not url or not isinstance(url, str):
        return None
    u = url.strip()
    if not u:
        return None
    if u.startswith("www."):
        u = "https://" + u
    try:
        parsed = urllib.parse.urlparse(u)
    except Exception:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    host = parsed.netloc.lower().split(":")[0]
    if "." not in host:
        return None
    if "vertexaisearch.cloud.google.com" in host:
        return None
    if not allow_aggregators and host in BLOCKED_OFFICIAL_DOMAINS:
        return None
    return u


def verify_url_reachable(url: str, timeout: float = 3.0) -> Tuple[bool, Optional[str]]:
    """Fast HTTP HEAD/GET check returning (is_ok, final_resolved_url)."""
    clean = sanitize_url(url, allow_aggregators=True)
    if not clean:
        return False, None
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    }
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(clean, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                code = getattr(resp, "status", 200)
                final_url = resp.geturl() or clean
                if 200 <= code < 400:
                    return True, final_url
        except urllib.error.HTTPError as exc:
            # 403/405/429 often indicate bot protection on a valid real site (e.g., Hilton/Hyatt/Cloudflare)
            if exc.code in (401, 403, 405, 429):
                return True, clean
            if exc.code == 404:
                return False, None
        except Exception:
            if method == "GET":
                return False, None
    return False, None


def match_citation_url(
    place_name: str,
    citations: Optional[List[Dict[str, str]]] = None,
) -> Optional[str]:
    """Match a place name against Gemini Google Search grounding citations for a verified official URL."""
    if not place_name or not citations:
        return None
    cleaned = clean_place_name(place_name).lower()
    tokens = [t for t in re.findall(r"[a-z0-9]+", cleaned) if len(t) >= 3 and t not in {"the", "and", "hotel", "cafe", "restaurant", "park", "museum", "inn"}]
    if not tokens:
        return None

    best_url = None
    best_score = 0
    for c in citations:
        url = sanitize_url(c.get("url"), allow_aggregators=False)
        if not url:
            continue
        title = (c.get("title") or "").lower()
        host = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        hay = f"{host} {title}"
        score = sum(2 if t in host else (1 if t in title else 0) for t in tokens)
        if score > best_score and score >= 2:
            best_score = score
            best_url = url
    return best_url


def resolve_place_via_osm(
    place_name: str,
    city_or_area: str,
    timeout: float = 3.5,
) -> Dict[str, Optional[str]]:
    """Look up a real venue's official website & address via OpenStreetMap Nominatim (free, zero API key)."""
    q_name = clean_place_name(place_name)
    cache_key = f"{q_name.lower()}|{(city_or_area or '').lower()}"
    if cache_key in _OSM_CACHE:
        return _OSM_CACHE[cache_key]

    result: Dict[str, Optional[str]] = {"website": None, "address": None, "osm_url": None}
    q = urllib.parse.quote(f"{q_name}, {city_or_area}".strip(", "))
    url = (
        f"https://nominatim.openstreetmap.org/search?q={q}"
        f"&format=jsonv2&extratags=1&addressdetails=1&limit=2"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            items = json.loads(resp.read().decode("utf-8", errors="ignore"))
        if isinstance(items, list) and items:
            top = items[0]
            ext = top.get("extratags") or {}
            raw_web = ext.get("website") or ext.get("contact:website") or ext.get("url")
            result["website"] = sanitize_url(raw_web, allow_aggregators=False)
            result["address"] = top.get("display_name")
            if top.get("osm_type") and top.get("osm_id"):
                result["osm_url"] = f"https://www.openstreetmap.org/{top['osm_type']}/{top['osm_id']}"
    except Exception:
        pass

    _OSM_CACHE[cache_key] = result
    return result


def enrich_items_with_verified_links(
    items: List[Dict[str, Any]],
    destination: str,
    citations: Optional[List[Dict[str, str]]] = None,
    url_field: str = "official_booking_url",
    allow_network: bool = False,
) -> List[Dict[str, Any]]:
    """Sanitize existing URLs, match grounded citations, and optionally resolve missing URLs via OSM."""
    out: List[Dict[str, Any]] = []
    for item in items or []:
        copy = dict(item)
        raw_u = copy.get(url_field) or copy.get("official_url") or copy.get("booking_url")
        valid_u = sanitize_url(raw_u, allow_aggregators=False)
        if not valid_u and citations:
            valid_u = match_citation_url(copy.get("name", ""), citations)
        if not valid_u and allow_network:
            place_city = copy.get("city") or copy.get("location") or destination
            osm = resolve_place_via_osm(copy.get("name", ""), place_city)
            if osm.get("website"):
                valid_u = osm["website"]
            if osm.get("address") and not copy.get("address"):
                copy["address"] = osm["address"]
        copy[url_field] = valid_u or ""
        out.append(copy)
    return out
