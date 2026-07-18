import pytest


@pytest.mark.integration
async def test_climate_history_returns_seeded_rows(client, sample_climate_data, sample_district):
    response = await client.get(
        "/api/climate/history",
        params={"district_id": str(sample_district.id)},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 10
    assert body[0]["district_id"] == str(sample_district.id)


@pytest.mark.integration
async def test_climate_trends_detects_rising_trend(client, sample_climate_data, sample_district):
    response = await client.get(
        "/api/climate/trends",
        params={"district_id": str(sample_district.id), "metric": "temperature_avg_c", "days": 30},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["trend_direction"] == "rising"
    assert body["change_pct"] > 0
