"""
Transformation stage: normalizes units and derives features used by the
disaster risk scoring model (e.g. heat index, rolling precipitation sum).
"""
import pandas as pd


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    if {"temperature_avg_c", "humidity_pct"}.issubset(df.columns):
        # Simplified heat index approximation (Rothfusz-style, Celsius)
        t = df["temperature_avg_c"]
        rh = df["humidity_pct"]
        df["heat_index_c"] = t + 0.33 * (rh / 100 * 6.105 * (17.27 * t / (237.7 + t)).apply(
            lambda x: 2.71828 ** x
        )) - 0.70 * 0 - 4.00

    if "precipitation_mm" in df.columns:
        df["precipitation_7day_sum"] = df["precipitation_mm"].rolling(7, min_periods=1).sum()
        df["precipitation_14day_sum"] = df["precipitation_mm"].rolling(14, min_periods=1).sum()

    if "wind_speed_ms" in df.columns:
        df["wind_speed_14day_max"] = df["wind_speed_ms"].rolling(14, min_periods=1).max()

    return df
