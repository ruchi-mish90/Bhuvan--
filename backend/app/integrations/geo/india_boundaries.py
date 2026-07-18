"""
Real India district boundary polygons.

Source: udit-001/india-maps-data (github.com/udit-001/india-maps-data),
curated from publicly available government-derived boundary data, CDN-served
via jsDelivr and pinned to a specific commit for stability. One GeoJSON file
per state, each containing every district in that state as a separate
Feature. This is real administrative geometry, not a synthetic shape -- the
"affected radius" circle computed elsewhere in this app is clearly a
separate, explicitly-labeled estimate layered on top of this real boundary,
never presented as if it were the boundary itself.
"""
from __future__ import annotations

import re
from typing import Optional

import httpx

from app.core.logging import app_logger

_COMMIT = "ef25ebc"
_BASE_URL = f"https://cdn.jsdelivr.net/gh/udit-001/india-maps-data@{_COMMIT}/geojson/states"

# A handful of states/UTs whose file name doesn't match a plain slugify of
# their display name (verified against the repo's README link table).
_SLUG_OVERRIDES = {
    "dadra and nagar haveli and daman and diu": "dnh-and-dd",
    "jammu & kashmir": "jammu-and-kashmir",
    "nct of delhi": "delhi",
}

_cache: dict[str, dict] = {}


def _slugify_state(state: str) -> str:
    key = state.strip().lower()
    if key in _SLUG_OVERRIDES:
        return _SLUG_OVERRIDES[key]
    key = key.replace("&", "and")
    key = re.sub(r"[^a-z0-9]+", "-", key).strip("-")
    return key


async def _get_state_geojson(state: str) -> Optional[dict]:
    slug = _slugify_state(state)
    if slug in _cache:
        return _cache[slug]

    url = f"{_BASE_URL}/{slug}.geojson"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()
            _cache[slug] = data
            return data
    except httpx.HTTPError as exc:
        app_logger.warning(f"Could not fetch district boundaries for state '{state}' ({url}): {exc}")
        return None


def _extract_name(properties: dict) -> Optional[str]:
    # Different state files in this community-curated dataset use slightly
    # different property key casing/naming for the district name field, so
    # check the common candidates rather than assuming one fixed schema.
    for key in ("district", "DISTRICT", "dtname", "District", "NAME_2", "name"):
        if key in properties and properties[key]:
            return str(properties[key])
    return None


async def fetch_district_boundary(state: str, district_name: str) -> Optional[dict]:
    """
    Returns a single GeoJSON Feature (Polygon/MultiPolygon) for the named
    district, or None if the state file couldn't be fetched or no matching
    district name was found in it (e.g. a spelling variant this simple
    matcher doesn't catch) -- callers should fall back gracefully, not treat
    this as fatal.
    """
    geojson = await _get_state_geojson(state)
    if not geojson:
        return None

    target = district_name.strip().lower()
    features = geojson.get("features", [])

    for feature in features:
        name = _extract_name(feature.get("properties", {}))
        if name and name.strip().lower() == target:
            return feature

    # Fall back to a substring match (handles minor naming variants like
    # "Bengaluru Urban" vs "Bangalore Urban") before giving up entirely.
    for feature in features:
        name = _extract_name(feature.get("properties", {}))
        if name and (target in name.strip().lower() or name.strip().lower() in target):
            return feature

    app_logger.warning(f"No district boundary match for '{district_name}' in state '{state}' dataset")
    return None
