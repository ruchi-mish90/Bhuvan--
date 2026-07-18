"""
NASA GIBS (Global Imagery Browse Services) client.

Docs: https://nasa-gibs.github.io/gibs-api-docs/
GIBS is a public WMTS/WMS tile service - no API key required. We don't
download imagery server-side (the frontend's IndiaMap / IndiaEarth
components render tiles directly), we just build correct, current tile
URL templates + metadata for the /api/satellite/layers endpoint.
"""
from datetime import date
from typing import List

from app.config.settings import settings

# A curated set of GIBS layers relevant to climate/disaster monitoring over India
GIBS_LAYERS = [
    {
        "layer_id": "MODIS_Terra_CorrectedReflectance_TrueColor",
        "layer_name": "MODIS Terra True Color",
        "description": "Daily true-color imagery from the MODIS Terra satellite.",
        "tile_matrix_set": "GoogleMapsCompatible_Level9",
        "format": "jpg",
    },
    {
        "layer_id": "VIIRS_SNPP_CorrectedReflectance_TrueColor",
        "layer_name": "VIIRS SNPP True Color",
        "description": "Daily true-color imagery from Suomi NPP VIIRS.",
        "tile_matrix_set": "GoogleMapsCompatible_Level9",
        "format": "jpg",
    },
    {
        "layer_id": "MODIS_Terra_Land_Surface_Temp_Day",
        "layer_name": "Land Surface Temperature (Day)",
        "description": "Daytime land surface temperature, useful for heatwave monitoring.",
        "tile_matrix_set": "GoogleMapsCompatible_Level7",
        "format": "png",
    },
    {
        "layer_id": "MODIS_Terra_Fires_All",
        "layer_name": "Thermal Anomalies / Fires",
        "description": "Fire and thermal anomaly detections.",
        "tile_matrix_set": "GoogleMapsCompatible_Level7",
        "format": "png",
    },
    {
        "layer_id": "IMERG_Precipitation_Rate",
        "layer_name": "Precipitation Rate",
        "description": "Near-real-time global precipitation rate (GPM IMERG).",
        "tile_matrix_set": "GoogleMapsCompatible_Level6",
        "format": "png",
    },
]


class NasaGibsClient:
    def __init__(self) -> None:
        self.base_url = settings.NASA_GIBS_BASE_URL.rstrip("/")

    def build_tile_url_template(self, layer_id: str, tile_matrix_set: str, fmt: str) -> str:
        """
        Standard GIBS WMTS REST tile URL template, using {date}/{z}/{y}/{x}
        placeholders the frontend map layer can substitute at render time.
        """
        return (
            f"{self.base_url}/wmts/epsg3857/best/{layer_id}/default/"
            f"{{date}}/{tile_matrix_set}/{{z}}/{{y}}/{{x}}.{fmt}"
        )

    def list_layers(self) -> List[dict]:
        today = date.today().isoformat()
        return [
            {
                "layer_id": layer["layer_id"],
                "layer_name": layer["layer_name"],
                "provider": "NASA_GIBS",
                "description": layer["description"],
                "tile_url_template": self.build_tile_url_template(
                    layer["layer_id"], layer["tile_matrix_set"], layer["format"]
                ),
                "default_opacity": 0.8,
                "default_date": today,
            }
            for layer in GIBS_LAYERS
        ]


nasa_gibs_client = NasaGibsClient()
