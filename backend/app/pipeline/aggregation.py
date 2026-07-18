"""
District aggregation stage: rolls raw point/grid data up to district-level
daily summaries. Currently a straight passthrough since NASA POWER is
already queried per district centroid; this stage exists as the seam
where state/national rollups or multi-point averaging (e.g. several grid
cells per large district) would be added.
"""
import pandas as pd


def aggregate_to_district_daily(df: pd.DataFrame, group_cols: list[str] = None) -> pd.DataFrame:
    group_cols = group_cols or ["district_id", "record_date"]
    numeric_cols = [c for c in df.columns if c not in group_cols and pd.api.types.is_numeric_dtype(df[c])]
    if not numeric_cols:
        return df
    return df.groupby(group_cols, as_index=False)[numeric_cols].mean()
