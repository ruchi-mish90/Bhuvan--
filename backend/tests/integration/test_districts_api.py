import pytest


@pytest.mark.integration
async def test_health_check(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.integration
async def test_list_districts_empty(client):
    response = await client.get("/api/districts")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.integration
async def test_get_district_by_id(client, sample_district):
    response = await client.get(f"/api/districts/{sample_district.id}")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Test District"
    assert body["code"] == "TS-TST"


@pytest.mark.integration
async def test_get_district_not_found(client):
    import uuid

    response = await client.get(f"/api/districts/{uuid.uuid4()}")
    assert response.status_code == 404
