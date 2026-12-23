"""Offline reverse-geocoding helper using a compact local city gazetteer.

Coordinates are NEVER sent to any external API or search provider.
"""

from __future__ import annotations

import math
from typing import Any

# (city, country, latitude, longitude)
_OFFLINE_CITIES: tuple[tuple[str, str, float, float], ...] = (
    ("New York", "United States", 40.7128, -74.0060),
    ("Los Angeles", "United States", 34.0522, -118.2437),
    ("Chicago", "United States", 41.8781, -87.6298),
    ("Houston", "United States", 29.7604, -95.3698),
    ("Washington, D.C.", "United States", 38.9072, -77.0369),
    ("San Francisco", "United States", 37.7749, -122.4194),
    ("Miami", "United States", 25.7617, -80.1918),
    ("Seattle", "United States", 47.6062, -122.3321),
    ("Boston", "United States", 42.3601, -71.0589),
    ("Toronto", "Canada", 43.6532, -79.3832),
    ("Vancouver", "Canada", 49.2827, -123.1207),
    ("Montreal", "Canada", 45.5017, -73.5673),
    ("Mexico City", "Mexico", 19.4326, -99.1332),
    ("Bogota", "Colombia", 4.7110, -74.0721),
    ("Lima", "Peru", -12.0464, -77.0428),
    ("Sao Paulo", "Brazil", -23.5505, -46.6333),
    ("Rio de Janeiro", "Brazil", -22.9068, -43.1729),
    ("Buenos Aires", "Argentina", -34.6037, -58.3816),
    ("Santiago", "Chile", -33.4489, -70.6693),
    ("London", "United Kingdom", 51.5072, -0.1276),
    ("Manchester", "United Kingdom", 53.4808, -2.2426),
    ("Dublin", "Ireland", 53.3498, -6.2603),
    ("Paris", "France", 48.8566, 2.3522),
    ("Marseille", "France", 43.2965, 5.3698),
    ("Madrid", "Spain", 40.4168, -3.7038),
    ("Barcelona", "Spain", 41.3874, 2.1686),
    ("Lisbon", "Portugal", 38.7223, -9.1393),
    ("Amsterdam", "Netherlands", 52.3676, 4.9041),
    ("Brussels", "Belgium", 50.8503, 4.3517),
    ("Berlin", "Germany", 52.5200, 13.4050),
    ("Munich", "Germany", 48.1351, 11.5820),
    ("Zurich", "Switzerland", 47.3769, 8.5417),
    ("Vienna", "Austria", 48.2082, 16.3738),
    ("Rome", "Italy", 41.9028, 12.4964),
    ("Milan", "Italy", 45.4642, 9.1900),
    ("Athens", "Greece", 37.9838, 23.7275),
    ("Warsaw", "Poland", 52.2297, 21.0122),
    ("Prague", "Czechia", 50.0755, 14.4378),
    ("Stockholm", "Sweden", 59.3293, 18.0686),
    ("Oslo", "Norway", 59.9139, 10.7522),
    ("Copenhagen", "Denmark", 55.6761, 12.5683),
    ("Helsinki", "Finland", 60.1699, 24.9384),
    ("Kyiv", "Ukraine", 50.4501, 30.5234),
    ("Moscow", "Russia", 55.7558, 37.6173),
    ("Istanbul", "Turkey", 41.0082, 28.9784),
    ("Ankara", "Turkey", 39.9334, 32.8597),
    ("Cairo", "Egypt", 30.0444, 31.2357),
    ("Casablanca", "Morocco", 33.5731, -7.5898),
    ("Lagos", "Nigeria", 6.5244, 3.3792),
    ("Nairobi", "Kenya", -1.2921, 36.8219),
    ("Addis Ababa", "Ethiopia", 9.0320, 38.7469),
    ("Johannesburg", "South Africa", -26.2041, 28.0473),
    ("Cape Town", "South Africa", -33.9249, 18.4241),
    ("Tel Aviv", "Israel", 32.0853, 34.7818),
    ("Jerusalem", "Israel/Palestine", 31.7683, 35.2137),
    ("Amman", "Jordan", 31.9539, 35.9106),
    ("Beirut", "Lebanon", 33.8938, 35.5018),
    ("Riyadh", "Saudi Arabia", 24.7136, 46.6753),
    ("Dubai", "United Arab Emirates", 25.2048, 55.2708),
    ("Doha", "Qatar", 25.2854, 51.5310),
    ("Tehran", "Iran", 35.6892, 51.3890),
    ("Karachi", "Pakistan", 24.8607, 67.0011),
    ("New Delhi", "India", 28.6139, 77.2090),
    ("Mumbai", "India", 19.0760, 72.8777),
    ("Bengaluru", "India", 12.9716, 77.5946),
    ("Hyderabad", "India", 17.3850, 78.4867),
    ("Chennai", "India", 13.0827, 80.2707),
    ("Kolkata", "India", 22.5726, 88.3639),
    ("Dhaka", "Bangladesh", 23.8103, 90.4125),
    ("Bangkok", "Thailand", 13.7563, 100.5018),
    ("Singapore", "Singapore", 1.3521, 103.8198),
    ("Kuala Lumpur", "Malaysia", 3.1390, 101.6869),
    ("Jakarta", "Indonesia", -6.2088, 106.8456),
    ("Manila", "Philippines", 14.5995, 120.9842),
    ("Ho Chi Minh City", "Vietnam", 10.8231, 106.6297),
    ("Beijing", "China", 39.9042, 116.4074),
    ("Shanghai", "China", 31.2304, 121.4737),
    ("Hong Kong", "China", 22.3193, 114.1694),
    ("Taipei", "Taiwan", 25.0330, 121.5654),
    ("Seoul", "South Korea", 37.5665, 126.9780),
    ("Tokyo", "Japan", 35.6762, 139.6503),
    ("Osaka", "Japan", 34.6937, 135.5023),
    ("Sydney", "Australia", -33.8688, 151.2093),
    ("Melbourne", "Australia", -37.8136, 144.9631),
    ("Auckland", "New Zealand", -36.8509, 174.7645),
)

_MAX_CITY_MATCH_KM = 150.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * earth_radius_km * math.asin(min(1.0, math.sqrt(a)))


def reverse_geocode_offline(latitude: float, longitude: float) -> dict[str, Any]:
    """Match coordinates to the nearest major city in the offline dataset."""
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        return {
            "matched": False,
            "city": None,
            "country": None,
            "distance_km": None,
            "label": "Invalid GPS coordinates",
            "source": "offline_gazetteer",
        }

    best_city: tuple[str, str, float, float] | None = None
    best_dist = float("inf")
    for entry in _OFFLINE_CITIES:
        dist = haversine_km(latitude, longitude, entry[2], entry[3])
        if dist < best_dist:
            best_dist = dist
            best_city = entry

    if best_city is not None and best_dist <= _MAX_CITY_MATCH_KM:
        city, country = best_city[0], best_city[1]
        return {
            "matched": True,
            "city": city,
            "country": country,
            "distance_km": round(best_dist, 1),
            "label": f"Near {city}, {country} (~{round(best_dist, 1)} km)",
            "source": "offline_gazetteer",
        }

    return {
        "matched": False,
        "city": None,
        "country": None,
        "distance_km": round(best_dist, 1) if best_city else None,
        "label": "Outside offline city dataset (approximate coordinates recorded)",
        "source": "offline_gazetteer",
    }
