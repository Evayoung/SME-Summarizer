import pandas as pd
import numpy as np
from datetime import timedelta
from sklearn.preprocessing import StandardScaler


DERIVED_AMOUNT_SENTINEL = "__derived_amount__"


def _winsorize_outliers(series: pd.Series) -> pd.Series:
    q1 = series.quantile(0.25)
    q3 = series.quantile(0.75)
    iqr = q3 - q1
    upper_fence = q3 + (1.5 * iqr)
    percentile_cap = series.quantile(0.99)
    cap_value = min(upper_fence, percentile_cap)

    if pd.isna(cap_value) or not np.isfinite(cap_value):
        return series

    if (series > upper_fence).any():
        return series.clip(upper=cap_value)

    return series


def clean_data(df: pd.DataFrame, column_map: dict) -> pd.DataFrame:
    """
    Cleans raw transaction DataFrame based on user column mapping.
    column_map should have keys: "customer_id", "transaction_date", "transaction_amount"
    """
    mapped_df = pd.DataFrame()
    mapped_df["customer_id"] = df[column_map["customer_id"]]
    mapped_df["transaction_date"] = df[column_map["transaction_date"]]

    amount_selector = column_map["transaction_amount"]
    if amount_selector == DERIVED_AMOUNT_SENTINEL:
        quantity_column = column_map.get("quantity_column")
        unit_price_column = column_map.get("unit_price_column")

        if not quantity_column or not unit_price_column:
            raise ValueError("Derived transaction amount requires quantity and unit price columns.")

        quantity = pd.to_numeric(df[quantity_column], errors="coerce")
        unit_price = pd.to_numeric(df[unit_price_column], errors="coerce")
        mapped_df["transaction_amount"] = quantity * unit_price
    else:
        mapped_df["transaction_amount"] = df[amount_selector]

    # Drop missing customer IDs
    mapped_df = mapped_df.dropna(subset=["customer_id"])
    
    # Cast customer_id to string and strip empty spaces
    mapped_df["customer_id"] = mapped_df["customer_id"].astype(str).str.strip()
    mapped_df = mapped_df[mapped_df["customer_id"] != ""]

    # Parse dates
    mapped_df["transaction_date"] = pd.to_datetime(mapped_df["transaction_date"], errors="coerce")
    mapped_df = mapped_df.dropna(subset=["transaction_date"])

    # Clean amounts (remove currency strings, commas)
    if mapped_df["transaction_amount"].dtype == object:
        mapped_df["transaction_amount"] = (
            mapped_df["transaction_amount"]
            .astype(str)
            .str.replace(r"[^\d.-]", "", regex=True)
        )
    mapped_df["transaction_amount"] = pd.to_numeric(mapped_df["transaction_amount"], errors="coerce")
    mapped_df = mapped_df.dropna(subset=["transaction_amount"])

    # Drop zero or negative amounts
    mapped_df = mapped_df[mapped_df["transaction_amount"] > 0]

    # Drop exact duplicates on the core customer transaction identity
    mapped_df = mapped_df.drop_duplicates(
        subset=["customer_id", "transaction_date", "transaction_amount"]
    )

    return mapped_df.reset_index(drop=True)

def compute_rfm(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, StandardScaler]:
    """
    Groups clean transactions by customer_id and computes standard RFM.
    Applies log1p to F/M and Standard Scales all three features.
    Returns: (raw RFM DataFrame, scaled RFM DataFrame, fitted StandardScaler)
    """
    snapshot_date = df["transaction_date"].max() + timedelta(days=1)

    rfm_raw = df.groupby("customer_id").agg(
        Recency=("transaction_date", lambda x: (snapshot_date - x.max()).days),
        Frequency=("customer_id", "count"),
        Monetary=("transaction_amount", "sum")
    ).reset_index()

    # Cap extreme values so one-off outliers do not dominate K-Means distance calculations.
    rfm_raw["Frequency"] = _winsorize_outliers(rfm_raw["Frequency"])
    rfm_raw["Monetary"] = _winsorize_outliers(rfm_raw["Monetary"])

    # Apply log1p scaling to handle skewness in F and M
    rfm_log = rfm_raw.copy()
    rfm_log["Frequency"] = np.log1p(rfm_log["Frequency"])
    rfm_log["Monetary"] = np.log1p(rfm_log["Monetary"])

    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(rfm_log[["Recency", "Frequency", "Monetary"]])
    
    rfm_scaled = rfm_raw[["customer_id"]].copy()
    rfm_scaled["Recency"] = scaled_features[:, 0]
    rfm_scaled["Frequency"] = scaled_features[:, 1]
    rfm_scaled["Monetary"] = scaled_features[:, 2]

    return rfm_raw, rfm_scaled, scaler
