"""
Pure unit tests for the risk-level classification helper. The scoring
formulas themselves need climate history from the DB (see
test_disaster_service.py integration test), but the score->level mapping
is pure logic and worth covering in isolation.
"""
import pytest

from app.models.forecast import RiskLevel
from app.services.disaster_service import _risk_level_from_score


@pytest.mark.unit
@pytest.mark.parametrize(
    "score,expected",
    [
        (0, RiskLevel.LOW),
        (24.9, RiskLevel.LOW),
        (25, RiskLevel.MODERATE),
        (49.9, RiskLevel.MODERATE),
        (50, RiskLevel.HIGH),
        (74.9, RiskLevel.HIGH),
        (75, RiskLevel.SEVERE),
        (100, RiskLevel.SEVERE),
    ],
)
def test_risk_level_from_score(score, expected):
    assert _risk_level_from_score(score) == expected
