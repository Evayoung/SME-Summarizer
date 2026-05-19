import json
import os
import uuid

import pandas as pd
from fasthtml.common import Response
from faststrap import Alert
from starlette.requests import Request

from app.domain.models.customer import Customer
from app.domain.models.segment import SegmentAssignment, SegmentationRun
from app.domain.models.transaction import Transaction
from app.domain.services.auth import require_user
from app.domain.services.evaluation import find_optimal_k, select_best_k
from app.domain.services.features import DERIVED_AMOUNT_SENTINEL, clean_data, compute_rfm
from app.domain.services.pipeline import run_segmentation
from app.domain.services.visualization import elbow_chart_data, pca_coordinates
from app.infrastructure.database.session import get_db

BATCH_SIZE = 5000


def _chunked(sequence, size):
    for index in range(0, len(sequence), size):
        yield sequence[index:index + size]


def _owned_customer_ref(user_id: int, customer_ref: str) -> str:
    return f"{user_id}::{customer_ref}"


def _persist_customers(db, cleaned_df: pd.DataFrame, user_id: int):
    customer_refs = [_owned_customer_ref(user_id, ref) for ref in cleaned_df["customer_id"].astype(str).unique().tolist()]
    existing_refs = set()

    for chunk in _chunked(customer_refs, 1000):
        rows = db.query(Customer.customer_ref).filter(Customer.customer_ref.in_(chunk)).all()
        existing_refs.update(row[0] for row in rows)

    new_customers = [{"user_id": user_id, "customer_ref": ref} for ref in customer_refs if ref not in existing_refs]
    for chunk in _chunked(new_customers, BATCH_SIZE):
        db.bulk_insert_mappings(Customer, chunk)


def _persist_transactions(db, cleaned_df: pd.DataFrame, user_id: int):
    transaction_rows = []

    for row in cleaned_df.itertuples(index=False):
        transaction_rows.append(
            {
                "user_id": user_id,
                "customer_ref": _owned_customer_ref(user_id, str(row.customer_id)),
                "transaction_date": row.transaction_date.date() if hasattr(row.transaction_date, "date") else row.transaction_date,
                "transaction_amount": float(row.transaction_amount),
                "product_category": None,
            }
        )

    for chunk in _chunked(transaction_rows, BATCH_SIZE):
        db.bulk_insert_mappings(Transaction, chunk)


def _persist_assignments(db, rfm_raw: pd.DataFrame, labels, centroids: pd.DataFrame, run_id: str, user_id: int):
    centroid_lookup = centroids.set_index("cluster_label")["archetype_name"].to_dict()
    assignment_rows = []

    for index, row in rfm_raw.iterrows():
        cluster_label = int(labels[index])
        assignment_rows.append(
            {
                "user_id": user_id,
                "customer_ref": str(row["customer_id"]),
                "cluster_label": cluster_label,
                "archetype_name": centroid_lookup[cluster_label],
                "recency_value": float(row["Recency"]),
                "frequency_value": float(row["Frequency"]),
                "monetary_value": float(row["Monetary"]),
                "run_id": run_id,
            }
        )

    for chunk in _chunked(assignment_rows, BATCH_SIZE):
        db.bulk_insert_mappings(SegmentAssignment, chunk)


def setup_segment_routes(app, temp_storage):
    @app.post("/segment")
    async def run_segmentation_pipeline(req: Request):
        db_gen = get_db()
        db = next(db_gen)
        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect
        finally:
            db.close()

        form = await req.form()
        session_id = form.get("session_id", "").strip()
        uploaded_filename = form.get("uploaded_filename", "").strip() or "uploaded_file.csv"
        col_customer = form.get("col_customer", "").strip()
        col_date = form.get("col_date", "").strip()
        col_amount = form.get("col_amount", "").strip()
        derived_quantity_col = form.get("derived_quantity_col", "").strip()
        derived_unit_price_col = form.get("derived_unit_price_col", "").strip()

        if not col_customer or not col_date or not col_amount:
            return Alert("Missing column mapping. Please select Customer ID, Date, and Amount columns.", variant="danger", dismissible=True)

        if session_id not in temp_storage:
            return Alert("Session expired or file not found. Please re-upload.", variant="danger", dismissible=True)

        session_entry = temp_storage[session_id]
        if session_entry.get("user_id") != user.id:
            temp_storage.pop(session_id, None)
            return Alert("This upload session does not belong to your account. Please upload again.", variant="danger", dismissible=True)
        filepath = session_entry["path"]
        encoding = session_entry.get("encoding", "utf-8")

        try:
            df = pd.read_csv(filepath, encoding=encoding)
        except UnicodeDecodeError:
            try:
                df = pd.read_csv(filepath, encoding="latin-1")
            except Exception as exc:
                return Alert(f"Could not read dataset encoding: {str(exc)}", variant="danger", dismissible=True)
        except Exception as exc:
            return Alert(f"Error reading CSV: {str(exc)}", variant="danger", dismissible=True)

        col_map = {
            "customer_id": col_customer,
            "transaction_date": col_date,
            "transaction_amount": col_amount,
        }
        if col_amount == DERIVED_AMOUNT_SENTINEL:
            col_map["quantity_column"] = derived_quantity_col
            col_map["unit_price_column"] = derived_unit_price_col

        model_paths = []
        try:
            cleaned_df = clean_data(df, col_map)
            if cleaned_df["customer_id"].nunique() < 10:
                return Alert("Not enough unique customers to segment (need at least 10).", variant="warning", dismissible=True)

            rfm_raw, rfm_scaled, scaler = compute_rfm(cleaned_df)
            metrics = find_optimal_k(rfm_scaled)
            optimal_k = select_best_k(metrics)

            run_id = str(uuid.uuid4())
            models_dir = os.environ.get("MODELS_DIR", "app/presentation/assets/models")
            labels, centroids = run_segmentation(rfm_raw, rfm_scaled, optimal_k, scaler, run_id, models_dir)
            model_paths = [
                os.path.join(models_dir, f"pipeline_{run_id}.joblib"),
                os.path.join(models_dir, f"archetypes_{run_id}.joblib"),
            ]

            pca_data = pca_coordinates(rfm_scaled, labels)
            metrics_payload = elbow_chart_data(metrics)
        except Exception as exc:
            return Alert(f"Error during segmentation: {str(exc)}", variant="danger", dismissible=True)

        db_gen = get_db()
        db = next(db_gen)

        try:
            run_record = SegmentationRun(
                user_id=user.id,
                run_id=run_id,
                num_clusters=optimal_k,
                silhouette_score=metrics["silhouette"][metrics["k_values"].index(optimal_k)],
                davies_bouldin=metrics["davies_bouldin"][metrics["k_values"].index(optimal_k)],
                wcss=metrics["wcss"][metrics["k_values"].index(optimal_k)],
                total_customers=len(rfm_raw),
                filename=uploaded_filename,
                metrics_json=json.dumps(metrics_payload),
                pca_json=json.dumps(pca_data),
            )
            db.add(run_record)
            db.flush()

            _persist_customers(db, cleaned_df, user.id)
            _persist_transactions(db, cleaned_df, user.id)
            _persist_assignments(db, rfm_raw, labels, centroids, run_id, user.id)

            db.commit()
        except Exception as exc:
            db.rollback()
            for path in model_paths:
                if os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            return Alert(f"Database error during segmentation: {str(exc)}", variant="danger", dismissible=True)
        finally:
            db.close()
            if os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except OSError:
                    pass
            temp_storage.pop(session_id, None)

        return Response("", status_code=200, headers={"HX-Redirect": f"/dashboard?run_id={run_id}"})
