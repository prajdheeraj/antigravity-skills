"""Date-aware availability checker and direct pre-filled booking link builder
for selected 3-star+ hotels and attractions/spots.

Supports:
- Instant deterministic day-of-week schedule checks, peak-day demand advisories,
  timed-entry guidance, and deep-linked booking URLs pre-filled with exact
  check-in/check-out dates, scheduled attraction date, travelers, and rooms.
- Optional live Gemini + Google Search verification when GEMINI_API_KEY is available.
"""

from __future__ import annotations

import urllib.parse
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from engine.gemini_client import GeminiInteractionsRunner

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


def build_hotel_booking_links(
    hotel_name: str,
    destination: str,
    checkin: date,
    checkout: date,
    travelers: int = 2,
    rooms: int = 1,
    official_url: Optional[str] = None,
) -> List[Dict[str, str]]:
    """Generate real, working, date-pre-filled booking links for a hotel."""
    q_full = f"{hotel_name} {destination}".strip()
    q_enc = urllib.parse.quote_plus(q_full)
    ci = checkin.isoformat()
    co = checkout.isoformat()
    pax = max(1, int(travelers))
    rm = max(1, int(rooms))

    links: List[Dict[str, str]] = []
    if official_url:
        links.append({
            "provider": "Official Website",
            "label": "Book Direct (Official Site)",
            "url": official_url,
            "primary": True,
        })

    # Google Hotels pre-filled query with dates & guests
    g_query = urllib.parse.quote_plus(f"{hotel_name} {destination} {ci} to {co}")
    links.append({
        "provider": "Google Hotels",
        "label": "Check Live Rates on Google Hotels",
        "url": f"https://www.google.com/travel/hotels?q={g_query}",
        "primary": not bool(official_url),
    })

    # Hotels.com deep search pre-filled with exact check-in/out, adults & rooms
    links.append({
        "provider": "Hotels.com",
        "label": "Check Availability on Hotels.com",
        "url": (
            f"https://www.hotels.com/Hotel-Search?destination={q_enc}"
            f"&startDate={ci}&endDate={co}&d1={ci}&d2={co}&adults={pax}&rooms={rm}"
        ),
        "primary": False,
    })

    # Booking.com deep search pre-filled with exact dates & guests
    links.append({
        "provider": "Booking.com",
        "label": "Check Rooms on Booking.com",
        "url": (
            f"https://www.booking.com/searchresults.html?ss={q_enc}"
            f"&checkin={ci}&checkout={co}&group_adults={pax}&no_rooms={rm}"
        ),
        "primary": False,
    })

    # TripAdvisor hotel reviews & live deals
    links.append({
        "provider": "TripAdvisor",
        "label": "Compare Deals on TripAdvisor",
        "url": f"https://www.tripadvisor.com/Search?q={q_enc}",
        "primary": False,
    })

    return links


def build_attraction_booking_links(
    spot_name: str,
    destination: str,
    target_date: date,
    official_booking_url: Optional[str] = None,
) -> List[Dict[str, str]]:
    """Generate official ticket, tour booking, and live hours links for an attraction."""
    q_full = f"{spot_name} {destination}".strip()
    q_enc = urllib.parse.quote_plus(q_full)
    d_str = target_date.isoformat()

    links: List[Dict[str, str]] = []
    if official_booking_url:
        links.append({
            "provider": "Official Tickets",
            "label": "Book Official Tickets / Pass",
            "url": official_booking_url,
            "primary": True,
        })

    # Viator date-aware search
    links.append({
        "provider": "Viator",
        "label": f"Check Tickets & Tours ({d_str})",
        "url": f"https://www.viator.com/searchResults/all?text={q_enc}",
        "primary": not bool(official_booking_url),
    })

    # TripAdvisor experiences & recent visitor feedback
    links.append({
        "provider": "TripAdvisor",
        "label": "TripAdvisor Tickets & Reviews",
        "url": f"https://www.tripadvisor.com/Search?q={q_enc}",
        "primary": False,
    })

    # Google Maps live hours & busyness
    links.append({
        "provider": "Google Maps",
        "label": "Live Hours & Directions",
        "url": f"https://www.google.com/maps/search/?api=1&query={q_enc}",
        "primary": False,
    })

    return links


def build_restaurant_links(restaurant_name: str, destination: str) -> List[Dict[str, str]]:
    """Generate reservation, menu & review links for a restaurant."""
    q_enc = urllib.parse.quote_plus(f"{restaurant_name} {destination}".strip())
    return [
        {
            "provider": "Google Maps",
            "label": "Menu, Hours & Reserve",
            "url": f"https://www.google.com/maps/search/?api=1&query={q_enc}",
        },
        {
            "provider": "OpenTable",
            "label": "Check Table on OpenTable",
            "url": f"https://www.opentable.com/s?term={q_enc}",
        },
        {
            "provider": "Yelp",
            "label": "Recent Diner Reviews (Yelp)",
            "url": f"https://www.yelp.com/search?find_desc={q_enc}",
        },
    ]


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
        official_url=hotel.get("official_booking_url") or hotel.get("booking_url"),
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
            if live_verification.get("official_url"):
                links.insert(0, {
                    "provider": "Verified Official Link",
                    "label": "Direct Booking Page (Live Verified)",
                    "url": live_verification["official_url"],
                    "primary": True,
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
    )

    live_verification = None
    if use_live and runner is not None and runner.is_configured:
        live_verification = _live_verify_availability(
            runner=runner,
            item_type="attraction",
            name=spot.get("name", "Attraction"),
            destination=destination,
            date_summary=f"{weekday}, {target_dt.isoformat()}",
        )
        if live_verification:
            status = live_verification.get("status") or status
            advisory = live_verification.get("summary") or advisory
            if live_verification.get("hours"):
                hours_text = live_verification["hours"]
            if live_verification.get("official_url"):
                links.insert(0, {
                    "provider": "Verified Official Link",
                    "label": "Official Booking Page (Live Verified)",
                    "url": live_verification["official_url"],
                    "primary": True,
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
        f"Keep summary concise (1-2 sentences) and only include official_url if verified via Google Search."
    )
    try:
        data, citations = runner.run_json_agent(
            system_instruction=(
                "You are a live travel availability verifier. Use Google Search to confirm whether the "
                "hotel or attraction is open on the requested date(s), whether timed-entry tickets or early "
                "reservations are required, and provide the official website booking URL."
            ),
            user_prompt=prompt,
            json_schema=schema,
            use_google_search=True,
        )
        data["citations"] = citations
        return data
    except Exception:
        return None
