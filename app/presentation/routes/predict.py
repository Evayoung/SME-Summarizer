import os

from fasthtml.common import Button, Div, Form, H2, Input, NotStr, Option, P, Select, Span
from starlette.requests import Request
from app.domain.models.segment import SegmentAssignment, SegmentationRun
from app.domain.services.auth import require_user, user_display_name
from app.domain.services.pipeline import predict_customer
from app.domain.services.segment_meta import (
    SEGMENT_SEQUENCE,
    segment_action,
    segment_color,
    segment_description,
)
from app.infrastructure.database.session import get_db
from app.presentation.components.layout import page_shell
from sqlalchemy import func


def _build_prediction_result(archetype, recency, frequency, monetary, total_customers, run_date, avg_rfm):
    color_hex = segment_color(archetype)
    avg_r = int(avg_rfm[0]) if avg_rfm and avg_rfm[0] else 0
    avg_f = int(avg_rfm[1]) if avg_rfm and avg_rfm[1] else 0
    avg_m = int(avg_rfm[2]) if avg_rfm and avg_rfm[2] else 0

    info_svg = """<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='#0d6efd' class='bi bi-info-circle-fill me-2 flex-shrink-0' viewBox='0 0 16 16'><path d='M8 16A8 8 0 1 0 8 0a8 8 0 0 0 0 16zm.93-9.412-1 4.705c-.07.34.029.533.304.533.194 0 .487-.07.686-.246l-.088.416c-.287.346-.92.598-1.465.598-.703 0-1.002-.422-.808-1.319l.738-3.468c.064-.293.006-.399-.287-.47l-.451-.081.082-.381 2.29-.287zM8 5.5a1 1 0 1 1 0-2 1 1 0 0 1 0 2z'/></svg>"""
    check_svg = """<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='#198754' class='bi bi-check-circle-fill me-2 flex-shrink-0' viewBox='0 0 16 16'><path d='M16 8A8 8 0 1 1 0 8a8 8 0 0 1 16 0zm-3.97-3.03a.75.75 0 0 0-1.08.022L7.477 9.417 5.384 7.323a.75.75 0 0 0-1.06 1.06L6.97 11.03a.75.75 0 0 0 1.079-.02l3.992-4.99a.75.75 0 0 0-.01-1.05z'/></svg>"""
    person_svg = """<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='currentColor' class='bi bi-person-circle me-2 text-muted' viewBox='0 0 16 16'><path d='M11 6a3 3 0 1 1-6 0 3 3 0 0 1 6 0z'/><path fill-rule='evenodd' d='M0 8a8 8 0 1 1 16 0A8 8 0 0 1 0 8zm8-7a7 7 0 0 0-5.468 11.37C3.242 11.226 4.805 10 8 10s4.757 1.225 5.468 2.37A7 7 0 0 0 8 1z'/></svg>"""

    return Div(
        Div(
            Span(archetype, cls="badge rounded-pill px-4 py-3 fw-bold", style=f"background-color: {color_hex}; font-size: 16px;"),
            cls="text-center mb-4"
        ),
        Div(
            Span(f"Recency entered: {int(recency)} days", cls="badge rounded-pill border text-dark fw-medium me-2 px-3 py-2", style="background: #f8f9fa; font-size: 12px;"),
            Span(f"Frequency entered: {int(frequency)} purchases", cls="badge rounded-pill border text-dark fw-medium me-2 px-3 py-2", style="background: #f8f9fa; font-size: 12px;"),
            Span(f"Monetary entered: N{float(monetary):,.0f}", cls="badge rounded-pill border text-dark fw-medium px-3 py-2", style="background: #f8f9fa; font-size: 12px;"),
            cls="text-center mb-4 d-flex justify-content-center flex-wrap gap-2"
        ),
        Div(cls="border-bottom mb-4"),
        Div(
            P("WHAT THIS MEANS:", cls="fw-bold mb-2", style="font-size: 11px; letter-spacing: 0.05em; color: #333;"),
            Div(NotStr(info_svg), Span(segment_description(archetype), style="font-size: 13px;"), cls="d-flex align-items-start"),
            cls="mb-4"
        ),
        Div(
            P("RECOMMENDED ACTION:", cls="fw-bold mb-2", style="font-size: 11px; letter-spacing: 0.05em; color: #333;"),
            Div(NotStr(check_svg), Span(segment_action(archetype), style="font-size: 13px;"), cls="d-flex align-items-start"),
            cls="mb-4"
        ),
        Div(
            P("SEGMENT OVERVIEW:", cls="fw-bold mb-3", style="font-size: 11px; letter-spacing: 0.05em; color: #333;"),
            Div(
                Div(
                    Div(NotStr(person_svg), Span(f"Avg RFM for ", cls="text-dark", style="font-size: 13px;"), Span(archetype, cls="text-primary fw-bold", style="font-size: 13px;"), cls="d-flex align-items-center mb-3"),
                    Div(
                        Div(P("Recency", cls="text-muted mb-1", style="font-size: 11px;"), P(f"{avg_r} days", cls="fw-bold text-dark mb-0", style="font-size: 14px;"), cls="col"),
                        Div(P("Frequency", cls="text-muted mb-1", style="font-size: 11px;"), P(str(avg_f), cls="fw-bold text-dark mb-0", style="font-size: 14px;"), cls="col"),
                        Div(P("Monetary", cls="text-muted mb-1", style="font-size: 11px;"), P(f"N{avg_m:,}", cls="fw-bold text-dark mb-0", style="font-size: 14px;"), cls="col"),
                        cls="row"
                    ),
                    cls="p-3"
                ),
                style="border: 1px solid #dee2e6; border-radius: 8px; background: #fdfdfd;"
            ),
            cls="mb-4"
        ),
        Div(
            Span(f"Prediction made using model trained on {total_customers:,} customers · Run: {run_date}", cls="text-muted", style="font-size: 11px;"),
            cls="text-center pt-2"
        )
    )


def _fetch_prediction_context(db, run_id, recency, frequency, monetary, user_id):
    run = (
        db.query(SegmentationRun)
        .filter(
            SegmentationRun.run_id == run_id,
            SegmentationRun.user_id == user_id,
        )
        .first()
    )
    if not run:
        raise ValueError("Selected run could not be found.")

    models_dir = os.environ.get("MODELS_DIR", "app/presentation/assets/models")
    archetype = predict_customer(recency, frequency, monetary, run_id, models_dir)
    avg_rfm = (
        db.query(
            func.avg(SegmentAssignment.recency_value).label("avg_r"),
            func.avg(SegmentAssignment.frequency_value).label("avg_f"),
            func.avg(SegmentAssignment.monetary_value).label("avg_m"),
        )
        .filter(
            SegmentAssignment.run_id == run_id,
            SegmentAssignment.user_id == user_id,
            SegmentAssignment.archetype_name == archetype,
        )
        .first()
    )
    return run, archetype, avg_rfm


def _latest_demo_values(db, run_id, user_id):
    rows = (
        db.query(
            SegmentAssignment.archetype_name,
            func.avg(SegmentAssignment.recency_value).label("avg_r"),
            func.avg(SegmentAssignment.frequency_value).label("avg_f"),
            func.avg(SegmentAssignment.monetary_value).label("avg_m"),
        )
        .filter(
            SegmentAssignment.run_id == run_id,
            SegmentAssignment.user_id == user_id,
        )
        .group_by(SegmentAssignment.archetype_name)
        .all()
    )
    if not rows:
        return None

    row_lookup = {row[0]: row for row in rows}
    for preferred_name in SEGMENT_SEQUENCE:
        if preferred_name in row_lookup:
            row = row_lookup[preferred_name]
            return float(row[1]), float(row[2]), float(row[3])

    fallback = rows[0]
    return float(fallback[1]), float(fallback[2]), float(fallback[3])


def setup_predict_routes(app):
    @app.get("/predict")
    def predict_page(req: Request, run_id: str = None):
        db_gen = get_db()
        db = next(db_gen)

        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect

            runs = (
                db.query(SegmentationRun)
                .filter(SegmentationRun.user_id == user.id)
                .order_by(SegmentationRun.created_at.desc())
                .all()
            )
            selected_run = None
            if run_id:
                selected_run = next((run for run in runs if run.run_id == run_id), None)
            if selected_run is None and runs:
                selected_run = runs[0]
            options = []
            for run in runs:
                label = f"Run: {run.created_at.strftime('%d %b %Y')} (K={run.num_clusters})"
                options.append(Option(label, value=run.run_id, selected=bool(selected_run and run.run_id == selected_run.run_id)))
            if not options:
                options = [Option("No saved models. Upload data first.", value="", disabled=True, selected=True)]

            default_recency = ""
            default_frequency = ""
            default_monetary = ""
            result_content = P("Upload and segment data to unlock live prediction results.", cls="text-muted text-center pt-5 mt-5", style="font-size: 14px;")

            if selected_run:
                demo_values = _latest_demo_values(db, selected_run.run_id, user.id)
                if demo_values:
                    default_recency, default_frequency, default_monetary = demo_values
                    run, archetype, avg_rfm = _fetch_prediction_context(
                        db,
                        selected_run.run_id,
                        default_recency,
                        default_frequency,
                        default_monetary,
                        user.id,
                    )
                    result_content = _build_prediction_result(
                        archetype,
                        default_recency,
                        default_frequency,
                        default_monetary,
                        run.total_customers,
                        run.created_at.strftime("%d %b %Y"),
                        avg_rfm,
                    )
        finally:
            db.close()

        predict_form = Div(
            H2("Enter Customer RFM Values", cls="fw-bold mb-4 text-dark", style="font-size: 16px;"),
            Form(
                P("Recency (days since last purchase)", cls="form-label small mb-1", style="color: #444;"),
                Input(type="number", name="recency", value=f"{default_recency:.0f}" if default_recency != "" else "", placeholder="45", required=True, cls="form-control mb-3", style="border-radius: 6px; border-color: #dee2e6; font-size: 14px;"),
                P("Frequency (total number of purchases)", cls="form-label small mb-1", style="color: #444;"),
                Input(type="number", name="frequency", value=f"{default_frequency:.0f}" if default_frequency != "" else "", placeholder="6", required=True, cls="form-control mb-3", style="border-radius: 6px; border-color: #dee2e6; font-size: 14px;"),
                P("Monetary (total spend in N)", cls="form-label small mb-1", style="color: #444;"),
                Input(type="number", name="monetary", value=f"{default_monetary:.0f}" if default_monetary != "" else "", placeholder="32000", step="0.01", required=True, cls="form-control mb-3", style="border-radius: 6px; border-color: #dee2e6; font-size: 14px;"),
                P("Select Segmentation Model", cls="form-label small mb-1", style="color: #444;"),
                Select(*options, name="run_id", cls="form-select mb-4", required=True, style="border-radius: 6px; border-color: #dee2e6; font-size: 14px;"),
                Button("Predict Segment ->", type="submit", cls="btn btn-primary w-100 fw-medium", style="font-size: 15px; padding: 10px; border-radius: 6px;"),
                P("The model will classify this customer using the saved K-Means pipeline.", cls="text-center mt-2 mb-0", style="font-size: 12px; color: #0d6efd;"),
                hx_post="/predict/run",
                hx_target="#predict-result",
                hx_swap="innerHTML"
            ),
            cls="p-4",
            style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04); background: white;"
        )

        result_panel = Div(
            H2("Prediction Result", cls="fw-bold text-dark mb-4", style="font-size: 16px;"),
            Div(result_content, id="predict-result"),
            cls="p-4",
            style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04); background: white; min-height: 420px;"
        )

        page_header = H2("Predict Segment", cls="fw-bold text-dark mb-4", style="font-size: 22px;")
        content = Div(Div(predict_form, cls="col-12 col-xl-5"), Div(result_panel, cls="col-12 col-xl-7"), cls="row g-4")
        return page_shell("Predict Customer Segment", page_header, content, current_path="/predict", current_user_name=user_display_name(user))

    @app.post("/predict/run")
    def run_prediction(req: Request, recency: float, frequency: float, monetary: float, run_id: str):
        try:
            db_gen = get_db()
            db = next(db_gen)
            try:
                user, redirect = require_user(req, db)
                if redirect:
                    return redirect

                run, archetype, avg_rfm = _fetch_prediction_context(db, run_id, recency, frequency, monetary, user.id)
                return _build_prediction_result(
                    archetype,
                    recency,
                    frequency,
                    monetary,
                    run.total_customers,
                    run.created_at.strftime("%d %b %Y"),
                    avg_rfm,
                )
            finally:
                db.close()
        except Exception as exc:
            return Div(f"Error making prediction: {str(exc)}", cls="alert alert-danger")
