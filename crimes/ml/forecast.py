"""
Lightweight forecasting: for each city, build a monthly crime-count
time series and fit a simple linear trend to predict next month's count.

Deliberately kept dependency-light (numpy only) so it's easy to run
inside a Django management command. Swap in Prophet/ARIMA later if you
want a fancier model — the interface (city -> predicted_count) stays
the same.
"""
import numpy as np
import pandas as pd


def monthly_series(df: pd.DataFrame, city: str) -> pd.Series:
    """Return a monthly crime-count series for one city, gaps filled with 0."""
    city_df = df[df["city"] == city]
    if city_df.empty:
        return pd.Series(dtype=float)

    monthly = (
        city_df
        .set_index("date_of_occurrence")
        .resample("MS")["report_number"]
        .count()
    )
    # fill any missing months with 0 so the regression isn't skewed by gaps
    full_index = pd.date_range(monthly.index.min(), monthly.index.max(), freq="MS")
    monthly = monthly.reindex(full_index, fill_value=0)
    return monthly


def predict_next_month(monthly: pd.Series) -> float:
    """Fit y = a*x + b on the monthly counts and extrapolate one step ahead."""
    if len(monthly) < 3:
        return float(monthly.mean()) if len(monthly) else 0.0

    y = monthly.values.astype(float)
    x = np.arange(len(y))
    a, b = np.polyfit(x, y, 1)
    next_val = a * len(y) + b
    return max(0.0, float(next_val))


def trend_pct_change(monthly: pd.Series, window: int = 6) -> float:
    """
    % change between the last `window` months and the `window` months
    before that. Positive = crime rising recently, negative = falling.
    """
    if len(monthly) < window * 2:
        window = max(1, len(monthly) // 2)
        if window == 0:
            return 0.0

    recent = monthly.iloc[-window:].sum()
    previous = monthly.iloc[-2 * window:-window].sum()

    if previous == 0:
        return 100.0 if recent > 0 else 0.0

    return ((recent - previous) / previous) * 100
