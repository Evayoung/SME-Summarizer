import json

import plotly.graph_objects as go
import plotly.offline as pyo
from fasthtml.common import Div, H2, P, NotStr
from faststrap import Badge, Card
from faststrap.components.display.table import Table, TBody, TCell, THead, TRow
from starlette.requests import Request

from app.domain.models.segment import SegmentationRun
from app.domain.services.auth import require_user, user_display_name
from app.infrastructure.database.session import get_db
from app.presentation.components.layout import page_shell


def setup_evaluate_routes(app):
    @app.get("/evaluate")
    def evaluate(req: Request, run_id: str = None):
        db_gen = get_db()
        db = next(db_gen)

        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect

            if not run_id:
                latest_run = (
                    db.query(SegmentationRun)
                    .filter(SegmentationRun.user_id == user.id)
                    .order_by(SegmentationRun.created_at.desc())
                    .first()
                )
                if latest_run:
                    run_id = latest_run.run_id
                else:
                    return page_shell("Evaluate", Div(P("Please upload a transaction dataset first to view evaluations."), cls="alert alert-warning mx-auto mt-5", style="max-width: 600px;"), current_path="/evaluate", current_user_name=user_display_name(user))

            run = (
                db.query(SegmentationRun)
                .filter(
                    SegmentationRun.run_id == run_id,
                    SegmentationRun.user_id == user.id,
                )
                .first()
            )
            if not run:
                return page_shell("Evaluate", Div(P("Run not found."), cls="alert alert-danger mx-auto mt-5", style="max-width: 600px;"), current_path="/evaluate", current_user_name=user_display_name(user))

            metrics = json.loads(run.metrics_json) if run.metrics_json else {}
            if not metrics:
                return page_shell("Evaluate Model", Div(P("Metrics not found for this run."), cls="alert alert-danger mx-auto mt-5", style="max-width: 600px;"), current_path="/evaluate", current_user_name=user_display_name(user))

            k_values = metrics.get("k_values") or metrics.get("x") or []
            wcss_values = metrics.get("wcss", [])
            sil_values = metrics.get("silhouette", [])
            db_values = metrics.get("davies_bouldin", [None] * len(k_values))
            selected_k = run.num_clusters

            fig_elbow = go.Figure()
            fig_elbow.add_trace(go.Scatter(
                x=k_values,
                y=wcss_values,
                mode="lines+markers",
                name="WCSS",
                line=dict(color="#0d6efd", width=2.5),
                marker=dict(size=8, color="#0d6efd"),
            ))
            fig_elbow.add_vline(
                x=selected_k,
                line_width=1.5,
                line_dash="dash",
                line_color="#6c757d",
                annotation_text=f"Selected K = {selected_k}",
                annotation_position="top right",
            )
            fig_elbow.update_layout(
                title=dict(text="Elbow Method - WCSS vs. K", font=dict(size=14, color="#111"), x=0),
                margin=dict(l=0, r=10, t=40, b=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=320,
                showlegend=False,
                xaxis=dict(showgrid=True, gridcolor="#f1f3f5", griddash="dash", zeroline=False, dtick=1),
                yaxis=dict(showgrid=True, gridcolor="#f1f3f5", griddash="dash", zeroline=False),
            )
            div_elbow = pyo.plot(fig_elbow, output_type="div", include_plotlyjs="cdn")

            bar_colors = ["#0d6efd" if k == selected_k else "#dee2e6" for k in k_values]
            fig_sil = go.Figure()
            fig_sil.add_trace(go.Bar(x=k_values, y=sil_values, marker_color=bar_colors, marker_line_width=0))
            fig_sil.update_layout(
                title=dict(text="Silhouette Score per K", font=dict(size=14, color="#111"), x=0),
                margin=dict(l=0, r=10, t=40, b=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=320,
                showlegend=False,
                xaxis=dict(showgrid=False, zeroline=False, dtick=1),
                yaxis=dict(showgrid=True, gridcolor="#f1f3f5", griddash="dash", zeroline=False),
            )
            div_sil = pyo.plot(fig_sil, output_type="div", include_plotlyjs=False)

            chart_row = Div(
                Div(
                    Card(
                        Div(NotStr(div_elbow), cls="px-2 pt-2"),
                        P(
                            f"The selected solution uses K={selected_k}, balancing compact clusters with useful business profiling.",
                            cls="text-center text-info px-4 pb-3 mb-0",
                            style="font-size: 12px; color: #0d6efd !important;",
                        ),
                        cls="h-100",
                        style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
                    ),
                    cls="col-12 col-xl-6"
                ),
                Div(
                    Card(
                        Div(NotStr(div_sil), cls="px-2 pt-2"),
                        P(
                            f"Higher silhouette values indicate cleaner separation. K={selected_k} is the selected training configuration for this run.",
                            cls="text-center px-4 pb-3 mb-0",
                            style="font-size: 12px; color: #0d6efd;",
                        ),
                        cls="h-100",
                        style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
                    ),
                    cls="col-12 col-xl-6"
                ),
                cls="row g-4 mb-4"
            )

            rows = []
            for index, k_value in enumerate(k_values):
                is_selected = k_value == selected_k
                check_svg = """<svg xmlns='http://www.w3.org/2000/svg' width='14' height='14' fill='#198754' class='bi bi-check-circle-fill me-1' viewBox='0 0 16 16'><path d='M16 8A8 8 0 1 1 0 8a8 8 0 0 1 16 0zm-3.97-3.03a.75.75 0 0 0-1.08.022L7.477 9.417 5.384 7.323a.75.75 0 0 0-1.06 1.06L6.97 11.03a.75.75 0 0 0 1.079-.02l3.992-4.99a.75.75 0 0 0-.01-1.05z'/></svg>"""
                badge = (
                    NotStr(
                        f"<span class='badge rounded-pill fw-normal d-inline-flex align-items-center' style='background-color: #e8f5e9; color: #198754; font-size: 11px; border: 1px solid rgba(25,135,84,0.2);'>{check_svg}Selected</span>"
                    )
                    if is_selected else "—"
                )
                davies_value = db_values[index] if index < len(db_values) else None
                rows.append(
                    TRow(
                        TCell(str(k_value), cls="fw-bold text-primary" if is_selected else ""),
                        TCell(f"{int(wcss_values[index]):,}", cls="text-primary fw-medium" if is_selected else ""),
                        TCell(f"{sil_values[index]:.2f}", cls="text-primary fw-medium" if is_selected else ""),
                        TCell(f"{davies_value:.2f}" if davies_value is not None else "—", cls="text-primary fw-medium" if is_selected else ""),
                        TCell(badge),
                        active=is_selected,
                    )
                )

            metrics_table = Table(
                THead(TRow(
                    TCell("K", header=True, scope="col"),
                    TCell("WCSS", header=True, scope="col"),
                    TCell("Silhouette Score", header=True, scope="col"),
                    TCell("Davies-Bouldin Index", header=True, scope="col"),
                    TCell("Selected?", header=True, scope="col"),
                )),
                TBody(*rows),
                hover=True,
                responsive=True,
            )

            table_card = Card(
                Div("Full Metrics Summary", cls="fw-bold text-dark px-4 pt-4 pb-3", style="font-size: 16px;"),
                Div(metrics_table, cls="px-2 pb-2"),
                style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
            )

            header = Div(
                Div(
                    H2("Cluster Evaluation", cls="fw-bold mb-1 text-dark", style="font-size: 22px;"),
                    P("Metrics used to determine the optimal number of customer segments", cls="text-muted mb-0", style="font-size: 13px;"),
                ),
                Badge(f"Selected K = {selected_k}", cls="rounded-pill border text-dark fw-medium px-3 py-2", style="background-color: #f8f9fa; font-size: 12px;"),
                cls="d-flex justify-content-between align-items-start mb-4 flex-wrap gap-3"
            )

            return page_shell("Evaluate", header, chart_row, table_card, current_path="/evaluate", current_user_name=user_display_name(user))
        finally:
            db.close()
