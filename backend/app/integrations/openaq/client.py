"""
OpenAQ API client (v3).

Docs: https://docs.openaq.org/
OpenAQ gives raw pollutant concentrations (e.g. PM2.5 in µg/m³), not a
pre-computed 0-500 "AQI" number, so this client:
  1. finds the nearest reporting station to a district's centroid,
  2. reads its latest PM2.5 measurement, and
  3. converts that to a US EPA-style Air Quality Index.

Requires a free API key from https://explorer.openaq.org/register, sent as
the `X-API-Key` header. Without a key configured, calls are skipped
entirely (returns None) rather than failing ingestion for other fields.
"""
from typing import Optional
from math import radians, sin, cos, sqrt, atan2

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from tenacity import RetryError

from app.config.settings import settings
from app.core.logging import app_logger

# US EPA PM2.5 breakpoints: (conc_low, conc_high, aqi_low, aqi_high)
PM25_BREAKPOINTS = [
    (0.0, 12.0, 0, 50),
    (12.1, 35.4, 51, 100),
    (35.5, 55.4, 101, 150),
    (55.5, 150.4, 151, 200),
    (150.5, 250.4, 201, 300),
    (250.5, 350.4, 301, 400),
    (350.5, 500.4, 401, 500),
]


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km -- used to sort /locations results by
    actual proximity client-side, since OpenAQ v3's `order_by` query param
    only accepts 'id' (NOT 'distance', despite radius-based search existing);
    passing 'distance' returns HTTP 422."""
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return r * 2 * atan2(sqrt(a), sqrt(1 - a))


def pm25_to_aqi(pm25: float) -> Optional[float]:
    """Convert a PM2.5 concentration (µg/m³) to a US EPA AQI value (0-500)."""
    if pm25 < 0:
        return None
    for conc_low, conc_high, aqi_low, aqi_high in PM25_BREAKPOINTS:
        if conc_low <= pm25 <= conc_high:
            aqi = ((aqi_high - aqi_low) / (conc_high - conc_low)) * (pm25 - conc_low) + aqi_low
            return round(aqi, 1)
    # Above the top breakpoint (>500.4 µg/m³): cap at 500 (hazardous, off the charts)
    return 500.0


class OpenAQClient:
    def __init__(self) -> None:
        self.base_url = settings.OPENAQ_BASE_URL.rstrip("/")
        self.api_key = settings.OPENAQ_API_KEY

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _get(self, path: str, params: dict) -> dict:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{self.base_url}{path}",
                params=params,
                headers={"X-API-Key": self.api_key},
            )
            response.raise_for_status()
            return response.json()

    async def fetch_aqi_for_point(self, latitude: float, longitude: float) -> Optional[float]:
        """
        Find the nearest reporting station within 25km of (latitude, longitude)
        and return the current AQI derived from its latest PM2.5 reading.
        Returns None if not configured, no nearby station, or no recent PM2.5 data.

        Note: OpenAQ v3 hard-caps the `radius` parameter at 25,000 meters and
        returns HTTP 422 for anything larger -- do not raise this value.
        """
        if not self.is_configured:
            app_logger.warning("OPENAQ_API_KEY not set; skipping AQI ingestion.")
            return None

        try:
            app_logger.info(
                f"[AQI] Requesting nearest OpenAQ stations for ({latitude}, {longitude}), "
                f"radius=25000m, url={self.base_url}/locations"
            )
            locations = await self._get(
                "/locations",
                {
                    "coordinates": f"{latitude},{longitude}",
                    "radius": 25000,  # meters -- OpenAQ v3 max, see docs.openaq.org/using-the-api/geospatial
                    "limit": 5,
                    # order_by only accepts 'id' in the v3 API; 'distance' returns
                    # HTTP 422. We sort results by real distance client-side instead.
                },
            )
            results = locations.get("results", [])
            app_logger.info(f"[AQI] /locations response: {len(results)} station(s) found near ({latitude}, {longitude})")
            if not results:
                app_logger.warning(f"[AQI] No OpenAQ stations within 25km of ({latitude}, {longitude}); returning None.")
                return None

            def _distance_km(loc: dict) -> float:
                coords = loc.get("coordinates") or {}
                loc_lat, loc_lon = coords.get("latitude"), coords.get("longitude")
                if loc_lat is None or loc_lon is None:
                    return float("inf")  # unknown coords sort last, but still get tried
                return _haversine_km(latitude, longitude, loc_lat, loc_lon)

            results = sorted(results, key=_distance_km)

            for location in results:
                location_id = location.get("id")
                pm25_sensor = next(
                    (s for s in location.get("sensors", []) if s.get("parameter", {}).get("name") == "pm25"),
                    None,
                )
                if not pm25_sensor:
                    app_logger.info(f"[AQI] Station {location_id} has no pm25 sensor; trying next station.")
                    continue

                sensor_id = pm25_sensor["id"]
                # OpenAQ v3 has no per-sensor "/latest" endpoint; the latest
                # reading is fetched per-location (all sensors at once) and
                # filtered by sensorsId below.
                app_logger.info(f"[AQI] Requesting latest readings: url={self.base_url}/locations/{location_id}/latest")
                latest = await self._get(f"/locations/{location_id}/latest", {})
                latest_results = latest.get("results", [])
                app_logger.info(f"[AQI] /locations/{location_id}/latest response: {latest_results}")

                pm25_reading = next(
                    (r for r in latest_results if r.get("sensorsId") == sensor_id),
                    None,
                )
                if pm25_reading is None:
                    app_logger.info(f"[AQI] Station {location_id} latest response has no reading for pm25 sensor {sensor_id}; trying next station.")
                    continue

                pm25_value = pm25_reading.get("value")
                if pm25_value is None:
                    app_logger.info(f"[AQI] Station {location_id}/sensor {sensor_id} latest reading has null value; trying next station.")
                    continue

                aqi_value = pm25_to_aqi(float(pm25_value))
                app_logger.info(
                    f"[AQI] Parsed PM2.5={pm25_value} ug/m3 from station {location_id} -> "
                    f"computed AQI={aqi_value} for ({latitude}, {longitude})"
                )
                return aqi_value

            app_logger.warning(f"[AQI] No station near ({latitude}, {longitude}) had a usable pm25 reading; returning None.")
            return None
        except RetryError as exc:
            # tenacity raises its own RetryError after exhausting retries,
            # wrapping (not re-raising) the original exception -- unwrap it
            # here so the real cause is logged instead of an opaque RetryError.
            underlying = exc.last_attempt.exception() if exc.last_attempt else None
            if isinstance(underlying, httpx.HTTPStatusError):
                app_logger.warning(
                    f"[AQI] OpenAQ request failed after retries for ({latitude}, {longitude}): "
                    f"{underlying.response.status_code} {underlying.response.text}"
                )
            else:
                app_logger.warning(
                    f"[AQI] OpenAQ request failed after retries for ({latitude}, {longitude}): {underlying!r}"
                )
            return None
        except httpx.HTTPStatusError as exc:
            # Log the response body -- OpenAQ error messages are specific
            # (e.g. "radius must be <= 25000") and useful for diagnosis.
            app_logger.warning(
                f"OpenAQ request failed for ({latitude}, {longitude}): "
                f"{exc.response.status_code} {exc.response.text}"
            )
            return None
        except httpx.HTTPError as exc:
            app_logger.warning(f"OpenAQ request failed for ({latitude}, {longitude}): {exc}")
            return None


openaq_client = OpenAQClient()
