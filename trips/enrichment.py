"""
Post-processing and enrichment helpers for generated TripItinerarySchema payloads:
1. Haversine leg distance, duration, travel mode, and per-day totals from coordinates.
2. Origin + destination heroGallery deduplication and heroImage backward-compatibility sync.
3. Per-trip imageUrl deduplication, irrelevant stock-photo keyword filtering,
   imageAlt fallback generation, and enriched image search query templates.
4. Valid IATA airport code resolution and fake-code normalization (e.g. KER -> COK, TAI -> TPE).
"""
import math
import re
from typing import Optional, Tuple

from .schemas import TripItinerarySchema

# Keywords that indicate irrelevant stock imagery (e.g., moving boxes for "Check-in & Refresh").
BLOCKED_IMAGE_KEYWORDS = (
    "cardboard",
    "boxes",
    "warehouse",
    "shipping",
    "office",
    "document",
    "placeholder",
)

# Haversine road/transit multipliers and realistic average speeds (km/h).
TRAVEL_MODE_CONFIG = {
    "walking": {"multiplier": 1.25, "speed_kmh": 4.8},
    "transit": {"multiplier": 1.40, "speed_kmh": 20.0},
    "driving": {"multiplier": 1.30, "speed_kmh": 32.0},
}

# Region/city -> (valid IATA code, representative city name).
IATA_LOOKUP: dict[str, Tuple[str, str]] = {
    "kerala": ("COK", "Kochi"),
    "kochi": ("COK", "Kochi"),
    "cochin": ("COK", "Kochi"),
    "kannur": ("CNN", "Kannur"),
    "trivandrum": ("TRV", "Thiruvananthapuram"),
    "thiruvananthapuram": ("TRV", "Thiruvananthapuram"),
    "kozhikode": ("CCJ", "Kozhikode"),
    "calicut": ("CCJ", "Kozhikode"),
    "bangalore": ("BLR", "Bengaluru"),
    "bengaluru": ("BLR", "Bengaluru"),
    "mumbai": ("BOM", "Mumbai"),
    "delhi": ("DEL", "New Delhi"),
    "new delhi": ("DEL", "New Delhi"),
    "chennai": ("MAA", "Chennai"),
    "hyderabad": ("HYD", "Hyderabad"),
    "kolkata": ("CCU", "Kolkata"),
    "goa": ("GOI", "Goa"),
    "jaipur": ("JAI", "Jaipur"),
    "taiwan": ("TPE", "Taipei"),
    "taipei": ("TPE", "Taipei"),
    "kaohsiung": ("KHH", "Kaohsiung"),
    "japan": ("HND", "Tokyo"),
    "tokyo": ("HND", "Tokyo"),
    "osaka": ("KIX", "Osaka"),
    "kyoto": ("KIX", "Osaka"),
    "france": ("CDG", "Paris"),
    "paris": ("CDG", "Paris"),
    "netherlands": ("AMS", "Amsterdam"),
    "amsterdam": ("AMS", "Amsterdam"),
    "dubai": ("DXB", "Dubai"),
    "uae": ("DXB", "Dubai"),
    "abu dhabi": ("AUH", "Abu Dhabi"),
    "doha": ("DOH", "Doha"),
    "qatar": ("DOH", "Doha"),
    "singapore": ("SIN", "Singapore"),
    "thailand": ("BKK", "Bangkok"),
    "bangkok": ("BKK", "Bangkok"),
    "phuket": ("HKT", "Phuket"),
    "bali": ("DPS", "Denpasar"),
    "indonesia": ("DPS", "Denpasar"),
    "malaysia": ("KUL", "Kuala Lumpur"),
    "kuala lumpur": ("KUL", "Kuala Lumpur"),
    "vietnam": ("HAN", "Hanoi"),
    "hanoi": ("HAN", "Hanoi"),
    "ho chi minh": ("SGN", "Ho Chi Minh City"),
    "south korea": ("ICN", "Seoul"),
    "seoul": ("ICN", "Seoul"),
    "switzerland": ("ZRH", "Zurich"),
    "zurich": ("ZRH", "Zurich"),
    "italy": ("FCO", "Rome"),
    "rome": ("FCO", "Rome"),
    "milan": ("MXP", "Milan"),
    "london": ("LHR", "London"),
    "uk": ("LHR", "London"),
    "united kingdom": ("LHR", "London"),
    "new york": ("JFK", "New York"),
    "san francisco": ("SFO", "San Francisco"),
    "los angeles": ("LAX", "Los Angeles"),
    "germany": ("FRA", "Frankfurt"),
    "spain": ("MAD", "Madrid"),
    "barcelona": ("BCN", "Barcelona"),
    "greece": ("ATH", "Athens"),
    "turkey": ("IST", "Istanbul"),
    "istanbul": ("IST", "Istanbul"),
    "sri lanka": ("CMB", "Colombo"),
    "maldives": ("MLE", "Male"),
}

# Common fabricated 3-letter codes LLMs emit for regions/countries -> real IATA codes.
FAKE_IATA_FIXES: dict[str, str] = {
    "KER": "COK",
    "TAI": "TPE",
    "JAP": "HND",
    "SWI": "ZRH",
    "NET": "AMS",
    "KOR": "ICN",
    "THA": "BKK",
}


def is_valid_coordinate(lat: Optional[float], lng: Optional[float]) -> bool:
    """Returns True when (lat, lng) are finite, in valid degree ranges, and not (0, 0)."""
    if lat is None or lng is None:
        return False
    if not (math.isfinite(lat) and math.isfinite(lng)):
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return False
    if abs(lat) < 1e-6 and abs(lng) < 1e-6:
        return False
    return True


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two (lat, lng) points in kilometers."""
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return earth_radius_km * c


def estimate_leg_metrics(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> Tuple[float, int, str]:
    """
    Computes (distance_km, duration_min, travel_mode) between two consecutive stops
    using Haversine distance multiplied by a mode factor.
    """
    straight_km = haversine_km(lat1, lng1, lat2, lng2)
    if straight_km <= 1.5:
        mode = "walking"
    elif straight_km <= 12.0:
        mode = "transit"
    else:
        mode = "driving"

    cfg = TRAVEL_MODE_CONFIG[mode]
    distance_km = round(straight_km * cfg["multiplier"], 1)
    if distance_km == 0.0:
        return 0.0, 0, mode

    duration_min = max(3, round((distance_km / cfg["speed_kmh"]) * 60.0))
    return distance_km, duration_min, mode


def enrich_day_distances(itinerary: TripItinerarySchema) -> None:
    """
    Sanitizes coordinates, computes consecutive activity leg distances/durations,
    and populates totalDistanceKm and estimatedTravelMinutes on every day.
    """
    for day in itinerary.days:
        total_km = 0.0
        total_min = 0
        prev_coords: Optional[Tuple[float, float]] = None

        for act in day.activities:
            if not is_valid_coordinate(act.lat, act.lng):
                act.lat = None
                act.lng = None
                act.distanceFromPrevKm = None
                act.durationFromPrevMin = None
                act.travelModeFromPrev = None
                prev_coords = None
                continue

            if prev_coords is None:
                act.distanceFromPrevKm = 0.0
                act.durationFromPrevMin = 0
                act.travelModeFromPrev = None
            else:
                dist_km, dur_min, mode = estimate_leg_metrics(
                    prev_coords[0], prev_coords[1], act.lat, act.lng
                )
                act.distanceFromPrevKm = dist_km
                act.durationFromPrevMin = dur_min
                act.travelModeFromPrev = mode
                total_km += dist_km
                total_min += dur_min

            prev_coords = (act.lat, act.lng)

        for rest in day.restaurantPicks:
            if not is_valid_coordinate(rest.lat, rest.lng):
                rest.lat = None
                rest.lng = None

        day.totalDistanceKm = round(total_km, 1)
        day.estimatedTravelMinutes = int(total_min)


def is_relevant_image_url(url: str) -> bool:
    """Filters out blank URLs and irrelevant stock-photo keywords (e.g. cardboard boxes)."""
    clean = (url or "").strip()
    if not clean or not clean.startswith(("http://", "https://")):
        return False
    lower = clean.lower()
    return not any(keyword in lower for keyword in BLOCKED_IMAGE_KEYWORDS)


def build_image_search_query(
    title: str,
    destination: str = "",
    category: str = "",
    is_restaurant: bool = False,
    cuisine: str = "",
) -> str:
    """
    Builds clean, domain-relevant image search queries so stops like
    'Check-in & Refresh' never produce cardboard-box stock photos.
    """
    dest = (destination or "").strip()
    name = (title or "").strip()
    lower_name = name.lower()

    if is_restaurant:
        parts = [name, (cuisine or "").strip(), dest, "food"]
        return " ".join(p for p in parts if p)

    if any(k in lower_name for k in ("check-in", "check in", "refresh", "hotel", "resort")):
        return f"{dest} luxury boutique hotel lobby interior".strip()

    if any(k in lower_name for k in ("transfer", "airport", "taxi", "arrival", "departure")) or category == "transit":
        if "train" in lower_name or "station" in lower_name or "metro" in lower_name:
            return f"{dest} modern train station".strip()
        return f"{dest} scenic airport city drive".strip()

    parts = [name, dest, "landmark"]
    return " ".join(p for p in parts if p)


def deduplicate_and_filter_media(
    itinerary: TripItinerarySchema,
    destination: Optional[str] = None,
) -> None:
    """
    Ensures:
    1. heroGallery has unique, relevant URLs and heroImage points to the primary destination photo.
    2. No two activities or restaurants in the same trip share the same imageUrl.
    3. Blocked stock keywords (cardboard, boxes, warehouse, etc.) are cleared.
    4. imageAlt is populated with a clean descriptive fallback when empty.
    """
    dest_label = (destination or "").strip()

    # Deduplicate heroGallery while keeping valid origin/destination entries.
    if itinerary.heroGallery:
        seen_hero = set()
        clean_gallery = []
        for item in itinerary.heroGallery:
            clean_url = (item.url or "").strip()
            if not is_relevant_image_url(clean_url) or clean_url in seen_hero:
                continue
            seen_hero.add(clean_url)
            item.url = clean_url
            clean_gallery.append(item)
        itinerary.heroGallery = clean_gallery

    # Backward-compatible primary heroImage: prefer first destination photo from heroGallery.
    if not is_relevant_image_url(itinerary.heroImage):
        itinerary.heroImage = ""

    if not itinerary.heroImage:
        dest_item = next(
            (item for item in itinerary.heroGallery if item.type == "destination"),
            None,
        )
        if dest_item:
            itinerary.heroImage = dest_item.url
        elif itinerary.heroImages:
            itinerary.heroImage = next(
                (u for u in itinerary.heroImages if is_relevant_image_url(u)),
                "",
            )

    # Deduplicate activity and restaurant imageUrls across the entire trip.
    used_image_urls: set[str] = set()
    for day in itinerary.days:
        for act in day.activities:
            url = (act.imageUrl or "").strip()
            if is_relevant_image_url(url) and url not in used_image_urls:
                act.imageUrl = url
                used_image_urls.add(url)
            else:
                act.imageUrl = ""

            if not (act.imageAlt or "").strip():
                suffix = f" in {dest_label}" if dest_label else ""
                act.imageAlt = f"{act.title}{suffix}".strip()

        for rest in day.restaurantPicks:
            url = (rest.imageUrl or "").strip()
            if is_relevant_image_url(url) and url not in used_image_urls:
                rest.imageUrl = url
                used_image_urls.add(url)
            else:
                rest.imageUrl = ""

            if not (rest.imageAlt or "").strip():
                cuisine_part = f" - {rest.cuisine}" if rest.cuisine else ""
                suffix = f" in {dest_label}" if dest_label else ""
                rest.imageAlt = f"{rest.name}{cuisine_part}{suffix}".strip()


def resolve_iata_info(location: str) -> Tuple[str, str]:
    """
    Resolves a city, region, or airport string (e.g. 'Kerala, India' or 'Kannur (CNN)')
    to (iata_code, city_name). Returns ('', '') if no confident match exists.
    """
    raw = (location or "").strip()
    if not raw:
        return "", ""

    # Explicit IATA code inside parentheses, e.g. "Kochi (COK)"
    paren_match = re.search(r"\(([A-Z]{3})\)", raw)
    if paren_match:
        code = paren_match.group(1)
        code = FAKE_IATA_FIXES.get(code, code)
        city = re.sub(r"\s*\([A-Z]{3}\)\s*", "", raw).split(",")[0].strip()
        return code, city

    # Lookup by known city / state / country name (longest phrase first).
    lower = raw.lower()
    for key in sorted(IATA_LOOKUP.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", lower):
            return IATA_LOOKUP[key]

    return "", raw.split(",")[0].strip()


def _replace_fake_iata_codes(route: str) -> str:
    """Replaces known fabricated 3-letter codes (e.g. KER, TAI) with valid IATA codes."""
    if not route:
        return route
    updated = route
    for fake_code, real_code in FAKE_IATA_FIXES.items():
        updated = re.sub(rf"\b{fake_code}\b", real_code, updated)
    return updated


def normalize_flight_iata_codes(
    itinerary: TripItinerarySchema,
    origin: Optional[str] = None,
    destination: Optional[str] = None,
) -> None:
    """
    Normalizes fabricated 3-letter codes in flight route strings and populates
    originCode, destinationCode, originCity, and destinationCity when omitted or invalid.
    """
    orig_code, orig_city = resolve_iata_info(origin or "")
    dest_code, dest_city = resolve_iata_info(destination or "")

    for flight in itinerary.flightOptions:
        flight.route = _replace_fake_iata_codes(flight.route)

        current_orig = (flight.originCode or "").strip().upper()
        if not current_orig or current_orig in FAKE_IATA_FIXES:
            flight.originCode = FAKE_IATA_FIXES.get(current_orig, "") or orig_code

        current_dest = (flight.destinationCode or "").strip().upper()
        if not current_dest or current_dest in FAKE_IATA_FIXES:
            flight.destinationCode = FAKE_IATA_FIXES.get(current_dest, "") or dest_code

        if not (flight.originCity or "").strip() and orig_city:
            flight.originCity = orig_city
        if not (flight.destinationCity or "").strip() and dest_city:
            flight.destinationCity = dest_city
