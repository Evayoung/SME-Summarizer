import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
import joblib
import os
from app.domain.services.segment_meta import SEGMENT_SEQUENCE

def build_pipeline(k: int, init="k-means++", n_init=20, random_state=42) -> Pipeline:
    """Builds the final ML Pipeline with an explicit (unused) scaler slot to retain standard pipeline shape, and the KMeans estimator."""
    # We already scaled in `compute_rfm` so during training we pass scaled data to KMeans.
    # However for `predict_customer` we want to apply the same transform.
    # We construct a pipeline here simply as a container, but fit the scaler and kmeans separately in `run_segmentation`.
    return Pipeline([
        ("scaler", StandardScaler()),
        ("kmeans", KMeans(n_clusters=k, init=init, n_init=n_init, random_state=random_state))
    ])


def _normalize_series(series: pd.Series, invert: bool = False) -> pd.Series:
    if series.nunique() <= 1:
        normalized = pd.Series([0.5] * len(series), index=series.index, dtype=float)
    else:
        normalized = (series - series.min()) / (series.max() - series.min())

    return 1 - normalized if invert else normalized


def map_archetypes(centroids_df: pd.DataFrame) -> dict:
    """
    Ranks centroids by raw RFM to assign meaningful archetype names dynamically.
    Lower Recency is better, while higher Frequency/Monetary indicate stronger value.
    """
    k = len(centroids_df)

    recency_good = _normalize_series(centroids_df["Recency"], invert=True)
    frequency_good = _normalize_series(centroids_df["Frequency"])
    monetary_good = _normalize_series(centroids_df["Monetary"])
    recency_risk = _normalize_series(centroids_df["Recency"])

    value_score = (recency_good * 0.4) + (frequency_good * 0.3) + (monetary_good * 0.3)
    loyalty_score = (recency_good * 0.25) + (frequency_good * 0.4) + (monetary_good * 0.35)
    promise_score = (recency_good * 0.55) + ((1 - frequency_good) * 0.25) + ((1 - monetary_good) * 0.20)
    risk_score = (recency_risk * 0.45) + (frequency_good * 0.3) + (monetary_good * 0.25)
    lost_score = (recency_risk * 0.6) + ((1 - frequency_good) * 0.2) + ((1 - monetary_good) * 0.2)

    score_cards = {
        "Champions": value_score,
        "Loyal Customers": loyalty_score,
        "Promising": promise_score,
        "At-Risk": risk_score,
        "Lost / Hibernating": lost_score,
    }

    if k <= 2:
        ordered_names = ["Champions", "Lost / Hibernating"]
    elif k == 3:
        ordered_names = ["Champions", "Loyal Customers", "Lost / Hibernating"]
    elif k == 4:
        ordered_names = ["Champions", "Loyal Customers", "At-Risk", "Lost / Hibernating"]
    else:
        ordered_names = SEGMENT_SEQUENCE[:k]

    remaining_indices = set(centroids_df.index.tolist())
    archetypes = {}

    for name in ordered_names:
        series = score_cards[name]
        candidate_index = series.loc[list(remaining_indices)].sort_values(ascending=False).index[0]
        archetypes[centroids_df.loc[candidate_index, "cluster_label"]] = name
        remaining_indices.remove(candidate_index)

    for extra_index in sorted(remaining_indices):
        cluster_label = centroids_df.loc[extra_index, "cluster_label"]
        archetypes[cluster_label] = f"Segment {cluster_label + 1}"

    return archetypes

def run_segmentation(rfm_raw: pd.DataFrame, rfm_scaled: pd.DataFrame, k: int, scaler: StandardScaler, run_id: str, models_dir: str) -> tuple:
    """
    Runs the full K-Means pipeline for the chosen K, maps archetypes, and saves model to disk.
    Returns: (labels array, centroids DataFrame with archetype_names)
    """
    kmeans = KMeans(n_clusters=k, init="k-means++", n_init=20, random_state=42)
    labels = kmeans.fit_predict(rfm_scaled[["Recency", "Frequency", "Monetary"]])
    
    # Compute inverse centroids on the *log* scaled features before inverse_transform
    # KMeans cluster centers are in StandardScaled space
    log_centers = scaler.inverse_transform(kmeans.cluster_centers_)
    
    # The data was log1p transformed before standard scaling
    raw_centers_recency = log_centers[:, 0]  # Recency wasn't log transformed
    raw_centers_freq = np.expm1(log_centers[:, 1])
    raw_centers_monetary = np.expm1(log_centers[:, 2])

    centroids = pd.DataFrame({
        "cluster_label": range(k),
        "Recency": raw_centers_recency,
        "Frequency": raw_centers_freq,
        "Monetary": raw_centers_monetary
    })
    
    archetype_map = map_archetypes(centroids)
    centroids["archetype_name"] = centroids["cluster_label"].map(archetype_map)
    
    # Build complete pipeline object for reuse
    pipeline = Pipeline([
        ("scaler", scaler),
        ("kmeans", kmeans)
    ])
    
    os.makedirs(models_dir, exist_ok=True)
    joblib.dump(pipeline, os.path.join(models_dir, f"pipeline_{run_id}.joblib"))
    joblib.dump(archetype_map, os.path.join(models_dir, f"archetypes_{run_id}.joblib"))
    
    return labels, centroids

def predict_customer(r: float, f: float, m: float, run_id: str, models_dir: str) -> str:
    pipeline_path = os.path.join(models_dir, f"pipeline_{run_id}.joblib")
    arch_path = os.path.join(models_dir, f"archetypes_{run_id}.joblib")
    
    if not os.path.exists(pipeline_path) or not os.path.exists(arch_path):
        raise FileNotFoundError("Model files not found for this run_id.")
        
    pipeline = joblib.load(pipeline_path)
    archetypes = joblib.load(arch_path)
    
    # Apply log1p transformation to F and M before pipeline scales
    f_log = np.log1p(f)
    m_log = np.log1p(m)
    
    # The pipeline scaler expects a DataFrame or 2D array
    X = pd.DataFrame({"Recency": [r], "Frequency": [f_log], "Monetary": [m_log]})
    
    # Pipeline handles scaling + kmeans prediction
    label = pipeline.predict(X)[0]
    
    return archetypes[label]
