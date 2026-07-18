from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.integration
async def test_run_simulation_queues_task(client, sample_district):
    mock_result = MagicMock()
    mock_result.id = "fake-celery-task-id"

    with patch(
        "app.workers.tasks.simulation_tasks.run_simulation_task.delay", return_value=mock_result
    ):
        response = await client.post(
            "/api/simulation/run",
            json={
                "district_id": str(sample_district.id),
                "disaster_type": "flood",
                "parameters": {"intensity": 0.7},
            },
        )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert body["district_id"] == str(sample_district.id)


@pytest.mark.integration
async def test_get_simulation_not_found(client):
    import uuid

    response = await client.get(f"/api/simulation/{uuid.uuid4()}")
    assert response.status_code == 404


@pytest.mark.integration
async def test_generate_report_queues_task(client):
    mock_result = MagicMock()
    mock_result.id = "fake-celery-task-id"

    with patch(
        "app.workers.tasks.report_tasks.generate_report_task.delay", return_value=mock_result
    ):
        response = await client.post(
            "/api/reports/generate",
            json={"title": "Test Report", "report_type": "custom", "parameters": {}},
        )

    assert response.status_code == 202
    body = response.json()
    assert body["title"] == "Test Report"
    assert body["status"] == "pending"


@pytest.mark.integration
async def test_download_report_not_ready(client):
    import uuid

    response = await client.get(f"/api/reports/download/{uuid.uuid4()}")
    assert response.status_code == 404
