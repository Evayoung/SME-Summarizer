import os
import tempfile
import time
import uuid

import pandas as pd
from fasthtml.common import (
    A,
    Button,
    Div,
    Form,
    H2,
    Input,
    Label,
    NotStr,
    Option,
    P,
    RedirectResponse,
    Script,
    Select,
    Span,
)
from faststrap import Alert, Card
from faststrap.components.display.table import Table, TBody, TCell, THead, TRow
from sqlalchemy import desc
from starlette.requests import Request

from app.domain.models.segment import SegmentationRun
from app.domain.services.auth import require_user, user_display_name
from app.domain.services.features import DERIVED_AMOUNT_SENTINEL
from app.infrastructure.database.session import get_db
from app.presentation.components.layout import page_shell

TEMP_STORAGE = {}
TEMP_DIR = os.path.join(tempfile.gettempdir(), "sme_segmentor_uploads")
MAX_TEMP_AGE_SECONDS = 24 * 60 * 60

os.makedirs(TEMP_DIR, exist_ok=True)


UPLOAD_CLOUD_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" fill="#0d6efd" class="bi bi-cloud-arrow-up" viewBox="0 0 16 16">
  <path fill-rule="evenodd" d="M7.646 5.146a.5.5 0 0 1 .708 0l2 2a.5.5 0 0 1-.708.708L8.5 6.707V10.5a.5.5 0 0 1-1 0V6.707L6.354 7.854a.5.5 0 1 1-.708-.708l2-2z"/>
  <path d="M4.406 3.342A5.53 5.53 0 0 1 8 2c2.69 0 4.923 1.907 5.45 4.46C14.877 6.787 16 8.273 16 10a4 4 0 0 1-4 4H5a5 5 0 0 1-3.071-8.958 3.5 3.5 0 0 1 3.5-2.264zm-.582 1.088A3.5 3.5 0 0 0 2.025 8.128L2 8.5a.5.5 0 0 1-.5.5A4 4 0 0 0 5 15h7a3 3 0 0 0 3-3c0-1.373-.927-2.6-2.236-2.91a.5.5 0 0 1-.381-.484A4.5 4.5 0 0 0 8 3.5c-1.34 0-2.535.56-3.386 1.454-.2.215-.483.287-.79.247z"/>
</svg>"""

SUCCESS_CHECK_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" fill="#198754" class="bi bi-check-circle-fill" viewBox="0 0 16 16">
  <path d="M16 8A8 8 0 1 1 0 8a8 8 0 0 1 16 0zm-3.97-3.03a.75.75 0 0 0-1.08.022L7.477 9.417 5.384 7.323a.75.75 0 0 0-1.06 1.06L6.97 11.03a.75.75 0 0 0 1.079-.02l3.992-4.99a.75.75 0 0 0-.01-1.05z"/>
</svg>"""

SPINNER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-arrow-repeat spinner-border spinner-border-sm me-2" viewBox="0 0 16 16"></svg>"""

UPLOAD_INTERACTION_SCRIPT = """
(function () {
  function wireUploadZone(root) {
    const zone = (root || document).querySelector('#upload-dropzone');
    const input = (root || document).querySelector('#csv-file-input');
    if (!zone || !input || zone.dataset.wired === 'true') return;
    zone.dataset.wired = 'true';

    ['dragenter', 'dragover'].forEach((eventName) => {
      zone.addEventListener(eventName, function (event) {
        event.preventDefault();
        zone.classList.add('drag-active');
      });
    });

    ['dragleave', 'dragend', 'drop'].forEach((eventName) => {
      zone.addEventListener(eventName, function (event) {
        event.preventDefault();
        zone.classList.remove('drag-active');
      });
    });

    zone.addEventListener('drop', function (event) {
      const files = event.dataTransfer && event.dataTransfer.files;
      if (!files || !files.length) return;
      input.files = files;
      input.dispatchEvent(new Event('change', { bubbles: true }));
    });
  }

  document.addEventListener('DOMContentLoaded', function () { wireUploadZone(document); });
  document.body.addEventListener('htmx:afterSwap', function (event) { wireUploadZone(event.target); });
})();
"""


def cleanup_stale_uploads():
    now = time.time()
    for name in os.listdir(TEMP_DIR):
        path = os.path.join(TEMP_DIR, name)
        if not os.path.isfile(path):
            continue
        if now - os.path.getmtime(path) > MAX_TEMP_AGE_SECONDS:
            try:
                os.remove(path)
            except OSError:
                continue


def _find_matching_column(columns, candidates):
    normalized = {column.casefold().replace(" ", "").replace("_", ""): column for column in columns}
    for candidate in candidates:
        key = candidate.casefold().replace(" ", "").replace("_", "")
        if key in normalized:
            return normalized[key]
    return None


def detect_derived_amount_columns(columns):
    quantity_column = _find_matching_column(columns, ["Quantity", "Qty", "Units", "PurchaseQuantity"])
    unit_price_column = _find_matching_column(columns, ["UnitPrice", "Unit Price", "Price", "AmountPerItem"])
    return quantity_column, unit_price_column


def make_upload_zone(session_id=None, filename=None):
    if session_id and filename:
        return Div(
            NotStr(SUCCESS_CHECK_SVG),
            P(filename, cls="fw-bold text-success mb-0 mt-2", style="font-size: 15px;"),
            Span("Ready for column mapping", cls="text-muted mt-1", style="font-size: 12px;"),
            id="upload-dropzone",
            cls="d-flex flex-column align-items-center justify-content-center py-4",
            style="border: 2px dashed #198754; border-radius: 14px; background-color: #f0fdf4; cursor: default;"
        )

    return Form(
        Div(
            Div(
                Span(
                    NotStr(SPINNER_SVG),
                    "Uploading and preparing preview...",
                    id="upload-loading",
                    cls="htmx-indicator upload-progress-badge align-items-center justify-content-center"
                ),
                cls="upload-progress-overlay"
            ),
            Input(
                type="file",
                name="csv_file",
                accept=".csv",
                id="csv-file-input",
                onchange="this.form.requestSubmit();",
                style="position: absolute; width: 100%; height: 100%; opacity: 0; cursor: pointer; inset: 0;",
            ),
            NotStr(UPLOAD_CLOUD_SVG),
            P(
                "Drag and drop your CSV file here, or click to browse",
                cls="fw-semibold text-primary mt-2 mb-1",
                style="font-size: 14px;"
            ),
            P("Supported format: .CSV only", cls="text-muted mb-0", style="font-size: 12px;"),
            id="upload-dropzone",
            cls="d-flex flex-column align-items-center justify-content-center py-4 position-relative",
            style="border: 2px dashed #90c2f7; border-radius: 14px; background-color: #f0f6ff; cursor: pointer; transition: 0.2s ease;"
        ),
        hx_post="/upload",
        hx_target="#upload-section",
        hx_swap="outerHTML",
        hx_encoding="multipart/form-data",
        hx_indicator="#upload-loading",
        hx_disabled_elt="#csv-file-input",
        cls="mb-0 upload-form"
    )


def make_column_selectors(options):
    field_cls = "col-12 col-md-4"
    return Div(
        Div(
            Label("Customer ID Column", cls="form-label small fw-semibold mb-1", style="font-size: 12px; color: #555;"),
            Select(*options, name="col_customer", cls="form-select", required=True),
            cls=field_cls
        ),
        Div(
            Label("Transaction Date Column", cls="form-label small fw-semibold mb-1", style="font-size: 12px; color: #555;"),
            Select(*options, name="col_date", cls="form-select", required=True),
            cls=field_cls
        ),
        Div(
            Label("Transaction Amount Column", cls="form-label small fw-semibold mb-1", style="font-size: 12px; color: #555;"),
            Select(*options, name="col_amount", cls="form-select", required=True),
            cls=field_cls
        ),
        cls="row g-3 mb-4"
    )


def build_initial_upload_section():
    return Div(
        P("STEP 1 - UPLOAD YOUR CSV FILE", style="font-size: 12px; letter-spacing: 0.03em;", cls="text-uppercase text-secondary fw-bold mb-2"),
        make_upload_zone(),
        P("STEP 2 - MAP YOUR COLUMNS", style="font-size: 12px; letter-spacing: 0.03em;", cls="text-uppercase text-secondary fw-bold mt-4 mb-3"),
        Div(
            Div(
                Label("Customer ID Column", cls="form-label small fw-semibold mb-1", style="font-size: 12px; color: #555;"),
                Select(Option("Select column...", value="", disabled=True, selected=True), name="col_customer", cls="form-select", disabled=True),
                cls="col-12 col-md-4"
            ),
            Div(
                Label("Transaction Date Column", cls="form-label small fw-semibold mb-1", style="font-size: 12px; color: #555;"),
                Select(Option("Select column...", value="", disabled=True, selected=True), name="col_date", cls="form-select", disabled=True),
                cls="col-12 col-md-4"
            ),
            Div(
                Label("Transaction Amount Column", cls="form-label small fw-semibold mb-1", style="font-size: 12px; color: #555;"),
                Select(Option("Select column...", value="", disabled=True, selected=True), name="col_amount", cls="form-select", disabled=True),
                cls="col-12 col-md-4"
            ),
            cls="row g-3 mb-3"
        ),
        Div(id="preview-table-area"),
        id="upload-section"
    )


def _saved_runs_section(user_id: int):
    db_gen = get_db()
    db = next(db_gen)

    try:
        runs = (
            db.query(SegmentationRun)
            .filter(SegmentationRun.user_id == user_id)
            .order_by(desc(SegmentationRun.created_at))
            .all()
        )
    finally:
        db.close()

    if not runs:
        return Card(
            Div(
                P("PAST SEGMENTATIONS", style="font-size: 12px; letter-spacing: 0.03em;", cls="text-uppercase text-secondary fw-bold mb-2"),
                H2("No saved runs yet", cls="fw-bold text-dark mb-2", style="font-size: 20px;"),
                P("Once you complete a segmentation run, it will appear here so you can reopen the analysis later.", cls="text-muted mb-0", style="font-size: 13px;"),
                cls="p-4"
            ),
            style="max-width: 840px; width: 100%;"
        )

    run_cards = []
    for index, run in enumerate(runs[:8]):
        run_date = run.created_at.strftime("%d %b %Y, %I:%M %p") if run.created_at else "Unknown date"
        latest_badge = (
            Span(
                "Latest",
                cls="badge rounded-pill text-bg-primary fw-medium",
                style="font-size: 11px;"
            )
            if index == 0 else None
        )
        silhouette_value = f"{float(run.silhouette_score):.2f}" if run.silhouette_score is not None else "N/A"
        customer_value = f"{run.total_customers:,}" if run.total_customers is not None else "N/A"
        filename = run.filename or "Uploaded dataset"

        run_cards.append(
            Div(
                Div(
                    Div(
                        Div(
                            Span(filename, cls="fw-bold text-dark", style="font-size: 15px;"),
                            latest_badge,
                            cls="d-flex align-items-center gap-2 flex-wrap mb-1"
                        ),
                        P(run_date, cls="text-muted mb-0", style="font-size: 12px;"),
                        cls="me-3"
                    ),
                    Div(
                        Span(f"K = {run.num_clusters}", cls="badge rounded-pill border text-dark px-3 py-2", style="background: #f8f9fa; font-size: 11px;"),
                        Span(f"{customer_value} customers", cls="badge rounded-pill border text-dark px-3 py-2", style="background: #f8f9fa; font-size: 11px;"),
                        Span(f"Silhouette {silhouette_value}", cls="badge rounded-pill border text-dark px-3 py-2", style="background: #f8f9fa; font-size: 11px;"),
                        cls="d-flex align-items-center gap-2 flex-wrap"
                    ),
                    cls="d-flex justify-content-between align-items-start gap-3 flex-wrap mb-3"
                ),
                Div(
                    A("Dashboard", href=f"/dashboard?run_id={run.run_id}", cls="btn btn-primary btn-sm rounded-pill px-3"),
                    A("Segments", href=f"/segments?run_id={run.run_id}", cls="btn btn-light border btn-sm rounded-pill px-3"),
                    A("Evaluate", href=f"/evaluate?run_id={run.run_id}", cls="btn btn-light border btn-sm rounded-pill px-3"),
                    A("Predict", href=f"/predict?run_id={run.run_id}", cls="btn btn-light border btn-sm rounded-pill px-3"),
                    cls="d-flex align-items-center gap-2 flex-wrap"
                ),
                cls="p-4 border rounded-4 bg-white",
                style="border-color: #e9ecef !important; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
            )
        )

    footer_note = None
    if len(runs) > 8:
        footer_note = P(
            f"Showing the most recent 8 runs out of {len(runs)} saved segmentations.",
            cls="text-muted mb-0 mt-3",
            style="font-size: 12px;"
        )

    return Card(
        Div(
            Div(
                P("PAST SEGMENTATIONS", style="font-size: 12px; letter-spacing: 0.03em;", cls="text-uppercase text-secondary fw-bold mb-2"),
                H2("Resume previous analysis", cls="fw-bold text-dark mb-1", style="font-size: 20px;"),
                P("Open any saved run to review its dashboard, segment profiles, evaluation metrics, or reuse the trained model for prediction.", cls="text-muted mb-0", style="font-size: 13px;"),
                cls="mb-4"
            ),
            Div(*run_cards, cls="d-grid gap-3"),
            footer_note,
            cls="p-4"
        ),
        style="max-width: 840px; width: 100%;"
    )


def setup_upload_routes(app):
    cleanup_stale_uploads()

    @app.get("/")
    def home(req: Request):
        db_gen = get_db()
        db = next(db_gen)
        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect
            return RedirectResponse(url="/upload", status_code=303)
        finally:
            db.close()

    @app.get("/upload")
    def upload_page(req: Request, reset: int = 0):
        db_gen = get_db()
        db = next(db_gen)

        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect
        finally:
            db.close()

        brand_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" fill="#0d6efd" class="bi bi-bar-chart-fill" viewBox="0 0 16 16"><path d="M1 11a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1H2a1 1 0 0 1-1-1v-3zm5-4a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V7zm5-5a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1h-2a1 1 0 0 1-1-1V2z"/></svg>"""
        reset_notice = (
            Alert("Workspace reset complete. You can upload a new dataset and start a fresh classification run.", variant="success", dismissible=True)
            if reset else None
        )
        reset_form = Form(
            Button(
                "Reset Saved Data",
                type="submit",
                cls="btn btn-outline-danger btn-sm rounded-pill px-3",
            ),
            action="/system/reset",
            method="post",
            onsubmit="return confirm('This will delete your saved runs, transactions, and trained models. Continue?');",
            cls="text-center mt-3"
        )

        page_card = Card(
            Div(
                NotStr(brand_svg),
                H2("SME Segmentor", cls="fw-bold text-dark mt-2 mb-1", style="font-size: 22px;"),
                P("Upload your customer transaction data to discover segments", cls="text-muted mb-3", style="font-size: 13px;"),
                cls="text-center pb-3 border-bottom"
            ),
            Div(reset_notice, build_initial_upload_section(), reset_form, cls="p-4"),
            style="max-width: 840px; width: 100%; border-top: 4px solid #0d6efd;"
        )

        history_card = _saved_runs_section(user.id)
        content = Div(page_card, history_card, Script(UPLOAD_INTERACTION_SCRIPT), cls="d-flex flex-column align-items-center gap-4 pt-4")
        return page_shell("Upload Transactions", content, current_path="/upload", current_user_name=user_display_name(user))

    @app.post("/upload")
    async def handle_upload(req: Request):
        db_gen = get_db()
        db = next(db_gen)
        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect
        finally:
            db.close()

        try:
            form = await req.form()
            csv_file = form.get("csv_file")

            if csv_file is None or not hasattr(csv_file, "read"):
                return Div(
                    Alert("No file received. Please select a CSV file.", variant="danger", dismissible=True),
                    build_initial_upload_section(),
                    id="upload-section"
                )

            filename = getattr(csv_file, "filename", "uploaded_file.csv") or "uploaded_file.csv"
            raw_data = await csv_file.read()
            session_id = str(uuid.uuid4())
            filepath = os.path.join(TEMP_DIR, f"{session_id}.csv")

            with open(filepath, "wb") as file_handle:
                file_handle.write(raw_data)

            encoding = "utf-8"
            try:
                df_preview = pd.read_csv(filepath, nrows=5, encoding=encoding)
            except UnicodeDecodeError:
                encoding = "latin-1"
                df_preview = pd.read_csv(filepath, nrows=5, encoding=encoding)

            TEMP_STORAGE[session_id] = {
                "path": filepath,
                "filename": filename,
                "encoding": encoding,
                "user_id": user.id,
            }

            columns = df_preview.columns.tolist()
            quantity_column, unit_price_column = detect_derived_amount_columns(columns)
            derived_amount_available = bool(quantity_column and unit_price_column)

            options = [Option("Select column...", value="", disabled=True, selected=True)]
            options.extend(Option(column, value=column) for column in columns)
            if derived_amount_available:
                options.append(Option("Amount (Quantity x Unit Price)", value=DERIVED_AMOUNT_SENTINEL))

            preview_df = df_preview.copy()
            preview_columns = columns[:]

            if derived_amount_available:
                preview_df["Amount"] = (
                    pd.to_numeric(preview_df[quantity_column], errors="coerce") *
                    pd.to_numeric(preview_df[unit_price_column], errors="coerce")
                ).round(2)
                preview_columns = [col for col in [quantity_column, unit_price_column] if col in preview_columns]
                preview_columns = [*columns[:3], *preview_columns, "Amount"]

            # Preserve order while keeping the preview compact and informative.
            seen = set()
            compact_preview_columns = []
            for column in preview_columns:
                if column in preview_df.columns and column not in seen:
                    seen.add(column)
                    compact_preview_columns.append(column)
                if len(compact_preview_columns) == 5:
                    break

            if not compact_preview_columns:
                compact_preview_columns = columns[:5]

            preview_table = Table(
                THead(TRow(*[TCell(column, header=True, scope="col") for column in compact_preview_columns])),
                TBody(*[
                    TRow(*[TCell(str(value)) for value in row])
                    for row in preview_df[compact_preview_columns].fillna("").values
                ]),
                hover=True,
                responsive=True,
                cls="mb-0"
            )

            info_text = (
                "We detected quantity and unit price columns, so you can use an automatically derived transaction amount."
                if derived_amount_available else
                "Select the customer, date, and amount columns to run segmentation on your uploaded data."
            )

            info_icon = """<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='currentColor' class='bi bi-info-circle-fill me-2 flex-shrink-0 mt-1' viewBox='0 0 16 16'><path d='M8 16A8 8 0 1 0 8 0a8 8 0 0 0 0 16zm.93-9.412-1 4.705c-.07.34.029.533.304.533.194 0 .487-.07.686-.246l-.088.416c-.287.346-.92.598-1.465.598-.703 0-1.002-.422-.808-1.319l.738-3.468c.064-.293.006-.399-.287-.47l-.451-.081.082-.381 2.29-.287zM8 5.5a1 1 0 1 1 0-2 1 1 0 0 1 0 2z'/></svg>"""
            info_alert = Div(
                NotStr(info_icon),
                Div(
                    P("Data Expectations", cls="fw-bold mb-1", style="font-size: 13px; color: #084298;"),
                    P(info_text, cls="mb-0", style="font-size: 12px; color: #052c65;"),
                ),
                cls="d-flex align-items-start p-3 mb-4 rounded border",
                style="background-color: #cfe2ff; border-color: #9ec5fe !important;"
            )

            loading_indicator = Span(
                NotStr(SPINNER_SVG),
                "Processing... please wait",
                id="segmentation-loading",
                cls="htmx-indicator align-items-center justify-content-center"
            )

            return Div(
                P("STEP 1 - UPLOAD YOUR CSV FILE", style="font-size: 12px; letter-spacing: 0.03em;", cls="text-uppercase text-secondary fw-bold mb-2"),
                make_upload_zone(session_id=session_id, filename=filename),
                P("STEP 2 - MAP YOUR COLUMNS", style="font-size: 12px; letter-spacing: 0.03em;", cls="text-uppercase text-secondary fw-bold mt-4 mb-3"),
                info_alert,
                Div(id="segment-error-container", cls="mb-3"),
                Form(
                    make_column_selectors(options),
                    Div(preview_table, cls="border rounded mb-4", style="overflow: hidden;"),
                    Input(type="hidden", name="session_id", value=session_id),
                    Input(type="hidden", name="uploaded_filename", value=filename),
                    Input(type="hidden", name="derived_quantity_col", value=quantity_column or ""),
                    Input(type="hidden", name="derived_unit_price_col", value=unit_price_column or ""),
                    Button(
                        Span("Run Segmentation ->", cls="default-label"),
                        loading_indicator,
                        type="submit",
                        id="run-segmentation-btn",
                        cls="btn btn-primary w-100 fw-medium py-2 d-flex align-items-center justify-content-center",
                        style="font-size: 15px; border-radius: 8px;"
                    ),
                    P("Processing typically takes 10-30 seconds depending on file size.", cls="text-center text-muted mt-2 mb-0", style="font-size: 12px;"),
                    hx_post="/segment",
                    hx_target="#segment-error-container",
                    hx_swap="innerHTML",
                    hx_disabled_elt="#run-segmentation-btn",
                    hx_indicator="#segmentation-loading"
                ),
                id="upload-section"
            )

        except Exception as exc:
            return Div(
                Alert(f"Error reading file: {str(exc)}", variant="danger", dismissible=True),
                build_initial_upload_section(),
                id="upload-section"
            )
