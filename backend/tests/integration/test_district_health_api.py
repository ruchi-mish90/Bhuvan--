import uuid

import pytest


@pytest.mark.integration
async def test_list_district_health_empty(client):
    response = await client.get("/api/district-health")
    assert response.status_code == 200
    body = response.json()
    assert body["districts"] == []
    assert body["national_avg_health_score"] == 0.0


@pytest.mark.integration
async def test_list_district_health_with_district(client, sample_district):
    response = await client.get("/api/district-health")
    assert response.status_code == 200
    body = response.json()
    assert len(body["districts"]) == 1

    row = body["districts"][0]
    assert row["district_id"] == str(sample_district.id)
    assert 0.0 <= row["health_score"] <= 100.0
    assert row["health_status"] in {"excellent", "good", "moderate", "poor", "critical"}
    assert row["has_data"] is False  # no climate_data rows seeded yet


@pytest.mark.integration
async def test_get_district_health_detail(client, sample_district, sample_climate_data):
    response = await client.get(f"/api/district-health/{sample_district.id}")
    assert response.status_code == 200
    body = response.json()
    assert body["district_id"] == str(sample_district.id)
    assert isinstance(body["trend"], list)


@pytest.mark.integration
async def test_get_district_health_not_found(client):
    response = await client.get(f"/api/district-health/{uuid.uuid4()}")
    assert response.status_code == 404
