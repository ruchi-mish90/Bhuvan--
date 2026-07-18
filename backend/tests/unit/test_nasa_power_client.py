import pytest

from app.integrations.nasa.power_client import NasaPowerClient


@pytest.mark.unit
def test_transform_to_daily_records_maps_codes_and_drops_fill_values():
    client = NasaPowerClient()
    raw = {
        "properties": {
            "parameter": {
                "T2M": {"20240101": 25.3, "20240102": -999},
                "RH2M": {"20240101": 60.1, "20240102": 55.0},
            }
        }
    }
    result = client.transform_to_daily_records(raw)

    assert result["20240101"]["temperature_avg_c"] == 25.3
    assert result["20240101"]["humidity_pct"] == 60.1
    # -999 fill value must be dropped, not stored as -999
    assert "temperature_avg_c" not in result.get("20240102", {})
    assert result["20240102"]["humidity_pct"] == 55.0
