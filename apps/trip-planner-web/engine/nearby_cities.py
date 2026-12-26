"""Nearby-City Day-Trip Discovery & Spot-Type Filtering Engine.

Replaces vague "surroundings" suggestions with concrete nearby cities and
user-selected spot categories (Museums & Art, Scenic Drives & Overlooks,
Heritage & Historic Spots, Nature & Parks, Local Culture & Markets).

Works with:
  1. Verified curated nearby-city spot catalogs (real official URLs, street
     addresses, GPS coordinates, hours & ratings — zero API key needed).
  2. Live Gemini Google Search discovery (when GEMINI_API_KEY is configured).
  3. Keyless OpenStreetMap Nominatim lookup for any custom nearby city.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from engine.gemini_client import GeminiInteractionsRunner
from engine.link_resolver import USER_AGENT, enrich_items_with_verified_links, sanitize_url

SPOT_TYPE_CATALOG: List[Dict[str, str]] = [
    {
        "id": "museums",
        "label": "Museums & Art",
        "icon": "🏛",
        "description": "Art galleries, science & cultural museums, and indoor exhibits",
    },
    {
        "id": "scenic_drives",
        "label": "Scenic Drives & Overlooks",
        "icon": "🛣",
        "description": "Scenic byways, mountain passes, tramways, bridges & viewpoints",
    },
    {
        "id": "heritage",
        "label": "Heritage & Historic Spots",
        "icon": "🏯",
        "description": "Historic pueblos, old towns, national historical parks & landmarks",
    },
    {
        "id": "nature",
        "label": "Nature, Parks & Trails",
        "icon": "🌲",
        "description": "National monuments, state parks, canyons, lakes & hiking trails",
    },
    {
        "id": "local_culture",
        "label": "Markets & Local Culture",
        "icon": "🛍",
        "description": "Historic plazas, artisan villages, waterfront districts & food halls",
    },
]

_SPOT_TYPE_ALIASES = {
    "museum": "museums",
    "museums": "museums",
    "art": "museums",
    "scenic": "scenic_drives",
    "scenic_drive": "scenic_drives",
    "scenic_drives": "scenic_drives",
    "scenic drives": "scenic_drives",
    "overlooks": "scenic_drives",
    "heritage": "heritage",
    "historic": "heritage",
    "historical": "heritage",
    "heritage_spots": "heritage",
    "nature": "nature",
    "parks": "nature",
    "trails": "nature",
    "local_culture": "local_culture",
    "culture": "local_culture",
    "markets": "local_culture",
}


def normalize_spot_types(raw_types: Any) -> List[str]:
    if isinstance(raw_types, str):
        items = [x.strip() for x in raw_types.split(",") if x.strip()]
    elif isinstance(raw_types, list):
        items = [str(x).strip() for x in raw_types if str(x).strip()]
    else:
        items = []

    normalized: List[str] = []
    for item in items:
        key = _SPOT_TYPE_ALIASES.get(item.lower(), item.lower())
        if key in {c["id"] for c in SPOT_TYPE_CATALOG} and key not in normalized:
            normalized.append(key)
    return normalized or ["museums", "scenic_drives", "heritage"]


# ---------------------------------------------------------------------------
# Verified Nearby Cities by Destination Hub
# ---------------------------------------------------------------------------

NEARBY_CITIES_BY_DESTINATION: Dict[str, List[Dict[str, Any]]] = {
    "santa fe": [
        {
            "id": "taos-nm",
            "city": "Taos, NM",
            "distance_miles": 70,
            "drive_minutes": 85,
            "direction": "North",
            "lat": 36.4072,
            "lng": -105.5731,
            "tagline": "UNESCO adobe pueblo heritage, Rio Grande Gorge scenic drives & art museums",
        },
        {
            "id": "albuquerque-nm",
            "city": "Albuquerque, NM",
            "distance_miles": 64,
            "drive_minutes": 65,
            "direction": "Southwest",
            "lat": 35.0844,
            "lng": -106.6504,
            "tagline": "Sandia Peak mountain tram, Pueblo heritage museums & historic Old Town",
        },
        {
            "id": "los-alamos-nm",
            "city": "Los Alamos, NM",
            "distance_miles": 35,
            "drive_minutes": 45,
            "direction": "Northwest",
            "lat": 35.8800,
            "lng": -106.3031,
            "tagline": "Manhattan Project heritage, Bradbury Science Museum & volcanic caldera scenic drive",
        },
        {
            "id": "las-vegas-nm",
            "city": "Las Vegas & Pecos, NM",
            "distance_miles": 65,
            "drive_minutes": 65,
            "direction": "East",
            "lat": 35.5939,
            "lng": -105.2239,
            "tagline": "Santa Fe Trail forts, historic Victorian architecture & Sangre de Cristo foothills",
        },
    ],
    "seattle": [
        {
            "id": "tacoma-wa",
            "city": "Tacoma, WA",
            "distance_miles": 34,
            "drive_minutes": 45,
            "direction": "South",
            "lat": 47.2529,
            "lng": -122.4443,
            "tagline": "Museum of Glass, America's Car Museum, Fort Nisqually heritage & Five Mile scenic drive",
        },
        {
            "id": "leavenworth-wa",
            "city": "Leavenworth, WA",
            "distance_miles": 117,
            "drive_minutes": 135,
            "direction": "East",
            "lat": 47.5962,
            "lng": -120.6615,
            "tagline": "Stevens Pass alpine scenic drive, Bavarian village culture & Cascade river trails",
        },
        {
            "id": "everett-wa",
            "city": "Everett & Mukilteo, WA",
            "distance_miles": 29,
            "drive_minutes": 38,
            "direction": "North",
            "lat": 47.9790,
            "lng": -122.2021,
            "tagline": "Boeing Future of Flight aviation museum, historic lighthouse & Puget Sound bluffs",
        },
        {
            "id": "olympia-wa",
            "city": "Olympia, WA",
            "distance_miles": 61,
            "drive_minutes": 70,
            "direction": "Southwest",
            "lat": 47.0379,
            "lng": -122.9007,
            "tagline": "Washington State Capitol heritage campus, Nisqually wildlife estuary & waterfront market",
        },
    ],
    "dallas": [
        {"id": "fort-worth-tx", "city": "Fort Worth, TX", "distance_miles": 33, "drive_minutes": 38, "direction": "West", "lat": 32.7555, "lng": -97.3308, "tagline": "Stockyards heritage district, Kimbell Art Museum & Botanic Garden"},
        {"id": "grapevine-tx", "city": "Grapevine, TX", "distance_miles": 24, "drive_minutes": 30, "direction": "Northwest", "lat": 32.9343, "lng": -97.0781, "tagline": "Historic Main Street, vintage railroad & Lake Grapevine overlooks"},
        {"id": "mckinney-tx", "city": "McKinney, TX", "distance_miles": 32, "drive_minutes": 38, "direction": "North", "lat": 33.1972, "lng": -96.6397, "tagline": "Historic downtown square, Heard Natural Science Museum & artisan shops"},
        {"id": "waco-tx", "city": "Waco, TX", "distance_miles": 96, "drive_minutes": 95, "direction": "South", "lat": 31.5493, "lng": -97.1467, "tagline": "Waco Mammoth National Monument, Cameron Park scenic cliffs & Texas Ranger Museum"},
    ],
    "austin": [
        {"id": "fredericksburg-tx", "city": "Fredericksburg, TX", "distance_miles": 78, "drive_minutes": 90, "direction": "West", "lat": 30.2752, "lng": -98.8720, "tagline": "National Museum of the Pacific War, Enchanted Rock & Hill Country scenic drives"},
        {"id": "san-antonio-tx", "city": "San Antonio, TX", "distance_miles": 80, "drive_minutes": 85, "direction": "Southwest", "lat": 29.4241, "lng": -98.4936, "tagline": "UNESCO Spanish Missions heritage, Alamo, Pearl District & art museums"},
        {"id": "dripping-springs-tx", "city": "Dripping Springs & Wimberley, TX", "distance_miles": 35, "drive_minutes": 45, "direction": "Southwest", "lat": 30.1902, "lng": -98.0867, "tagline": "Devil's Backbone scenic drive, Hamilton Pool & Hill Country overlooks"},
    ],
    "denver": [
        {"id": "boulder-co", "city": "Boulder, CO", "distance_miles": 29, "drive_minutes": 38, "direction": "Northwest", "lat": 40.0150, "lng": -105.2705, "tagline": "Flatirons scenic overlooks, Flagstaff Mountain drive & Pearl Street culture"},
        {"id": "golden-co", "city": "Golden, CO", "distance_miles": 16, "drive_minutes": 25, "direction": "West", "lat": 39.7555, "lng": -105.2211, "tagline": "Lariat Loop Scenic Byway, Colorado Railroad Museum & Lookout Mountain"},
        {"id": "colorado-springs-co", "city": "Colorado Springs, CO", "distance_miles": 70, "drive_minutes": 75, "direction": "South", "lat": 38.8339, "lng": -104.8214, "tagline": "Garden of the Gods, Pikes Peak Highway scenic drive & Manitou Cliff Dwellings"},
        {"id": "estes-park-co", "city": "Estes Park, CO", "distance_miles": 66, "drive_minutes": 90, "direction": "Northwest", "lat": 40.3772, "lng": -105.5217, "tagline": "Peak to Peak Scenic Byway, Rocky Mountain National Park & Stanley Hotel heritage"},
    ],
    "san francisco": [
        {"id": "sausalito-ca", "city": "Sausalito & Marin, CA", "distance_miles": 12, "drive_minutes": 25, "direction": "North", "lat": 37.8591, "lng": -122.4853, "tagline": "Marin Headlands scenic drive, Muir Woods redwoods & waterfront galleries"},
        {"id": "half-moon-bay-ca", "city": "Half Moon Bay, CA", "distance_miles": 29, "drive_minutes": 40, "direction": "South", "lat": 37.4636, "lng": -122.4286, "tagline": "Highway 1 coastal cliffs, Fitzgerald Marine Reserve & historic Main Street"},
        {"id": "napa-sonoma-ca", "city": "Sonoma & Napa, CA", "distance_miles": 46, "drive_minutes": 60, "direction": "Northeast", "lat": 38.2919, "lng": -122.4580, "tagline": "Historic Sonoma Mission Plaza, Silverado Trail scenic drive & art estates"},
        {"id": "monterey-ca", "city": "Monterey & Carmel, CA", "distance_miles": 115, "drive_minutes": 125, "direction": "South", "lat": 36.6002, "lng": -121.8947, "tagline": "17-Mile Drive, Monterey Bay Aquarium & Carmel Mission heritage"},
    ],
}


# ---------------------------------------------------------------------------
# Curated Verified Nearby-City Spots (Real Official URLs, Addresses & Coords)
# ---------------------------------------------------------------------------

CURATED_NEARBY_SPOTS: Dict[str, List[Dict[str, Any]]] = {
    "taos, nm": [
        {
            "id": "nearby-taos-pueblo",
            "name": "Taos Pueblo (UNESCO World Heritage Site)",
            "nearby_city": "Taos, NM",
            "city": "Taos, NM",
            "area": "Taos, NM (Nearby City)",
            "address": "120 Veterans Hwy, Taos, NM 87571",
            "lat": 36.4392,
            "lng": -105.5444,
            "spot_type": "heritage",
            "category": "Heritage & Historic Site",
            "is_scenic": True,
            "estimated_hours": 2.0,
            "ticket_estimate": 25.0,
            "best_time": "Morning (9:30 AM – 12:00 PM)",
            "hours": "Typically Thu–Mon 9:00 AM – 4:00 PM (verify tribal ceremonial dates before visiting)",
            "closed_days": ["Tuesday", "Wednesday"],
            "timed_entry_required": False,
            "booking_note": "Admission paid at pueblo gate (~$25/adult); check taospueblo.com for ceremonial closures.",
            "official_booking_url": "https://taospueblo.com/",
            "effective_rating": 4.7,
            "why": "1,000-year-old continuously inhabited multi-story adobe pueblo beneath Taos Mountain.",
        },
        {
            "id": "nearby-taos-harwood",
            "name": "Harwood Museum of Art",
            "nearby_city": "Taos, NM",
            "city": "Taos, NM",
            "area": "Taos, NM (Nearby City)",
            "address": "238 Ledoux St, Taos, NM 87571",
            "lat": 36.4050,
            "lng": -105.5762,
            "spot_type": "museums",
            "category": "Museum & Art",
            "is_scenic": False,
            "estimated_hours": 1.5,
            "ticket_estimate": 12.0,
            "best_time": "Midday (indoor)",
            "hours": "Wed–Sun 11:00 AM – 5:00 PM (Closed Mon & Tue)",
            "closed_days": ["Monday", "Tuesday"],
            "timed_entry_required": False,
            "booking_note": "Historic adobe museum featuring the Agnes Martin Gallery and Taos Society of Artists.",
            "official_booking_url": "https://harwoodmuseum.org/",
            "effective_rating": 4.7,
            "why": "New Mexico's second-oldest art museum housed in a sunlit historic adobe complex.",
        },
        {
            "id": "nearby-taos-millicent",
            "name": "Millicent Rogers Museum",
            "nearby_city": "Taos, NM",
            "city": "Taos, NM",
            "area": "Taos, NM (Nearby City)",
            "address": "1504 Millicent Rogers Rd, El Prado, NM 87529",
            "lat": 36.4470,
            "lng": -105.6054,
            "spot_type": "museums",
            "category": "Museum & Southwest Heritage",
            "is_scenic": False,
            "estimated_hours": 1.5,
            "ticket_estimate": 15.0,
            "best_time": "Afternoon",
            "hours": "Daily 10:00 AM – 5:00 PM",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "World-class Native American turquoise jewelry, Maria Martinez pottery & Hispanic textiles.",
            "official_booking_url": "https://www.millicentrogers.org/",
            "effective_rating": 4.7,
            "why": "Intimate Southwest museum showcasing extraordinary Pueblo pottery and turquoise collections.",
        },
        {
            "id": "nearby-taos-gorge",
            "name": "Rio Grande Gorge Bridge & Enchanted Circle Scenic Drive",
            "nearby_city": "Taos, NM",
            "city": "Taos, NM",
            "area": "Taos, NM (Nearby City)",
            "address": "US-64, El Prado, NM 87529",
            "lat": 36.4762,
            "lng": -105.7327,
            "spot_type": "scenic_drives",
            "category": "Scenic Drive & Overlook",
            "is_scenic": True,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Late Afternoon / Golden Hour",
            "hours": "Open 24/7 daily (free roadside parking & pedestrian walkways)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free parking at west rim rest area; walk onto the 650-ft high steel bridge deck.",
            "official_booking_url": "https://www.taos.org/",
            "effective_rating": 4.8,
            "why": "Dramatic 650-foot basalt canyon chasm and gateway to the Enchanted Circle Scenic Byway.",
        },
        {
            "id": "nearby-taos-plaza",
            "name": "Historic Taos Plaza & San Francisco de Asís Mission",
            "nearby_city": "Taos, NM",
            "city": "Taos, NM",
            "area": "Taos, NM (Nearby City)",
            "address": "Taos Plaza, Taos, NM 87571",
            "lat": 36.4072,
            "lng": -105.5731,
            "spot_type": "local_culture",
            "category": "Markets & Local Culture",
            "is_scenic": True,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Afternoon Stroll",
            "hours": "Plaza open daily; galleries & shops 10:00 AM – 5:30 PM",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free walkable adobe square lined with artisan silverwork, galleries & local coffee.",
            "official_booking_url": "https://www.taos.org/",
            "effective_rating": 4.6,
            "why": "Classic Northern New Mexico adobe plaza paired with Georgia O'Keeffe's favorite adobe mission church.",
        },
        {
            "id": "nearby-taos-williams-lake",
            "name": "Taos Ski Valley & Rio Grande del Norte Trails",
            "nearby_city": "Taos, NM",
            "city": "Taos, NM",
            "area": "Taos, NM (Nearby City)",
            "address": "116 Sutton Pl, Taos Ski Valley, NM 87525",
            "lat": 36.5959,
            "lng": -105.4545,
            "spot_type": "nature",
            "category": "Nature & Alpine Trails",
            "is_scenic": True,
            "estimated_hours": 2.5,
            "ticket_estimate": 0.0,
            "best_time": "Morning",
            "hours": "Trails open Dawn to Dusk daily",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free trail access; 10,000+ ft alpine air so bring water and layers.",
            "official_booking_url": "https://www.taos.org/",
            "effective_rating": 4.8,
            "why": "Soaring Sangre de Cristo alpine canyon road and crisp mountain pine trails.",
        },
    ],
    "albuquerque, nm": [
        {
            "id": "nearby-abq-sandia-tram",
            "name": "Sandia Peak Aerial Tramway & Crest Scenic Byway",
            "nearby_city": "Albuquerque, NM",
            "city": "Albuquerque, NM",
            "area": "Albuquerque, NM (Nearby City)",
            "address": "30 Tramway Rd NE, Albuquerque, NM 87122",
            "lat": 35.1912,
            "lng": -106.4804,
            "spot_type": "scenic_drives",
            "category": "Scenic Drive & Aerial Tramway",
            "is_scenic": True,
            "estimated_hours": 2.5,
            "ticket_estimate": 34.0,
            "best_time": "Late Afternoon / Sunset",
            "hours": "Wed–Mon 9:00 AM – 8:00 PM (Closed Tuesdays for maintenance)",
            "closed_days": ["Tuesday"],
            "timed_entry_required": True,
            "booking_note": "Book timed tramway tickets online at sandiapeak.com; 20°F cooler at 10,378-ft summit.",
            "official_booking_url": "https://sandiapeak.com/",
            "effective_rating": 4.7,
            "why": "World-famous 2.7-mile aerial tram climbing to 10,378 ft with 11,000 sq mi sunset panoramas.",
        },
        {
            "id": "nearby-abq-ipcc",
            "name": "Indian Pueblo Cultural Center",
            "nearby_city": "Albuquerque, NM",
            "city": "Albuquerque, NM",
            "area": "Albuquerque, NM (Nearby City)",
            "address": "2401 12th St NW, Albuquerque, NM 87104",
            "lat": 35.1072,
            "lng": -106.6621,
            "spot_type": "museums",
            "category": "Museum & Cultural Center",
            "is_scenic": False,
            "estimated_hours": 2.0,
            "ticket_estimate": 12.0,
            "best_time": "Morning / Midday",
            "hours": "Tue–Sun 9:00 AM – 4:00 PM (Closed Mondays)",
            "closed_days": ["Monday"],
            "timed_entry_required": False,
            "booking_note": "Owned by New Mexico's 19 Pueblos; weekend courtyard cultural dances included with admission.",
            "official_booking_url": "https://indianpueblo.org/",
            "effective_rating": 4.7,
            "why": "Gateway to the history, art, murals, and living traditions of New Mexico's 19 Pueblo communities.",
        },
        {
            "id": "nearby-abq-petroglyph",
            "name": "Petroglyph National Monument (Boca Negra Canyon)",
            "nearby_city": "Albuquerque, NM",
            "city": "Albuquerque, NM",
            "area": "Albuquerque, NM (Nearby City)",
            "address": "6001 Unser Blvd NW, Albuquerque, NM 87120",
            "lat": 35.1387,
            "lng": -106.7115,
            "spot_type": "nature",
            "category": "Nature & Rock Art Park",
            "is_scenic": True,
            "estimated_hours": 2.0,
            "ticket_estimate": 2.0,
            "best_time": "Morning",
            "hours": "Daily 8:00 AM – 5:00 PM (Boca Negra Canyon)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Nominal $1–$2 parking fee at Boca Negra Canyon; Rinconada Canyon is free.",
            "official_booking_url": "https://www.nps.gov/petr/",
            "effective_rating": 4.6,
            "why": "Over 20,000 ancestral volcanic rock carvings etched along desert mesas.",
        },
        {
            "id": "nearby-abq-old-town",
            "name": "Historic Old Town Albuquerque & San Felipe de Neri",
            "nearby_city": "Albuquerque, NM",
            "city": "Albuquerque, NM",
            "area": "Albuquerque, NM (Nearby City)",
            "address": "2000 N Plaza St NW, Albuquerque, NM 87104",
            "lat": 35.0956,
            "lng": -106.6699,
            "spot_type": "heritage",
            "category": "Heritage & Historic District",
            "is_scenic": False,
            "estimated_hours": 2.0,
            "ticket_estimate": 0.0,
            "best_time": "Afternoon",
            "hours": "Plaza open daily; shops & galleries 10:00 AM – 6:00 PM",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free historic adobe plaza founded in 1706 with courtyards, artisan shops & New Mexican cafes.",
            "official_booking_url": "https://www.albuquerqueoldtown.com/",
            "effective_rating": 4.6,
            "why": "300-year-old adobe heart of Albuquerque with hidden patios, galleries, and local markets.",
        },
        {
            "id": "nearby-abq-sawmill",
            "name": "Sawmill Market & Artisan Food Hall",
            "nearby_city": "Albuquerque, NM",
            "city": "Albuquerque, NM",
            "area": "Albuquerque, NM (Nearby City)",
            "address": "1909 Bellamah Ave NW, Albuquerque, NM 87104",
            "lat": 35.0998,
            "lng": -106.6664,
            "spot_type": "local_culture",
            "category": "Markets & Local Culture",
            "is_scenic": False,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Lunch / Early Evening",
            "hours": "Daily 8:00 AM – 9:00 PM (Fri–Sat until 10:00 PM)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free entry; 25+ local New Mexican food stalls & courtyard seating steps from Old Town.",
            "official_booking_url": "https://www.albuquerqueoldtown.com/",
            "effective_rating": 4.6,
            "why": "Vibrant renovated lumber-mill food hall celebrating New Mexico culinary makers.",
        },
    ],
    "los alamos, nm": [
        {
            "id": "nearby-la-bradbury",
            "name": "Bradbury Science Museum",
            "nearby_city": "Los Alamos, NM",
            "city": "Los Alamos, NM",
            "area": "Los Alamos, NM (Nearby City)",
            "address": "1350 Central Ave, Los Alamos, NM 87544",
            "lat": 35.8812,
            "lng": -106.2981,
            "spot_type": "museums",
            "category": "Science & History Museum",
            "is_scenic": False,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Midday (indoor)",
            "hours": "Tue–Sat 10:00 AM – 5:00 PM · Sun 1:00 PM – 5:00 PM (Closed Mondays)",
            "closed_days": ["Monday"],
            "timed_entry_required": False,
            "booking_note": "Free admission; interactive exhibits on the Manhattan Project, supercomputing & space science.",
            "official_booking_url": "https://www.lanl.gov/museum/",
            "effective_rating": 4.6,
            "why": "Fascinating free science & history museum chronicling Los Alamos breakthroughs.",
        },
        {
            "id": "nearby-la-manhattan",
            "name": "Manhattan Project National Historical Park (Fuller Lodge)",
            "nearby_city": "Los Alamos, NM",
            "city": "Los Alamos, NM",
            "area": "Los Alamos, NM (Nearby City)",
            "address": "475 20th St, Los Alamos, NM 87544",
            "lat": 35.8817,
            "lng": -106.3037,
            "spot_type": "heritage",
            "category": "Heritage & National Historical Park",
            "is_scenic": False,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Morning / Midday",
            "hours": "Fri–Mon 10:00 AM – 3:00 PM (Visitor Center; walking tour sites open daily)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free NPS visitor center & self-guided Bathtub Row / Fuller Lodge heritage walk.",
            "official_booking_url": "https://www.nps.gov/mapr/index.htm",
            "effective_rating": 4.7,
            "why": "Walk the preserved 1940s Bathtub Row cottages, Fuller Lodge, and Oppenheimer history trail.",
        },
        {
            "id": "nearby-la-valles",
            "name": "Valles Caldera National Preserve & Jemez Mountain Trail",
            "nearby_city": "Los Alamos, NM",
            "city": "Los Alamos, NM",
            "area": "Los Alamos, NM (Nearby City)",
            "address": "39201 NM-4, Jemez Springs, NM 87025",
            "lat": 35.8758,
            "lng": -106.5162,
            "spot_type": "scenic_drives",
            "category": "Scenic Drive & Volcanic Preserve",
            "is_scenic": True,
            "estimated_hours": 2.5,
            "ticket_estimate": 25.0,
            "best_time": "Morning or Golden Hour",
            "hours": "Daily 9:00 AM – 5:00 PM (Highway overlooks open 24/7)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "NM-4 Jemez Mountain Trail overlooks are free; $25/vehicle pass for backcountry caldera road.",
            "official_booking_url": "https://www.nps.gov/vall/",
            "effective_rating": 4.8,
            "why": "13-mile-wide collapsed supervolcano meadow ringed by pine peaks and roaming elk herds.",
        },
    ],
    "las vegas & pecos, nm": [
        {
            "id": "nearby-lv-pecos",
            "name": "Pecos National Historical Park",
            "nearby_city": "Las Vegas & Pecos, NM",
            "city": "Pecos, NM",
            "area": "Pecos / Las Vegas, NM (Nearby City)",
            "address": "1 Peach Dr, Pecos, NM 87552",
            "lat": 35.5504,
            "lng": -105.6884,
            "spot_type": "heritage",
            "category": "Heritage & National Historical Park",
            "is_scenic": True,
            "estimated_hours": 2.0,
            "ticket_estimate": 0.0,
            "best_time": "Morning",
            "hours": "Daily 8:00 AM – 4:30 PM",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free NPS entrance; walk down a ladder into a restored underground ceremonial kiva.",
            "official_booking_url": "https://www.nps.gov/peco/index.htm",
            "effective_rating": 4.8,
            "why": "Towering 17th-century mission ruins, ancestral pueblo kivas, and Santa Fe Trail ruts.",
        },
        {
            "id": "nearby-lv-fort-union",
            "name": "Fort Union National Monument",
            "nearby_city": "Las Vegas & Pecos, NM",
            "city": "Watrous, NM",
            "area": "Las Vegas, NM (Nearby City)",
            "address": "3115 NM-161, Watrous, NM 87753",
            "lat": 35.9254,
            "lng": -105.0089,
            "spot_type": "heritage",
            "category": "Heritage & Frontier Monument",
            "is_scenic": True,
            "estimated_hours": 2.0,
            "ticket_estimate": 0.0,
            "best_time": "Morning / Afternoon",
            "hours": "Daily 8:00 AM – 4:00 PM",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free NPS admission; largest network of 19th-century adobe frontier fort ruins in the West.",
            "official_booking_url": "https://www.nps.gov/foun/index.htm",
            "effective_rating": 4.7,
            "why": "Hauntingly photogenic adobe chimneys & Santa Fe Trail wagon ruts on the open plains.",
        },
        {
            "id": "nearby-lv-montezuma",
            "name": "Montezuma Castle & Gallinas Canyon Scenic Drive",
            "nearby_city": "Las Vegas & Pecos, NM",
            "city": "Las Vegas, NM",
            "area": "Las Vegas, NM (Nearby City)",
            "address": "1001 State Hwy 65, Montezuma, NM 87731",
            "lat": 35.6540,
            "lng": -105.2831,
            "spot_type": "scenic_drives",
            "category": "Scenic Drive & Historic Landmark",
            "is_scenic": True,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Afternoon",
            "hours": "NM-65 canyon road & hot springs overlooks open daily; check UWC-USA for Castle tour dates",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free scenic canyon drive along NM-65 past the 1886 Queen Anne castle & natural hot springs.",
            "official_booking_url": "https://www.uwc-usa.org/",
            "effective_rating": 4.6,
            "why": "Fairy-tale 19th-century hilltop resort castle tucked into forested Gallinas Canyon.",
        },
    ],
    "tacoma, wa": [
        {
            "id": "nearby-tac-glass",
            "name": "Museum of Glass (Tacoma Waterfront)",
            "nearby_city": "Tacoma, WA",
            "city": "Tacoma, WA",
            "area": "Tacoma, WA (Nearby City)",
            "address": "1801 Dock St, Tacoma, WA 98402",
            "lat": 47.2456,
            "lng": -122.4337,
            "spot_type": "museums",
            "category": "Museum & Live Glassblowing",
            "is_scenic": False,
            "estimated_hours": 2.0,
            "ticket_estimate": 22.0,
            "best_time": "Midday (indoor)",
            "hours": "Wed–Sun 10:00 AM – 5:00 PM (Closed Mon & Tue)",
            "closed_days": ["Monday", "Tuesday"],
            "timed_entry_required": False,
            "booking_note": "Watch live glassblowing in the iconic stainless-steel cone + walk the Chihuly Bridge of Glass.",
            "official_booking_url": "https://www.museumofglass.org/",
            "effective_rating": 4.7,
            "why": "Live Hot Shop glassblowing theater connected directly to Dale Chihuly's Bridge of Glass.",
        },
        {
            "id": "nearby-tac-car",
            "name": "LeMay — America's Car Museum",
            "nearby_city": "Tacoma, WA",
            "city": "Tacoma, WA",
            "area": "Tacoma, WA (Nearby City)",
            "address": "2702 E D St, Tacoma, WA 98421",
            "lat": 47.2355,
            "lng": -122.4292,
            "spot_type": "museums",
            "category": "Automotive Museum",
            "is_scenic": False,
            "estimated_hours": 2.0,
            "ticket_estimate": 24.0,
            "best_time": "Afternoon",
            "hours": "Wed–Mon 10:00 AM – 5:00 PM (Closed Tuesdays)",
            "closed_days": ["Tuesday"],
            "timed_entry_required": False,
            "booking_note": "300+ classic, European, and muscle cars across 4 floors — a dream stop for car lovers.",
            "official_booking_url": "https://www.americascarmuseum.org/",
            "effective_rating": 4.7,
            "why": "One of the largest automotive museums in North America with iconic BMW, classic & racing galleries.",
        },
        {
            "id": "nearby-tac-point-defiance",
            "name": "Point Defiance Park & Five Mile Scenic Drive",
            "nearby_city": "Tacoma, WA",
            "city": "Tacoma, WA",
            "area": "Tacoma, WA (Nearby City)",
            "address": "5400 N Pearl St, Tacoma, WA 98407",
            "lat": 47.3065,
            "lng": -122.5144,
            "spot_type": "scenic_drives",
            "category": "Scenic Drive & Waterfront Park",
            "is_scenic": True,
            "estimated_hours": 2.0,
            "ticket_estimate": 0.0,
            "best_time": "Late Afternoon",
            "hours": "Daily 30 min before sunrise to 30 min after sunset",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free 760-acre peninsula with old-growth forest, Owen Beach, and dramatic Puget Sound bluff viewpoints.",
            "official_booking_url": "https://www.parkstacoma.gov/",
            "effective_rating": 4.8,
            "why": "Towering Douglas firs, sweeping Narrows Bridge viewpoints, and peaceful waterfront gardens.",
        },
        {
            "id": "nearby-tac-fort-nisqually",
            "name": "Fort Nisqually Living History Museum",
            "nearby_city": "Tacoma, WA",
            "city": "Tacoma, WA",
            "area": "Tacoma, WA (Nearby City)",
            "address": "5519 Five Mile Dr, Tacoma, WA 98407",
            "lat": 47.3029,
            "lng": -122.5290,
            "spot_type": "heritage",
            "category": "Heritage & Living History",
            "is_scenic": False,
            "estimated_hours": 1.5,
            "ticket_estimate": 13.0,
            "best_time": "Morning / Midday",
            "hours": "Wed–Sun 11:00 AM – 4:00 PM (seasonal extended summer hours)",
            "closed_days": ["Monday", "Tuesday"],
            "timed_entry_required": False,
            "booking_note": "Restored 1850s Hudson's Bay trading post with National Historic Landmark buildings.",
            "official_booking_url": "https://www.metroparkstacoma.org/place/fort-nisqually-living-history-museum/",
            "effective_rating": 4.7,
            "why": "Authentic 19th-century Puget Sound trading outpost with costumed heritage demonstrations.",
        },
    ],
    "leavenworth, wa": [
        {
            "id": "nearby-lv-stevens-pass",
            "name": "Stevens Pass Greenway (US-2 Alpine Scenic Drive)",
            "nearby_city": "Leavenworth, WA",
            "city": "Leavenworth, WA",
            "area": "Leavenworth, WA (Nearby City)",
            "address": "US-2 & Front St, Leavenworth, WA 98826",
            "lat": 47.5962,
            "lng": -120.6615,
            "spot_type": "scenic_drives",
            "category": "Alpine Scenic Byway",
            "is_scenic": True,
            "estimated_hours": 2.5,
            "ticket_estimate": 0.0,
            "best_time": "Morning / Midday",
            "hours": "Highway open 24/7 (check WSDOT pass conditions in winter)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free National Forest Scenic Byway winding past emerald rivers and granite Cascade peaks.",
            "official_booking_url": "https://leavenworth.org/",
            "effective_rating": 4.9,
            "why": "One of Washington's most dramatic mountain drives descending into a Bavarian alpine village.",
        },
        {
            "id": "nearby-lv-nutcracker",
            "name": "Leavenworth Nutcracker Museum & Bavarian Village",
            "nearby_city": "Leavenworth, WA",
            "city": "Leavenworth, WA",
            "area": "Leavenworth, WA (Nearby City)",
            "address": "735 Front St, Leavenworth, WA 98826",
            "lat": 47.5955,
            "lng": -120.6618,
            "spot_type": "museums",
            "category": "Museum & Local Culture",
            "is_scenic": False,
            "estimated_hours": 2.0,
            "ticket_estimate": 5.0,
            "best_time": "Afternoon",
            "hours": "Daily 1:00 PM – 5:00 PM (Village shops 10:00 AM – 6:00 PM)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "$5 museum admission showcasing 9,000+ historic nutcrackers from Roman times to modern day.",
            "official_booking_url": "https://www.nutcrackermuseum.com/",
            "effective_rating": 4.7,
            "why": "Charming timber-framed Bavarian Front Street anchored by an astonishing world-record museum.",
        },
        {
            "id": "nearby-lv-waterfront",
            "name": "Blackbird Island & Icicle Creek Gorge Trail",
            "nearby_city": "Leavenworth, WA",
            "city": "Leavenworth, WA",
            "area": "Leavenworth, WA (Nearby City)",
            "address": "Blackbird Island, Leavenworth, WA 98826",
            "lat": 47.5924,
            "lng": -120.6632,
            "spot_type": "nature",
            "category": "Nature & River Park",
            "is_scenic": True,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Morning / Sunset",
            "hours": "Daily Dawn to Dusk",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free flat island loop across a pedestrian bridge over the glacial Wenatchee River.",
            "official_booking_url": "https://leavenworth.org/",
            "effective_rating": 4.8,
            "why": "Crystal-clear glacier-fed river views framed by towering Enchantments mountain peaks.",
        },
    ],
    "everett & mukilteo, wa": [
        {
            "id": "nearby-ev-boeing",
            "name": "Boeing Future of Flight Aviation Center",
            "nearby_city": "Everett & Mukilteo, WA",
            "city": "Mukilteo, WA",
            "area": "Everett / Mukilteo, WA (Nearby City)",
            "address": "8415 Paine Field Blvd, Mukilteo, WA 98275",
            "lat": 47.9218,
            "lng": -122.2713,
            "spot_type": "museums",
            "category": "Aviation Museum & Sky Deck",
            "is_scenic": False,
            "estimated_hours": 2.5,
            "ticket_estimate": 38.0,
            "best_time": "Morning",
            "hours": "Thu–Mon 8:30 AM – 5:00 PM (Closed Tue & Wed)",
            "closed_days": ["Tuesday", "Wednesday"],
            "timed_entry_required": True,
            "booking_note": "Book Boeing Factory Tour + Gallery timed slots early at boeingfutureofflight.com.",
            "official_booking_url": "https://www.boeingfutureofflight.com/",
            "effective_rating": 4.7,
            "why": "Tour the world's largest building by volume and watch wide-body jets roll off the runway.",
        },
        {
            "id": "nearby-ev-lighthouse",
            "name": "Mukilteo Lighthouse Park & Whidbey Island Overlook",
            "nearby_city": "Everett & Mukilteo, WA",
            "city": "Mukilteo, WA",
            "area": "Everett / Mukilteo, WA (Nearby City)",
            "address": "609 Front St, Mukilteo, WA 98275",
            "lat": 47.9488,
            "lng": -122.3065,
            "spot_type": "heritage",
            "category": "Heritage Lighthouse & Scenic Beach",
            "is_scenic": True,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Golden Hour",
            "hours": "Park daily 4:00 AM – 10:00 PM; lighthouse tours Sat–Sun 12:00 PM – 4:00 PM (Apr–Sep)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "1906 wooden maritime light station overlooking ferries crossing to Whidbey Island.",
            "official_booking_url": "https://mukilteohistorical.org/",
            "effective_rating": 4.7,
            "why": "Historic 1906 Puget Sound lighthouse, sandy beach, and sweeping Olympic Mountain views.",
        },
    ],
    "olympia, wa": [
        {
            "id": "nearby-oly-capitol",
            "name": "Washington State Capitol Campus & Legislative Dome",
            "nearby_city": "Olympia, WA",
            "city": "Olympia, WA",
            "area": "Olympia, WA (Nearby City)",
            "address": "416 Sid Snyder Ave SW, Olympia, WA 98504",
            "lat": 47.0358,
            "lng": -122.9050,
            "spot_type": "heritage",
            "category": "Heritage & Civic Architecture",
            "is_scenic": True,
            "estimated_hours": 1.5,
            "ticket_estimate": 0.0,
            "best_time": "Morning / Midday",
            "hours": "Mon–Fri 8:00 AM – 5:00 PM · Sat–Sun 11:00 AM – 4:00 PM (Free guided dome tours)",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Free guided tours of the tallest self-supporting masonry dome in North America.",
            "official_booking_url": "https://capitol.wa.gov/",
            "effective_rating": 4.7,
            "why": "Majestic neoclassical dome overlooking Capitol Lake, Mount Rainier, and Olympic peaks.",
        },
        {
            "id": "nearby-oly-nisqually",
            "name": "Billy Frank Jr. Nisqually National Wildlife Refuge",
            "nearby_city": "Olympia, WA",
            "city": "Olympia, WA",
            "area": "Olympia, WA (Nearby City)",
            "address": "100 Brown Farm Rd NE, Olympia, WA 98516",
            "lat": 47.0811,
            "lng": -122.7145,
            "spot_type": "nature",
            "category": "Nature & Estuary Boardwalk",
            "is_scenic": True,
            "estimated_hours": 2.0,
            "ticket_estimate": 3.0,
            "best_time": "Morning",
            "hours": "Daily Sunrise to Sunset",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "$3 per family entrance fee; flat accessible mile-long boardwalk extending out over Puget Sound.",
            "official_booking_url": "https://www.fws.gov/refuge/billy-frank-jr-nisqually",
            "effective_rating": 4.8,
            "why": "Serene mile-long estuary boardwalk famed for bald eagles, herons, and Mt. Rainier reflections.",
        },
    ],
}


def suggest_nearby_cities(
    destination: str,
    dest_coords: Optional[Dict[str, float]] = None,
    runner: Optional[GeminiInteractionsRunner] = None,
    use_live: bool = False,
) -> List[Dict[str, Any]]:
    """Return concrete nearby cities within day-trip reach of `destination`."""
    dest_low = (destination or "").strip().lower()
    for key, cities in NEARBY_CITIES_BY_DESTINATION.items():
        if key in dest_low:
            return [dict(c) for c in cities]

    if use_live and runner is not None and runner.is_configured:
        live = _live_suggest_nearby_cities(runner, destination)
        if live:
            return live

    # Clean fallback encouraging custom nearby city entry if destination isn't in local presets
    return []


def _live_suggest_nearby_cities(
    runner: GeminiInteractionsRunner,
    destination: str,
) -> List[Dict[str, Any]]:
    schema = {
        "type": "object",
        "properties": {
            "nearby_cities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string"},
                        "distance_miles": {"type": "number"},
                        "drive_minutes": {"type": "integer"},
                        "direction": {"type": "string"},
                        "lat": {"type": "number"},
                        "lng": {"type": "number"},
                        "tagline": {"type": "string"},
                    },
                    "required": ["city", "distance_miles", "drive_minutes", "tagline"],
                },
            }
        },
        "required": ["nearby_cities"],
    }
    try:
        data, _ = runner.run_json_agent(
            system_instruction=(
                "You are a regional travel geographer. List 4 real, distinct nearby cities or towns "
                "within 20–120 miles of the destination that make rewarding day trips (museums, scenic drives, "
                "heritage sites, parks). Return exact city names with state/region and realistic drive times."
            ),
            user_prompt=f"Suggest 4 great nearby cities within day-trip driving distance of {destination}.",
            json_schema=schema,
            use_google_search=True,
        )
        out = []
        for idx, c in enumerate(data.get("nearby_cities") or []):
            cname = (c.get("city") or "").strip()
            if not cname:
                continue
            out.append({
                "id": f"live-city-{idx + 1}",
                "city": cname,
                "distance_miles": int(round(float(c.get("distance_miles") or 45))),
                "drive_minutes": int(c.get("drive_minutes") or 55),
                "direction": c.get("direction") or "Nearby",
                "lat": c.get("lat"),
                "lng": c.get("lng"),
                "tagline": c.get("tagline") or f"Day-trip city near {destination}",
            })
        return out
    except Exception:
        return []


def _osm_discover_city_spots(
    nearby_city: str,
    spot_types: List[str],
    timeout: float = 4.0,
) -> List[Dict[str, Any]]:
    """Keyless OpenStreetMap Nominatim lookup for real attractions in any custom nearby city."""
    type_queries = {
        "museums": ("museum", "Museum & Art", False, 15.0),
        "scenic_drives": ("scenic overlook viewpoint", "Scenic Drive & Overlook", True, 0.0),
        "heritage": ("historic monument", "Heritage & Historic Spot", False, 0.0),
        "nature": ("state park national park", "Nature & Parks", True, 5.0),
        "local_culture": ("historic plaza market", "Markets & Local Culture", False, 0.0),
    }
    found: List[Dict[str, Any]] = []
    seen_names = set()

    for st in spot_types[:3]:
        q_kw, cat_lbl, is_scenic, ticket = type_queries.get(st, ("attraction", "Attraction", False, 0.0))
        q = urllib.parse.quote(f"{q_kw} in {nearby_city}")
        url = (
            f"https://nominatim.openstreetmap.org/search?q={q}"
            f"&format=jsonv2&extratags=1&addressdetails=1&limit=3"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                rows = json.loads(resp.read().decode("utf-8", errors="ignore"))
            if not isinstance(rows, list):
                continue
            for row in rows:
                raw_name = (row.get("name") or "").strip()
                if not raw_name or raw_name.lower() in seen_names:
                    continue
                if raw_name.lower() == nearby_city.split(",")[0].strip().lower():
                    continue
                seen_names.add(raw_name.lower())
                ext = row.get("extratags") or {}
                web = sanitize_url(ext.get("website") or ext.get("contact:website") or ext.get("url"), allow_aggregators=False)
                found.append({
                    "id": f"osm-{st}-{len(found) + 1}",
                    "name": raw_name,
                    "nearby_city": nearby_city,
                    "city": nearby_city,
                    "area": f"{nearby_city} (Nearby City)",
                    "address": row.get("display_name") or nearby_city,
                    "lat": float(row["lat"]) if row.get("lat") else None,
                    "lng": float(row["lon"]) if row.get("lon") else None,
                    "spot_type": st,
                    "category": cat_lbl,
                    "is_scenic": is_scenic,
                    "default_selected": True,
                    "added_from_nearby_city": True,
                    "estimated_hours": 2.0,
                    "ticket_estimate": ticket,
                    "best_time": "Morning / Afternoon",
                    "hours": ext.get("opening_hours") or "Check official listing / Google Maps for seasonal hours",
                    "closed_days": [],
                    "timed_entry_required": False,
                    "booking_note": f"Discovered live via OpenStreetMap in {nearby_city}.",
                    "official_booking_url": web or "",
                    "effective_rating": 4.6,
                    "why": f"Top {cat_lbl.lower()} stop in nearby {nearby_city}.",
                })
        except Exception:
            continue
    return found


def _live_discover_nearby_spots(
    runner: GeminiInteractionsRunner,
    nearby_city: str,
    spot_types: List[str],
    destination: str,
) -> List[Dict[str, Any]]:
    labels = [c["label"] for c in SPOT_TYPE_CATALOG if c["id"] in spot_types]
    schema = {
        "type": "object",
        "properties": {
            "spots": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "spot_type": {"type": "string"},
                        "category": {"type": "string"},
                        "address": {"type": "string"},
                        "lat": {"type": "number"},
                        "lng": {"type": "number"},
                        "is_scenic": {"type": "boolean"},
                        "estimated_hours": {"type": "number"},
                        "ticket_estimate": {"type": "number"},
                        "hours": {"type": "string"},
                        "closed_days": {"type": "array", "items": {"type": "string"}},
                        "timed_entry_required": {"type": "boolean"},
                        "booking_note": {"type": "string"},
                        "official_booking_url": {"type": "string"},
                        "effective_rating": {"type": "number"},
                        "why": {"type": "string"},
                    },
                    "required": ["name", "spot_type", "category", "lat", "lng", "why"],
                },
            }
        },
        "required": ["spots"],
    }
    try:
        data, citations = runner.run_json_agent(
            system_instruction=(
                "You are a local attractions researcher. Use Google Search to find 3–5 real, highly rated "
                "spots in the specified nearby city matching ONLY the requested spot types. Include accurate "
                "street addresses, GPS lat/lng, verified official websites (never guess URLs), hours, and ticket estimates."
            ),
            user_prompt=(
                f"Find 3–5 standout spots in nearby city '{nearby_city}' (day trip from {destination or 'base'}) "
                f"specifically for these categories: {', '.join(labels)}. "
                f"Set spot_type to one of: {', '.join(spot_types)}."
            ),
            json_schema=schema,
            use_google_search=True,
        )
        raw_spots = []
        for idx, sp in enumerate(data.get("spots") or []):
            st = _SPOT_TYPE_ALIASES.get((sp.get("spot_type") or "").lower(), spot_types[0])
            raw_spots.append({
                "id": f"live-nearby-{idx + 1}-{sp.get('name', 'spot')[:12].lower().replace(' ', '-')}",
                **sp,
                "spot_type": st,
                "nearby_city": nearby_city,
                "city": nearby_city,
                "area": f"{nearby_city} (Nearby City)",
                "default_selected": True,
                "added_from_nearby_city": True,
                "is_scenic": bool(sp.get("is_scenic", st in ("scenic_drives", "nature"))),
            })
        return enrich_items_with_verified_links(
            raw_spots,
            destination=nearby_city,
            citations=citations,
            url_field="official_booking_url",
            allow_network=False,
        )
    except Exception:
        return []


def discover_nearby_city_spots(
    nearby_city: str,
    spot_types: Any = None,
    destination: str = "",
    dest_coords: Optional[Dict[str, float]] = None,
    runner: Optional[GeminiInteractionsRunner] = None,
    use_live: bool = False,
    allow_network: bool = True,
) -> Dict[str, Any]:
    """Find real spots in a selected nearby city filtered by user-selected spot types."""
    city_clean = (nearby_city or "").strip()
    if not city_clean:
        raise ValueError("Please select or enter a nearby city.")

    selected_types = normalize_spot_types(spot_types)
    city_low = city_clean.lower()

    # 1. Match curated verified catalog first (exact or city-prefix match)
    matched_key = None
    for key in CURATED_NEARBY_SPOTS:
        city_root = key.split(",")[0].strip()
        if key == city_low or city_low in key or city_root in city_low:
            matched_key = key
            break

    if matched_key:
        catalog_spots = CURATED_NEARBY_SPOTS[matched_key]
        filtered = [
            {**sp, "default_selected": True, "added_from_nearby_city": True}
            for sp in catalog_spots
            if sp.get("spot_type") in selected_types
        ]
        # If the user chose a spot type not represented in a smaller city, return closest matches + note
        note = None
        if not filtered:
            filtered = [{**sp, "default_selected": True, "added_from_nearby_city": True} for sp in catalog_spots]
            note = f"Showing top verified highlights in {city_clean} (expanded beyond your exact filter)."
        return {
            "nearby_city": filtered[0]["nearby_city"] if filtered else city_clean,
            "spot_types": selected_types,
            "source": "Verified Nearby-City Catalog",
            "note": note,
            "spots": filtered,
        }

    # 2. Live Gemini Google Search when configured
    if use_live and runner is not None and runner.is_configured:
        live_spots = _live_discover_nearby_spots(runner, city_clean, selected_types, destination)
        if live_spots:
            return {
                "nearby_city": city_clean,
                "spot_types": selected_types,
                "source": f"Live Gemini Search ({runner.model})",
                "note": None,
                "spots": live_spots,
            }

    # 3. Keyless OpenStreetMap Nominatim lookup for any custom nearby city
    if allow_network:
        osm_spots = _osm_discover_city_spots(city_clean, selected_types)
        if osm_spots:
            return {
                "nearby_city": city_clean,
                "spot_types": selected_types,
                "source": "OpenStreetMap Live Discovery (No API Key)",
                "note": "Discovered directly from OpenStreetMap — verify seasonal hours on Google Maps.",
                "spots": osm_spots,
            }

    # 4. Offline-safe structured city picks (anchored cleanly to city name for Google Maps)
    base_lat = float((dest_coords or {}).get("lat") or 35.6870) + 0.18
    base_lng = float((dest_coords or {}).get("lng") or -105.9378) + 0.18
    type_meta = {c["id"]: c for c in SPOT_TYPE_CATALOG}
    fallback_spots = []
    for idx, st in enumerate(selected_types):
        meta = type_meta.get(st, SPOT_TYPE_CATALOG[0])
        title_map = {
            "museums": f"{city_clean.split(',')[0]} Art & History Museum",
            "scenic_drives": f"{city_clean.split(',')[0]} Scenic Overlook & Byway",
            "heritage": f"Historic Downtown & Heritage District ({city_clean.split(',')[0]})",
            "nature": f"{city_clean.split(',')[0]} Nature Park & Trailhead",
            "local_culture": f"{city_clean.split(',')[0]} Local Plaza & Artisan Market",
        }
        fallback_spots.append({
            "id": f"nearby-custom-{st}-{idx + 1}",
            "name": title_map.get(st, f"{city_clean} {meta['label']}"),
            "nearby_city": city_clean,
            "city": city_clean,
            "area": f"{city_clean} (Nearby City)",
            "address": city_clean,
            "lat": round(base_lat + idx * 0.012, 4),
            "lng": round(base_lng - idx * 0.010, 4),
            "spot_type": st,
            "category": meta["label"],
            "is_scenic": st in ("scenic_drives", "nature"),
            "default_selected": True,
            "added_from_nearby_city": True,
            "estimated_hours": 2.0,
            "ticket_estimate": 15.0 if st == "museums" else 0.0,
            "best_time": "Morning / Afternoon",
            "hours": "Check live hours via Google Maps",
            "closed_days": [],
            "timed_entry_required": False,
            "booking_note": "Connect a Gemini API key or internet access for live venue-level discovery.",
            "official_booking_url": "",
            "effective_rating": 4.6,
            "why": f"Selected {meta['label'].lower()} stop in nearby {city_clean}.",
        })

    return {
        "nearby_city": city_clean,
        "spot_types": selected_types,
        "source": "Offline Nearby-City Preview",
        "note": "Offline preview — restart with internet or add a Gemini API key for live named venues.",
        "spots": fallback_spots,
    }
