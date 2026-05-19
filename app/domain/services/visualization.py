import pandas as pd
from sklearn.decomposition import PCA
import plotly.graph_objects as go
import plotly.offline as pyo
from fasthtml.common import NotStr

def pca_coordinates(rfm_scaled: pd.DataFrame, labels: list) -> list[dict]:
    """
    Fits PCA(n_components=2) on scaled RFM data for 2D visualization.
    Returns a list of dictionaries.
    """
    X = rfm_scaled[["Recency", "Frequency", "Monetary"]]
    
    # Needs at least 2 samples, but we assume we have many more
    pca = PCA(n_components=2, random_state=42)
    coords = pca.fit_transform(X)
    
    results = []
    for i in range(len(coords)):
        results.append({
            "x": float(coords[i, 0]),
            "y": float(coords[i, 1]),
            "cluster": int(labels[i]),
            "customer_id": str(rfm_scaled.iloc[i]["customer_id"])
        })
        
    return results

def elbow_chart_data(metrics_dict: dict) -> dict:
    """
    Formats the evaluation metrics dictionary into Plotly-ready traces.
    """
    return {
        "k_values": metrics_dict["k_values"],
        "wcss": metrics_dict["wcss"],
        "silhouette": metrics_dict["silhouette"],
        "davies_bouldin": metrics_dict.get("davies_bouldin", [])
    }

def plotly_div(fig: go.Figure) -> NotStr:
    """
    Converts a Plotly Figure into an embeddable HTML div string wrapped in FastHTML NotStr.
    """
    html_str = pyo.plot(fig, output_type="div", include_plotlyjs="cdn")
    return NotStr(html_str)
