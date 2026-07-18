import pytest

from app.pipeline.validation import validate_record


@pytest.mark.unit
def test_validate_record_accepts_plausible_values():
    record = {
        "temperature_avg_c": 28.5,
        "humidity_pct": 65,
        "precipitation_mm": 12.3,
        "wind_speed_ms": 4.1,
    }
    assert validate_record(record) is True


@pytest.mark.unit
def test_validate_record_rejects_out_of_range_temperature():
    record = {"temperature_avg_c": 999}  # NASA POWER fill-value artifact
    assert validate_record(record) is False


@pytest.mark.unit
def test_validate_record_rejects_negative_humidity():
    record = {"humidity_pct": -5}
    assert validate_record(record) is False


@pytest.mark.unit
def test_validate_record_ignores_missing_fields():
    record = {"temperature_avg_c": None}
    assert validate_record(record) is True
