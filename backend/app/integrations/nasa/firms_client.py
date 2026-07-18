"""
NASA FIRMS (Fire Information for Resource Management System) client.

Docs: https://firms.modaps.eosdis.nasa.gov/api/area/
Requires a free MAP_KEY (NASA_API_KEY) obtained from
https://firms.modaps.eosdis.nasa.gov/api/map_key/
Returns CSV of active fire/thermal-anomaly detections for a bounding box,
which we use as an input signal for heatwave / drought risk scoring.
"""
import csv
import io
from typing import List, Dict

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config.settings import settings
from app.core.logging import app_logger


class NasaFirmsClient:
    def __init__(self) -> None:
        self.base_url = settings.NASA_FIRMS_BASE_URL.rstrip("/")
        self.map_key = settings.NASA_API_KEY

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def fetch_area_fires(
        self,
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        day_range: int = 1,
        satellite: str = "VIIRS_SNPP_NRT",
    ) -> List[Dict[str, str]]:
        """
        Fetch fire hotspot detections within a bounding box for the last
        `day_range` days. Returns a list of dict rows parsed from the CSV
        response.
        """
        bbox = f"{min_lon},{min_lat},{max_lon},{max_lat}"
        url = f"{self.base_url}/area/csv/{self.map_key}/{satellite}/{bbox}/{day_range}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            app_logger.info(f"NASA FIRMS request bbox={bbox} days={day_range}")
            response = await client.get(url)
            response.raise_for_status()
            reader = csv.DictReader(io.StringIO(response.text))
            return list(reader)


nasa_firms_client = NasaFirmsClient()
