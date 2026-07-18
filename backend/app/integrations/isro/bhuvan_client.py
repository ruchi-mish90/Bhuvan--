"""
ISRO Bhuvan API client.

Bhuvan (https://bhuvan.nrsc.gov.in) does not offer a public, self-serve
API key the way NASA does - access requires registration/approval from
NRSC. This client is written against Bhuvan's documented WMS/REST
conventions so that once real credentials are provisioned, flipping
`ISRO_INTEGRATION_MODE=live` in the environment is the only change
needed - no call-site code changes elsewhere in the app.

In `mock` mode (the default), each method returns realistic, clearly
labeled placeholder data so the rest of the pipeline/API layer can be
built and tested end-to-end today.
"""
from datetime import date
from typing import Any, Dict, List

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config.settings import settings
from app.core.logging import app_logger


class IsroBhuvanClient:
    def __init__(self) -> None:
        self.base_url = settings.ISRO_BHUVAN_BASE_URL.rstrip("/")
        self.api_key = settings.ISRO_BHUVAN_API_KEY
        self.mode = settings.ISRO_INTEGRATION_MODE  # "mock" | "live"

    @property
    def is_live(self) -> bool:
        return self.mode == "live" and self.api_key and self.api_key != "not-yet-provisioned"

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _get(self, path: str, params: Dict[str, Any]) -> httpx.Response:
        url = f"{self.base_url}{path}"
        params = {**params, "token": self.api_key}
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response

    async def get_satellite_scenes(
        self, min_lon: float, min_lat: float, max_lon: float, max_lat: float, capture_date: date
    ) -> List[Dict[str, Any]]:
        """
        Return available ISRO satellite (Resourcesat/Cartosat/Oceansat)
        scenes intersecting a bounding box for a given date.
        """
        if not self.is_live:
            app_logger.warning(
                "ISRO Bhuvan client running in MOCK mode - no live credentials configured."
            )
            return [
                {
                    "scene_id": f"MOCK-RESOURCESAT-{capture_date.isoformat()}",
                    "satellite": "Resourcesat-2A",
                    "sensor": "LISS-III",
                    "capture_date": capture_date.isoformat(),
                    "bounding_box": f"{min_lon},{min_lat},{max_lon},{max_lat}",
                    "cloud_cover_pct": 12.0,
                    "thumbnail_url": None,
                    "is_mock": True,
                }
            ]

        response = await self._get(
            "/scenes",
            {
                "bbox": f"{min_lon},{min_lat},{max_lon},{max_lat}",
                "date": capture_date.isoformat(),
            },
        )
        return response.json().get("scenes", [])

    async def get_district_boundary_geojson(self, district_code: str) -> Dict[str, Any]:
        """Return a district administrative boundary as GeoJSON from Bhuvan's LULC/admin services."""
        if not self.is_live:
            return {
                "type": "Feature",
                "properties": {"district_code": district_code, "is_mock": True},
                "geometry": None,
            }
        response = await self._get("/admin/boundary", {"district_code": district_code})
        return response.json()


isro_bhuvan_client = IsroBhuvanClient()
