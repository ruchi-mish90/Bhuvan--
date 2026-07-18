"""
NASA POWER API client.

Docs: https://power.larc.nasa.gov/docs/services/api/
This is a genuinely public, keyless API (community endpoint) that returns
daily meteorological data for a lat/lon point. We use it to populate
`climate_data` for each district.
"""
from datetime import date
from typing import Any, Dict

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config.settings import settings
from app.core.logging import app_logger

# Parameter codes -> our internal field names
POWER_PARAMETERS = {
    "T2M": "temperature_avg_c",
    "T2M_MIN": "temperature_min_c",
    "T2M_MAX": "temperature_max_c",
    "RH2M": "humidity_pct",
    "PRECTOTCORR": "precipitation_mm",
    "WS2M": "wind_speed_ms",
    "ALLSKY_SFC_SW_DWN": "solar_radiation_kwh_m2",
}


class NasaPowerClient:
    def __init__(self) -> None:
        self.base_url = settings.NASA_POWER_BASE_URL.rstrip("/")

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def fetch_daily_point(
        self,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
    ) -> Dict[str, Any]:
        """
        Fetch daily point data for a single lat/lon between start and end
        (inclusive). Returns the raw NASA POWER JSON payload.
        """
        url = f"{self.base_url}/temporal/daily/point"
        params = {
            "parameters": ",".join(POWER_PARAMETERS.keys()),
            "community": "AG",
            "longitude": longitude,
            "latitude": latitude,
            "start": start.strftime("%Y%m%d"),
            "end": end.strftime("%Y%m%d"),
            "format": "JSON",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            app_logger.info(f"NASA POWER request lat={latitude} lon={longitude} {start}->{end}")
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response.json()

    def transform_to_daily_records(self, raw: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
        """
        Reshape NASA POWER's parameter-major JSON
        ({"properties": {"parameter": {"T2M": {"20240101": 25.3, ...}}}})
        into date-major records: {"20240101": {"temperature_avg_c": 25.3, ...}}
        """
        by_date: Dict[str, Dict[str, float]] = {}
        parameters = raw.get("properties", {}).get("parameter", {})
        for power_code, field_name in POWER_PARAMETERS.items():
            series = parameters.get(power_code, {})
            for day_str, value in series.items():
                # NASA POWER uses -999 as a fill/missing value sentinel
                if value is None or value == -999:
                    continue
                value = float(value)
                if power_code == "ALLSKY_SFC_SW_DWN":
                    # NASA POWER returns solar radiation in MJ/m^2/day for the
                    # "AG" community we request, not kWh/m^2/day (that's only
                    # native to the "RE" community). Our field/validation
                    # range assumes kWh, so convert here. 1 kWh = 3.6 MJ.
                    value = value / 3.6
                by_date.setdefault(day_str, {})[field_name] = value
        return by_date


nasa_power_client = NasaPowerClient()
