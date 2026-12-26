"""Date-aware availability checker and direct pre-filled booking link builder
for selected 3-star+ hotels, attractions/spots, and restaurants.

Prioritizes verified official websites and accurate, properly parameterized
deep links (never emitting fake OpenTable links for walk-in venues, wrong-city
searches for stopovers, or irrelevant paid tour links for free public parks).
"""

from __future__ import annotations

import urllib.parse
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from engine.gemini_client import GeminiInteractionsRunner
from engine.link_resolver import clean_place_name, sanitize_url

WEEKDAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


def parse_iso_date(date_str: Optional[str]) -> date:
    """Parse YYYY-MM-DD safely, falling back to today + 14 days."""
    if date_str:
        try:
            return datetime.strptime(date_str.strip()[:10], "%Y-%m-%d").date()
        except ValueError:
            pass
    return date.today() + timedelta(days=14)


def _google_maps_place_url(name: str, address_or_city: str = "") -> str:
    """Build an accurate Google Maps place URL using clean venue name + street address/city."""
    clean_name = clean_place_name(name)
    loc = (address_or_city or "").strip()
    if loc and loc.lower() not in clean_name.lower():
        q = f"{clean_name}, {loc}"
    else:
        q = clean_name or loc
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote_plus(q)


def build_hotel_booking_links(
    hotel_name: str,
    destination: str,
    checkin: date,
    checkout: date,
    travelers: int = 2,
    rooms: int = 1,
    official_url: Optional[str] = None,
    address: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Generate accurate direct official + properly parameterized live-rate booking links."""
    clean_name = clean_place_name(hotel_name)
    dest_clean = (destination or "").strip()
    ci = checkin.isoformat()
    co = checkout.isoformat()
    pax = max(1, int(travelers))
    rm = max(1, int(rooms))

    q_name_dest = f"{clean_name}, {dest_clean}".strip(", ")
    q_name_dest_enc = urllib.parse.quote_plus(q_name_dest)
    dest_enc = urllib.parse.quote_plus(dest_clean)
    name_enc = urllib.parse.quote_plus(clean_name)

    links: List[Dict[str, Any]] = []
    valid_official = sanitize_url(official_url, allow_aggregators=False)
    if valid_official:
        links.append({
            "provider": "Official Website",
            "label": "Book Direct (Official Site)",
            "url": valid_official,
            "primary": True,
            "verified_official": True,
        })

    # Booking.com pre-filled with exact hotel + city, check-in/out, adults & rooms
    links.append({
        "provider": "Booking.com",
        "label": f"Booking.com ({ci} → {co})",
        "url": (
            f"https://www.booking.com/searchresults.html?ss={q_name_dest_enc}"
            f"&checkin={ci}&checkout={co}&group_adults={pax}&no_rooms={rm}"
        ),
        "primary": not bool(valid_official),
        "verified_official": False,
    })

    # Google Hotels with explicit checkin/checkout/adults params (NOT stuffed inside q=)
    links.append({
        "provider": "Google Hotels",
        "label": "Google Hotels Live Rates",
        "url": (
            f"https://www.google.com/travel/hotels?q={q_name_dest_enc}"
            f"&checkin={ci}&checkout={co}&adults={pax}"
        ),
        "primary": False,
        "verified_official": False,
    })

    # Hotels.com with separate destination city + hotelName filter so geo lookup resolves cleanly
    links.append({
        "provider": "Hotels.com",
        "label": "Hotels.com Availability",
        "url": (
            f"https://www.hotels.com/Hotel-Search?destination={dest_enc}"
            f"&hotelName={name_enc}&startDate={ci}&endDate={co}&adults={pax}&rooms={rm}"
        ),
        "primary": False,
        "verified_official": False,
    })

    # Google Maps exact property card (live photos, address, phone & booking aggregator)
    links.append({
        "provider": "Google Maps",
        "label": "Google Maps (Exact Location)",
        "url": _google_maps_place_url(clean_name, address or dest_clean),
        "primary": False,
        "verified_official": False,
    })

    return links


def build_attraction_booking_links(
    spot_name: str,
    destination: str,
    target_date: date,
    official_booking_url: Optional[str] = None,
    secondary_official_url: Optional[str] = None,
    secondary_official_label: Optional[str] = None,
    address: Optional[str] = None,
    city_override: Optional[str] = None,
    ticket_estimate: float = 0.0,
    category: str = "",
) -> List[Dict[str, Any]]:
    """Generate accurate official ticket/park pages and exact Google Maps pin links."""
    clean_name = clean_place_name(spot_name)
    place_loc = (city_override or destination or "").strip()
    d_str = target_date.isoformat()

    links: List[Dict[str, Any]] = []
    valid_official = sanitize_url(official_booking_url, allow_aggregators=False)
    if valid_official:
        is_park_or_free = (ticket_estimate <= 0) or any(
            kw in (category or "").lower() for kw in ("scenic byway", "viewpoint", "stroll")
        )
        links.append({
            "provider": "Official Website",
            "label": "Official Visitor Info" if is_park_or_free else "Official Tickets / Passes",
            "url": valid_official,
            "primary": True,
            "verified_official": True,
        })

    valid_secondary = sanitize_url(secondary_official_url, allow_aggregators=False)
    if valid_secondary and valid_secondary != valid_official:
        links.append({
            "provider": "Official Info",
            "label": secondary_official_label or "Official Park / Schedule Page",
            "url": valid_secondary,
            "primary": False,
            "verified_official": True,
        })

    # Exact Google Maps pin for live hours, busyness, reviews & directions
    links.append({
        "provider": "Google Maps",
        "label": "Google Maps (Live Hours & Pin)",
        "url": _google_maps_place_url(clean_name, address or place_loc),
        "primary": not bool(valid_official),
        "verified_official": False,
    })

    # Only include Viator guided tours for paid cultural/museum attractions (not free parks/overlooks/ferries)
    cat_low = (category or "").lower()
    is_paid_tourable = (
        ticket_estimate > 10.0
        and not any(k in cat_low for k in ("ferry", "state park", "national park", "scenic byway", "viewpoint", "route gem"))
        and "nps.gov" not in (valid_official or "").lower()
        and "reserveamerica.com" not in (valid_official or "").lower()
    )
    if is_paid_tourable:
        q_enc = urllib.parse.quote_plus(f"{clean_name} {place_loc}".strip())
        links.append({
            "provider": "Viator",
            "label": f"Guided Tours ({d_str})",
            "url": f"https://www.viator.com/searchResults/all?text={q_enc}",
            "primary": False,
            "verified_official": False,
        })

    return links


def build_restaurant_links(
    restaurant_name: str,
    destination: str,
    official_url: Optional[str] = None,
    reservation_url: Optional[str] = None,
    yelp_url: Optional[str] = None,
    address: Optional[str] = None,
    city_override: Optional[str] = None,
    accepts_opentable: bool = False,
) -> List[Dict[str, Any]]:
    """Generate accurate official website, real reservation page, Google Maps & localized Yelp links."""
    clean_name = clean_place_name(restaurant_name)
    place_city = (city_override or destination or "").strip()

    links: List[Dict[str, Any]] = []
    valid_official = sanitize_url(official_url, allow_aggregators=False)
    if valid_official:
        links.append({
            "provider": "Official Website",
            "label": "Official Website & Menu",
            "url": valid_official,
            "primary": True,
            "verified_official": True,
        })

    valid_res = sanitize_url(reservation_url, allow_aggregators=True)
    if valid_res and valid_res != valid_official:
        links.append({
            "provider": "Reservations",
            "label": "Reserve a Table",
            "url": valid_res,
            "primary": not bool(valid_official),
            "verified_official": True,
        })
    elif accepts_opentable:
        q_ot = urllib.parse.quote_plus(f"{clean_name} {place_city}".strip())
        links.append({
            "provider": "OpenTable",
            "label": "Book on OpenTable",
            "url": f"https://www.opentable.com/s?term={q_ot}",
            "primary": not bool(valid_official),
            "verified_official": False,
        })

    # Google Maps exact restaurant card (always works with real hours, menu & call button!)
    links.append({
        "provider": "Google Maps",
        "label": "Google Maps (Hours, Menu & Directions)",
        "url": _google_maps_place_url(clean_name, address or place_city),
        "primary": not bool(valid_official) and not bool(valid_res),
        "verified_official": False,
    })

    # Direct Yelp page if known, else properly localized Yelp search with BOTH find_desc AND find_loc!
    valid_yelp = sanitize_url(yelp_url, allow_aggregators=True)
    if valid_yelp and "yelp.com" in valid_yelp.lower():
        links.append({
            "provider": "Yelp",
            "label": "Yelp Reviews (Direct Page)",
            "url": valid_yelp,
            "primary": False,
            "verified_official": True,
        })
    else:
        desc_enc = urllib.parse.quote_plus(clean_name)
        loc_enc = urllib.parse.quote_plus(place_city)
        links.append({
            "provider": "Yelp",
            "label": f"Yelp Reviews ({place_city or 'Local'})",
            "url": f"https://www.yelp.com/search?find_desc={desc_enc}&find_loc={loc_enc}",
            "primary": False,
            "verified_official": False,
        })

    return links


def check_hotel_availability(
    hotel: Dict[str, Any],
    destination: str,
    start_date: str,
    nights: int,
    travelers: int = 2,
    rooms: int = 1,
    runner: Optional[GeminiInteractionsRunner] = None,
    use_live: bool = False,
) -> Dict[str, Any]:
    """Check date-specific availability status and build booking links for a selected hotel."""
    checkin = parse_iso_date(start_date)
    checkout = checkin + timedelta(days=max(1, int(nights)))
    ci_day = WEEKDAY_NAMES[checkin.weekday()]
    co_day = WEEKDAY_NAMES[checkout.weekday()]

    stay_weekdays = [
        WEEKDAY_NAMES[(checkin + timedelta(days=offset)).weekday()]
        for offset in range(max(1, int(nights)))
    ]
    includes_weekend = any(d in ("Friday", "Saturday") for d in stay_weekdays)
    days_out = (checkin - date.today()).days

    if includes_weekend and days_out <= 21:
        status = "Limited / Peak Weekend"
        severity = "warn"
        advisory = (
            f"Your stay ({ci_day} {checkin.isoformat()} → {co_day} {checkout.isoformat()}) includes "
            f"weekend nights and is close to departure — book soon to secure heated-pool / free-parking room types."
        )
    elif includes_weekend:
        status = "Likely Available (Book Ahead for Weekend)"
        severity = "info"
        advisory = (
            f"Includes weekend night(s) ({checkin.isoformat()} → {checkout.isoformat()}). "
            f"Estimated ~${float(hotel.get('nightly_rate') or 180):.0f}/night before tax; verify live room inventory via the booking links below."
        )
    else:
        status = "Good Midweek Availability"
        severity = "good"
        advisory = (
            f"Midweek stay ({ci_day} {checkin.isoformat()} → {co_day} {checkout.isoformat()}) typically has strong room availability "
            f"and best rates (~${float(hotel.get('nightly_rate') or 180):.0f}/night)."
        )

    am = hotel.get("amenities") or {}
    links = build_hotel_booking_links(
        hotel_name=hotel.get("name", "Hotel"),
        destination=destination,
        checkin=checkin,
        checkout=checkout,
        travelers=travelers,
        rooms=rooms,
        official_url=hotel.get("official_booking_url") or hotel.get("booking_url") or hotel.get("official_url"),
        address=hotel.get("address"),
    )

    live_verification = None
    if use_live and runner is not None and runner.is_configured:
        live_verification = _live_verify_availability(
            runner=runner,
            item_type="hotel",
            name=hotel.get("name", "Hotel"),
            destination=destination,
            date_summary=f"check-in {checkin.isoformat()} to check-out {checkout.isoformat()} ({nights} nights, {travelers} guests, {rooms} room(s))",
        )
        if live_verification:
            status = live_verification.get("status") or status
            advisory = live_verification.get("summary") or advisory
            valid_live_u = sanitize_url(live_verification.get("official_url"), allow_aggregators=False)
            if valid_live_u:
                links.insert(0, {
                    "provider": "Verified Official Link",
                    "label": "Direct Booking Page (Live Verified)",
                    "url": valid_live_u,
                    "primary": True,
                    "verified_official": True,
                })

    return {
        "item_type": "hotel",
        "name": hotel.get("name", "Hotel"),
        "checkin_date": checkin.isoformat(),
        "checkout_date": checkout.isoformat(),
        "date_label": f"{ci_day[:3]}, {checkin.strftime('%b %d, %Y')} → {co_day[:3]}, {checkout.strftime('%b %d, %Y')} ({nights}n)",
        "travelers": travelers,
        "rooms": rooms,
        "status": status,
        "severity": severity,
        "advisory": advisory,
        "estimated_nightly_rate": float(hotel.get("nightly_rate") or 180.0),
        "amenity_checks": {
            "heated_pool": am.get("heated_pool", "Verify heated pool schedule"),
            "free_parking": am.get("free_parking", "Verify free parking"),
            "dining": am.get("dining", "Free breakfast / on-site restaurant"),
            "free_wifi": am.get("free_wifi", "Free Wi-Fi"),
        },
        "booking_links": links,
        "live_checked": bool(live_verification),
        "live_citations": (live_verification or {}).get("citations", []),
    }


def check_attraction_availability(
    spot: Dict[str, Any],
    destination: str,
    target_date_str: str,
    scheduled_day_num: Optional[int] = None,
    trip_start_date: Optional[str] = None,
    trip_days: int = 4,
    runner: Optional[GeminiInteractionsRunner] = None,
    use_live: bool = False,
) -> Dict[str, Any]:
    """Check day-of-week operating hours, timed-entry status & booking links for an attraction."""
    target_dt = parse_iso_date(target_date_str)
    weekday = WEEKDAY_NAMES[target_dt.weekday()]

    closed_days = [str(d).strip().lower() for d in (spot.get("closed_days") or [])]
    is_closed = weekday.lower() in closed_days
    hours_text = spot.get("hours") or "Typically open 9:00 AM – 5:00 PM (verify holiday hours)"
    timed_entry = bool(spot.get("timed_entry_required", False))
    advance_note = spot.get("booking_note") or ""
    ticket_est = float(spot.get("ticket_estimate") or 0.0)

    alternate_open_day = None
    if is_closed and trip_start_date:
        start_dt = parse_iso_date(trip_start_date)
        for offset in range(max(1, int(trip_days))):
            cand = start_dt + timedelta(days=offset)
            cand_wd = WEEKDAY_NAMES[cand.weekday()]
            if cand_wd.lower() not in closed_days:
                alternate_open_day = f"Day {offset + 1} ({cand_wd[:3]}, {cand.strftime('%b %d')})"
                break

    if is_closed:
        status = f"Closed on {weekday}s"
        severity = "danger"
        advisory = (
            f"{spot.get('name')} is normally closed on {weekday}s ({hours_text}). "
            + (f"Recommend moving this visit to {alternate_open_day}." if alternate_open_day else "Pick another day of your trip.")
        )
    elif timed_entry and weekday in ("Friday", "Saturday", "Sunday"):
        status = f"Open {weekday} · Timed Entry Required (High Demand)"
        severity = "warn"
        advisory = (
            f"Open {hours_text}. Weekend timed-entry tickets frequently sell out ahead of time — "
            f"{advance_note or 'reserve your time slot online before departure.'}"
        )
    elif timed_entry:
        status = f"Open {weekday} · Advance Timed Entry Recommended"
        severity = "info"
        advisory = f"Open {hours_text}. {advance_note or 'Reserve timed-entry tickets online to skip the gate line.'}"
    elif ticket_est > 0:
        status = f"Open {weekday} · Tickets / Day Pass Available"
        severity = "good"
        advisory = f"Open {hours_text}. Est. ~${ticket_est:.0f}/person. {advance_note or 'Online advance pass recommended on weekends.'}"
    else:
        status = f"Open {weekday} · Free / Open Access"
        severity = "good"
        advisory = f"Open {hours_text}. Free public access — {advance_note or 'no advance ticket required.'}"

    links = build_attraction_booking_links(
        spot_name=spot.get("name", "Attraction"),
        destination=destination,
        target_date=target_dt,
        official_booking_url=spot.get("official_booking_url") or spot.get("booking_url"),
        secondary_official_url=spot.get("secondary_official_url"),
        secondary_official_label=spot.get("secondary_official_label"),
        address=spot.get("address"),
        city_override=spot.get("city"),
        ticket_estimate=ticket_est,
        category=spot.get("category", ""),
    )

    live_verification = None
    if use_live and runner is not None and runner.is_configured:
        live_verification = _live_verify_availability(
            runner=runner,
            item_type="attraction",
            name=spot.get("name", "Attraction"),
            destination=spot.get("city") or destination,
            date_summary=f"{weekday}, {target_dt.isoformat()}",
        )
        if live_verification:
            status = live_verification.get("status") or status
            advisory = live_verification.get("summary") or advisory
            if live_verification.get("hours"):
                hours_text = live_verification["hours"]
            valid_live_u = sanitize_url(live_verification.get("official_url"), allow_aggregators=False)
            if valid_live_u:
                links.insert(0, {
                    "provider": "Verified Official Link",
                    "label": "Official Booking Page (Live Verified)",
                    "url": valid_live_u,
                    "primary": True,
                    "verified_official": True,
                })

    return {
        "item_type": "attraction",
        "name": spot.get("name", "Attraction"),
        "scheduled_day": scheduled_day_num,
        "target_date": target_dt.isoformat(),
        "weekday": weekday,
        "date_label": f"{weekday[:3]}, {target_dt.strftime('%b %d, %Y')}",
        "is_open": not is_closed,
        "hours": hours_text,
        "timed_entry_required": timed_entry,
        "ticket_estimate": ticket_est,
        "status": status,
        "severity": severity,
        "advisory": advisory,
        "alternate_open_day": alternate_open_day,
        "booking_links": links,
        "live_checked": bool(live_verification),
        "live_citations": (live_verification or {}).get("citations", []),
    }


def _live_verify_availability(
    runner: GeminiInteractionsRunner,
    item_type: str,
    name: str,
    destination: str,
    date_summary: str,
) -> Optional[Dict[str, Any]]:
    """Use Gemini Interactions API + Google Search to verify live hours, closures & official booking URL."""
    schema = {
        "type": "object",
        "properties": {
            "status": {"type": "string"},
            "hours": {"type": "string"},
            "summary": {"type": "string"},
            "official_url": {"type": "string"},
        },
        "required": ["status", "summary"],
    }
    prompt = (
        f"Check live operating status, availability, any seasonal closure/maintenance, opening hours, and the "
        f"official booking/tickets URL for {item_type} '{name}' in {destination} for {date_summary}. "
        f"Keep summary concise (1-2 sentences). Only return official_url if verified directly in search results."
    )
    try:
        data, citations = runner.run_json_agent(
            system_instruction=(
                "You are a live travel availability verifier. Use Google Search to confirm whether the "
                "hotel or attraction is open on the requested date(s), whether timed-entry tickets or early "
                "reservations are required, and provide the exact verified official website URL (never guess)."
            ),
            user_prompt=prompt,
            json_schema=schema,
            use_google_search=True,
        )
        data["citations"] = citations
        return data
    except Exception:
        return None
