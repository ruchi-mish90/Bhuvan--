"""
Force-train every model (flood, cyclone, drought, heatwave, aqi) against
whatever real data currently exists in climate_data, and print each one's
genuine validation MAE / R2 / sample count / top contributing factors.

This bypasses the 6-hour cache so you always see a fresh number, and is the
most direct way to answer "is this actually trained on real data, and how
good is it" without trusting anything secondhand.

Usage:
    cd backend
    python scripts/train_and_report.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import AsyncSessionLocal  # noqa: E402
from app.ml import features as feat  # noqa: E402
from app.ml import risk_models  # noqa: E402
from app.repositories.climate_repository import ClimateRepository  # noqa: E402
from app.repositories.district_repository import DistrictRepository  # noqa: E402

DISASTER_KEYS = ["flood", "cyclone", "drought", "heatwave", "aqi"]


def _clear_cached_artifacts():
    """Delete cached model artifacts so every run here is a genuine fresh
    fit against the current database contents, not a stale 6-hour-old cache."""
    artifact_dir = Path(__file__).parent.parent / "app" / "ml" / "artifacts"
    if not artifact_dir.exists():
        return
    for f in artifact_dir.glob("*"):
        f.unlink()


async def main():
    _clear_cached_artifacts()

    async with AsyncSessionLocal() as session:
        climate_repo = ClimateRepository(session)
        district_repo = DistrictRepository(session)

        districts = await district_repo.list(limit=1000)
        all_history = await climate_repo.get_all_history()
        pooled_df = feat.climate_rows_to_frame(all_history)

        print(f"\nDistricts in DB:        {len(districts)}")
        print(f"Total climate_data rows: {len(all_history)}")
        if pooled_df.empty:
            print(
                "\nNo climate data found. Run the backfill first:\n"
                "    python scripts/backfill_climate.py 2023-01-01 2026-07-10\n"
            )
            return

        earliest = pooled_df["record_date"].min().date()
        latest = pooled_df["record_date"].max().date()
        print(f"Date range:             {earliest} -> {latest}\n")
        print("=" * 78)

        coastal_scores = {
            str(d.id): feat.coastal_proximity_score(d.latitude, d.longitude)
            for d in districts
            if d.latitude is not None and d.longitude is not None
        }

        for key in DISASTER_KEYS:
            trained = risk_models.get_or_train(
                pooled_df, key, horizon_days=7 if key != "aqi" else 3,
                coastal_scores=coastal_scores if key == "cyclone" else None,
            )
            meta = trained.to_metadata_dict()
            print(f"\n{key.upper()}  (predicting: {meta['metric']}, {meta['horizon_days']}-day horizon)")
            print("-" * 78)
            if not meta["sufficient_data"]:
                print(
                    f"  NOT ENOUGH DATA YET — only {trained.n_samples} usable rows "
                    f"(need {risk_models.MIN_TRAINING_ROWS}+)."
                )
                print("  Falling back to heuristic formula until more history accumulates.")
                continue

            print(f"  Training rows used:     {meta['n_samples']}")
            print(f"  Validation MAE:         {meta['mae']}  (avg error, in the metric's own units)")
            print(f"  Validation R2:          {meta['r2']}  (1.0 = perfect, 0 = no better than guessing the mean)")
            print("  Top contributing factors:")
            for factor in meta["top_factors"][:5]:
                print(f"    - {factor['factor']}: {factor['importance_pct']}%")
            if meta["missing_signals"]:
                print(f"  Signals this model does NOT have: {', '.join(meta['missing_signals'])}")

        print("\n" + "=" * 78)
        print(
            "\nNote on R2: for daily weather-metric prediction (not classification), "
            "R2 in the 0.3-0.7 range is typical and usable for a risk-percentile score. "
            "Negative R2 means the model is currently worse than a flat average -- usually "
            "a sign there isn't enough history yet or the season hasn't cycled through the "
            "data yet. More backfilled history (multiple years, so the model sees full "
            "seasonal cycles) is the single biggest lever for improving these numbers.\n"
        )


if __name__ == "__main__":
    asyncio.run(main())
