"""
Real ML layer for the risk-scoring pipeline:

1. cluster_zones()      -> KMeans clustering assigns Red/Yellow/Green,
                           replacing the old pd.qcut tertile split.
2. train_and_forecast() -> a RandomForestRegressor trained on lag
                           features (pooled across all cities) predicts
                           next month's crime count, replacing the old
                           single-city straight-line fit.
"""
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler

RANDOM_STATE = 42


def cluster_zones(feature_df: pd.DataFrame, feature_cols: list) -> pd.Series:
    """
    KMeans on the normalized risk components -> 3 clusters.
    KMeans cluster IDs (0,1,2) are arbitrary/unordered, so we relabel
    them by mean risk_score, low -> high, so the colors always mean
    the same thing regardless of which cluster ID KMeans assigned.
    """
    X = feature_df[feature_cols].values
    X_scaled = StandardScaler().fit_transform(X)

    kmeans = KMeans(n_clusters=3, random_state=RANDOM_STATE, n_init=10)
    raw_labels = kmeans.fit_predict(X_scaled)

    tmp = feature_df.copy()
    tmp["_cluster"] = raw_labels
    cluster_order = (
        tmp.groupby("_cluster")["risk_score"].mean().sort_values().index.tolist()
    )
    label_map = {cluster_order[0]: "Green", cluster_order[1]: "Yellow", cluster_order[2]: "Red"}
    return tmp["_cluster"].map(label_map)


def _build_training_rows(monthly_by_city: dict, lags: int = 3) -> pd.DataFrame:
    """Turn each city's monthly series into supervised rows: lag features -> target."""
    rows = []
    for city, series in monthly_by_city.items():
        values = series.values
        for i in range(lags, len(values)):
            rows.append({
                "city": city,
                "lag_1": values[i - 1],
                "lag_2": values[i - 2],
                "lag_3": values[i - 3],
                "rolling_mean_3": values[i - 3:i].mean(),
                "target": values[i],
            })
    return pd.DataFrame(rows)


def train_and_forecast(monthly_by_city: dict, lags: int = 3):
    """
    Trains ONE RandomForestRegressor on pooled lag-features from every
    city, then predicts next month's count per city from its most
    recent lags. Returns (predictions_dict, model, feature_cols).
    """
    train_df = _build_training_rows(monthly_by_city, lags=lags)
    if train_df.empty:
        return {city: 0.0 for city in monthly_by_city}, None, []

    train_df = pd.get_dummies(train_df, columns=["city"], prefix="city")
    feature_cols = [c for c in train_df.columns if c != "target"]

    model = RandomForestRegressor(n_estimators=200, random_state=RANDOM_STATE, max_depth=8)
    model.fit(train_df[feature_cols], train_df["target"])

    predictions = {}
    for city, series in monthly_by_city.items():
        values = series.values
        if len(values) < lags:
            predictions[city] = float(values.mean()) if len(values) else 0.0
            continue
        row = {col: 0 for col in feature_cols}
        row["lag_1"] = values[-1]
        row["lag_2"] = values[-2]
        row["lag_3"] = values[-3]
        row["rolling_mean_3"] = values[-3:].mean()
        city_col = f"city_{city}"
        if city_col in row:
            row[city_col] = 1
        X_pred = pd.DataFrame([row])[feature_cols]
        predictions[city] = max(0.0, float(model.predict(X_pred)[0]))

    return predictions, model, feature_cols