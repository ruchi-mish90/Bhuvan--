import pytest

from app.models.forecast import DisasterType
from app.services.disaster_service import DisasterService


@pytest.mark.integration
async def test_flood_score_rises_with_heavy_precipitation(db_session, sample_district):
    from datetime import date, timedelta
    from app.repositories.climate_repository import ClimateRepository

    repo = ClimateRepository(db_session)
    for i in range(14):
        await repo.create(
            district_id=sample_district.id,
            record_date=date.today() - timedelta(days=13 - i),
            precipitation_mm=30.0,  # 14 * 30 = 420mm, well past our 300mm saturation point
            source="TEST",
        )

    service = DisasterService(db_session)
    result = await service.score_district(sample_district.id, DisasterType.FLOOD)
    assert result["score"] == 100.0  # capped at saturation
    # Only 14 rows exist in this test DB -- well under the ML model's
    # MIN_TRAINING_ROWS threshold, so this should be on the labeled fallback.
    assert result["model_version"] == "heuristic-v1-fallback"


@pytest.mark.integration
async def test_flood_score_zero_with_no_history(db_session, sample_district):
    service = DisasterService(db_session)
    result = await service.score_district(sample_district.id, DisasterType.FLOOD)
    assert result["score"] == 0.0


@pytest.mark.integration
async def test_generate_forecast_persists_row(db_session, sample_district, sample_climate_data):
    service = DisasterService(db_session)
    forecast = await service.generate_forecast_for_district(sample_district.id, DisasterType.HEATWAVE)
    assert forecast.id is not None
    assert forecast.district_id == sample_district.id
    assert forecast.disaster_type == DisasterType.HEATWAVE
    assert 0 <= forecast.risk_score <= 100
