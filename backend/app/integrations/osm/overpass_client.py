"""
Real critical infrastructure, shelters, roads, and rivers near a point,
sourced live from OpenStreetMap's Overpass API.

Free, no API key, no signup -- genuinely real, community-mapped data (with
OSM's normal caveat: coverage/completeness varies by area, since it's
volunteer-mapped). Used to enrich the Simulation Lab's GIS impact view with
real nearby hospitals/shelters/roads/rivers instead of inventing them.
"""
from __future__ import annotations

from typing import Any, Dict, List

import httpx

from app.core.logging import app_logger

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def _build_query(lat: float, lon: float, radius_m: int) -> str:
    around = f"(around:{radius_m},{lat},{lon})"
    return f"""
    [out:json][timeout:20];
    (
      node["amenity"="hospital"]{around};
      way["amenity"="hospital"]{around};
      node["amenity"="clinic"]{around};
      node["emergency"="shelter"]{around};
      node["amenity"="shelter"]{around};
      way["highway"~"^(primary|secondary|trunk|motorway)$"]{around};
      way["waterway"="river"]{around};
    );
    out center tags;
    """


async def fetch_infrastructure(lat: float, lon: float, radius_km: float) -> Dict[str, List[Dict[str, Any]]]:
    """
    Returns real nearby infrastructure grouped by category. Any category can
    come back empty -- either because OSM genuinely has no mapped features
    of that type there, or because the request failed -- callers should
    treat an empty list as "nothing to show", never synthesize a fallback.
    """
    radius_m = max(500, min(int(radius_km * 1000), 50000))  # Overpass free instance: keep requests modest
    query = _build_query(lat, lon, radius_m)

    result: Dict[str, List[Dict[str, Any]]] = {
        "hospitals": [],
        "shelters": [],
        "roads": [],
        "rivers": [],
    }

    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            response = await client.post(OVERPASS_URL, data={"data": query})
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        app_logger.warning(f"Overpass infrastructure query failed for ({lat}, {lon}): {exc}")
        return result

    for element in data.get("elements", []):
        tags = element.get("tags", {})
        point = element.get("center") or element  # ways use 'center'; nodes have lat/lon directly
        entry_lat, entry_lon = point.get("lat"), point.get("lon")
        if entry_lat is None or entry_lon is None:
            continue
        entry = {
            "name": tags.get("name", "Unnamed"),
            "latitude": entry_lat,
            "longitude": entry_lon,
        }
        if tags.get("amenity") == "hospital":
            result["hospitals"].append(entry)
        elif tags.get("amenity") == "clinic":
            result["hospitals"].append({**entry, "name": f"{entry['name']} (clinic)"})
        elif tags.get("emergency") == "shelter" or tags.get("amenity") == "shelter":
            result["shelters"].append(entry)
        elif tags.get("highway") in ("primary", "secondary", "trunk", "motorway"):
            result["roads"].append({**entry, "road_type": tags.get("highway")})
        elif tags.get("waterway") == "river":
            result["rivers"].append(entry)

    return result
