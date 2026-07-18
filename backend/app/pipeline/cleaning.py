"""
Cleaning stage: fills small gaps via linear interpolation and clips
outliers using a rolling median, operating on a pandas DataFrame of daily
records for a single district.
"""
import pandas as pd


def clean_daily_series(df: pd.DataFrame, numeric_columns: list[str]) -> pd.DataFrame:
    df = df.sort_values("record_date").copy()

    for col in numeric_columns:
        if col not in df.columns:
            continue
        # Linear interpolation for isolated missing days
        df[col] = df[col].interpolate(method="linear", limit=3, limit_direction="both")

        # Clip extreme single-day spikes relative to a 5-day rolling median
        rolling_median = df[col].rolling(window=5, center=True, min_periods=1).median()
        deviation = (df[col] - rolling_median).abs()
        threshold = rolling_median.abs() * 3 + 1e-6
        df.loc[deviation > threshold, col] = rolling_median

    return df
