import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, davies_bouldin_score


def find_optimal_k(rfm_scaled: pd.DataFrame, k_range=range(2, 11)) -> dict:
    """
    Evaluates K-Means clustering across a range of k values to compute metrics.
    Returns a dict of arrays for WCSS, Silhouette, and Davies-Bouldin.
    """
    X = rfm_scaled[["Recency", "Frequency", "Monetary"]]
    
    results = {
        "k_values": list(k_range),
        "wcss": [],
        "silhouette": [],
        "davies_bouldin": []
    }
    
    # If the dataset is smaller than the max K we test, cap the K range
    max_k = min(max(k_range), len(X) - 1)
    results["k_values"] = list(range(2, max_k + 1))
    
    for k in results["k_values"]:
        kmeans = KMeans(n_clusters=k, init="k-means++", n_init=20, random_state=42)
        labels = kmeans.fit_predict(X)
        
        results["wcss"].append(float(kmeans.inertia_))
        results["silhouette"].append(float(silhouette_score(X, labels)))
        results["davies_bouldin"].append(float(davies_bouldin_score(X, labels)))
        
    return results

def select_best_k(metrics_dict: dict, preferred_k: int = 5, silhouette_tolerance: float = 0.08) -> int:
    """
    Selects K using silhouette quality first, but prefers a richer five-segment solution
    when it remains close to the best score for business-friendly profiling.
    """
    if not metrics_dict["silhouette"]:
        return 2  # Fallback

    best_idx = metrics_dict["silhouette"].index(max(metrics_dict["silhouette"]))
    best_k = metrics_dict["k_values"][best_idx]
    best_silhouette = metrics_dict["silhouette"][best_idx]

    if preferred_k in metrics_dict["k_values"]:
        preferred_idx = metrics_dict["k_values"].index(preferred_k)
        preferred_silhouette = metrics_dict["silhouette"][preferred_idx]

        if (best_silhouette - preferred_silhouette) <= silhouette_tolerance:
            return preferred_k

    return best_k
