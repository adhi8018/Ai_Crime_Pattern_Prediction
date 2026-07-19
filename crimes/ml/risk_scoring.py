"""
Core risk-scoring engine.

For every city we compute five 0-1 normalized components:
  - volume_score       : how many crimes, relative to other cities
  - severity_score      : how severe the average crime is, relative to other cities
  - weapon_rate          : % of crimes involving a weapon
  - unresolved_rate       : % of cases NOT closed
  - trend_score          : recent 6mo vs previous 6mo % change, normalized

These are combined into a single weighted `risk_score`, and cities are
split into Red / Yellow / Green zones by tertile (top third = Red,
middle third = Yellow, bottom third = Green). Tertiles are used
instead of fixed thresholds because they give a meaningful *relative*
ranking even when absolute crime counts are close across cities.
"""
import pandas as pd
from . import ml_models

from .severity import get_severity
from .city_coords import CITY_COORDS
from . import forecast as fc

# Weights must sum to 1.0 — tune these to change what "risk" emphasizes.
WEIGHTS = {
    "volume_score": 0.30,
    "severity_score": 0.30,
    "weapon_rate": 0.15,
    "unresolved_rate": 0.15,
    "trend_score": 0.10,
}


def _minmax(series: pd.Series) -> pd.Series:
    lo, hi = series.min(), series.max()
    if hi == lo:
        return pd.Series(0.5, index=series.index)  # all equal -> neutral mid score
    return (series - lo) / (hi - lo)


def build_dataframe_from_queryset(queryset) -> pd.DataFrame:
    """Convert a Crime queryset into a pandas DataFrame ready for scoring."""
    df = pd.DataFrame.from_records(
        queryset.values(
            "report_number", "city", "crime_description", "weapon_used",
            "case_closed", "date_of_occurrence",
        )
    )
    if df.empty:
        return df
    df["date_of_occurrence"] = pd.to_datetime(df["date_of_occurrence"])
    df["severity"] = df["crime_description"].apply(get_severity)
    return df


def compute_city_profiles(df: pd.DataFrame) -> list[dict]:
    """Given the full crimes dataframe, return one risk profile dict per city."""
    if df.empty:
        return []

    rows = []
    monthly_by_city = {}  # collected once, reused by the pooled forecasting model below

    for city, city_df in df.groupby("city"):
        coords = CITY_COORDS.get(city)
        if coords is None:
            continue

        total = len(city_df)
        avg_severity = city_df["severity"].mean()
        weapon_rate = city_df["weapon_used"].notna().mean() * 100
        unresolved_rate = (city_df["case_closed"] == "No").mean() * 100

        monthly = fc.monthly_series(df, city)
        monthly_by_city[city] = monthly
        trend_pct = fc.trend_pct_change(monthly)

        rows.append({
            "city": city,
            "latitude": coords[0],
            "longitude": coords[1],
            "total_crimes": total,
            "avg_severity_raw": avg_severity,
            "weapon_rate": round(weapon_rate, 2),
            "unresolved_rate": round(unresolved_rate, 2),
            "trend_pct_raw": trend_pct,
        })

    result_df = pd.DataFrame(rows)
    if result_df.empty:
        return []

    # ML forecast: ONE RandomForestRegressor trained on lag-features
    # pooled across every city, instead of a per-city straight-line fit.
    predictions, _model, _feature_cols = ml_models.train_and_forecast(monthly_by_city)
    result_df["predicted_next_month_crimes"] = result_df["city"].map(
        lambda c: round(predictions.get(c, 0.0), 1)
    )

    # Normalize the components that need cross-city comparison
    result_df["volume_score"] = _minmax(result_df["total_crimes"])
    result_df["severity_score"] = _minmax(result_df["avg_severity_raw"])
    result_df["trend_score"] = _minmax(result_df["trend_pct_raw"])
    # weapon_rate / unresolved_rate are already 0-100 percentages -> scale to 0-1
    result_df["weapon_rate_norm"] = result_df["weapon_rate"] / 100
    result_df["unresolved_rate_norm"] = result_df["unresolved_rate"] / 100

    result_df["risk_score"] = (
        WEIGHTS["volume_score"] * result_df["volume_score"]
        + WEIGHTS["severity_score"] * result_df["severity_score"]
        + WEIGHTS["weapon_rate"] * result_df["weapon_rate_norm"]
        + WEIGHTS["unresolved_rate"] * result_df["unresolved_rate_norm"]
        + WEIGHTS["trend_score"] * result_df["trend_score"]
    )

    # ML zone classification: KMeans clustering on the normalized risk
    # components, relabeled by mean risk_score so clusters always map
    # to Green (lowest) / Yellow (mid) / Red (highest) consistently.
    cluster_features = [
        "volume_score", "severity_score", "weapon_rate_norm",
        "unresolved_rate_norm", "trend_score",
    ]
    result_df["zone"] = ml_models.cluster_zones(result_df, cluster_features)

    return result_df.to_dict(orient="records")
