import json
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.offline as pyo
from fasthtml.common import A, Div, H2, H3, NotStr, P, Span
from faststrap import Badge, Card
from sqlalchemy import func
from starlette.requests import Request

from app.domain.models.segment import SegmentAssignment, SegmentationRun
from app.domain.services.auth import require_user, user_display_name
from app.domain.services.segment_meta import SEGMENT_COLORS, SEGMENT_ORDER, ordered_segment_names, segment_color
from app.infrastructure.database.session import get_db
from app.presentation.components.layout import page_shell


def _stat_card(title, value, subtext, icon_svg, color_hex, bg_hex):
    return Card(
        Div(
            Div(NotStr(icon_svg), cls="d-flex align-items-center justify-content-center rounded", style=f"width: 48px; height: 48px; min-width: 48px; background-color: {bg_hex}; color: {color_hex};"),
            Div(
                H2(str(value), cls="fw-bold mb-0", style=f"color: {color_hex}; font-size: 28px; line-height: 1;"),
                P(title, cls="text-dark fw-bold mb-0 mt-1", style="font-size: 13px;"),
                P(subtext, cls="text-muted small mb-0 mt-1", style="font-size: 11px; line-height: 1.2;")
            ),
            cls="d-flex align-items-center gap-3"
        ),
        cls="h-100 p-3",
        style="border-radius: 12px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
    )


def _empty_state():
    illustration = """<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" fill="#0d6efd" class="bi bi-bar-chart-line" viewBox="0 0 16 16"><path d="M11 2a1 1 0 0 1 1 1v10a1 1 0 0 1-2 0V3a1 1 0 0 1 1-1zm-5 4a1 1 0 0 1 1 1v6a1 1 0 1 1-2 0V7a1 1 0 0 1 1-1zm-5 3a1 1 0 0 1 1 1v3a1 1 0 0 1-2 0v-3a1 1 0 0 1 1-1z"/><path d="M16 0v1H1v14h14v1H0V0h16z"/><path d="M4 5.5a.5.5 0 0 1 .5-.5h1.793l2.146-2.147a.5.5 0 0 1 .708 0L11 4.707l2.146-2.147a.5.5 0 0 1 .708.708l-2.5 2.5a.5.5 0 0 1-.708 0L8.5 3.707 6.354 5.854A.5.5 0 0 1 6 6H4.5a.5.5 0 0 1-.5-.5z"/></svg>"""
    return Card(
        Div(
            NotStr(illustration),
            H2("No segmentation data yet", cls="fw-bold mt-4 mb-2 text-dark"),
            P("Upload a customer transaction file to generate segments, profiles, and evaluation charts.", cls="text-muted mb-4", style="max-width: 520px;"),
            A("Upload Data ->", href="/upload", cls="btn btn-primary px-4 py-2"),
            cls="d-flex flex-column align-items-center justify-content-center text-center py-5"
        ),
        cls="mx-auto mt-4",
        style="max-width: 760px; border-radius: 18px; border: 1px solid #dee2e6; box-shadow: 0 10px 30px rgba(15, 23, 42, 0.05);"
    )


def setup_dashboard_routes(app):
    @app.get("/dashboard")
    def dashboard(req: Request, run_id: str = None):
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
                    return page_shell("Dashboard", _empty_state(), current_path="/dashboard", current_user_name=user_display_name(user))

            run = (
                db.query(SegmentationRun)
                .filter(
                    SegmentationRun.run_id == run_id,
                    SegmentationRun.user_id == user.id,
                )
                .first()
            )
            if not run:
                return page_shell("Dashboard", _empty_state(), current_path="/dashboard", current_user_name=user_display_name(user))

            assignments_df = pd.read_sql(
                db.query(SegmentAssignment).filter(
                    SegmentAssignment.run_id == run_id,
                    SegmentAssignment.user_id == user.id,
                ).statement,
                db.bind,
            )
            if assignments_df.empty:
                return page_shell("Dashboard", _empty_state(), current_path="/dashboard", current_user_name=user_display_name(user))

            summary_df = (
                assignments_df.groupby("archetype_name", as_index=False)
                .agg(
                    count=("id", "count"),
                    avg_monetary=("monetary_value", "mean"),
                )
            )
            summary_df["order"] = summary_df["archetype_name"].map(lambda value: SEGMENT_ORDER.get(value, 999))
            summary_df = summary_df.sort_values("order")
            summary_df["pct"] = (summary_df["count"] / run.total_customers * 100).round(1)

            dominant_segment = summary_df.sort_values("count", ascending=False).iloc[0]
            run_date_str = run.created_at.strftime("%d %b %Y") if run.created_at else datetime.now().strftime("%d %b %Y")

            icon_users = """<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" fill="currentColor" class="bi bi-people" viewBox="0 0 16 16"><path d="M15 14s1 0 1-1-1-4-5-4-5 3-5 4 1 1 1 1h8Zm-7.978-1A.261.261 0 0 1 7 12.996c.001-.264.167-1.03.76-1.72C8.312 10.629 9.282 10 11 10c1.717 0 2.687.63 3.24 1.276.593.69.758 1.457.76 1.72l-.008.002a.274.274 0 0 1-.014.002H7.022ZM11 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4Zm3-2a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM6.936 9.28a5.88 5.88 0 0 0-1.23-.247A7.35 7.35 0 0 0 5 9c-4 0-5 3-5 4 0 .667.333 1 1 1h4.216A2.238 2.238 0 0 1 5 13c0-1.01.377-2.042 1.09-2.904.243-.294.526-.569.846-.816ZM4.92 10A5.493 5.493 0 0 0 4 13H1c0-.26.164-1.03.76-1.724.545-.636 1.492-1.256 3.16-1.275ZM1.5 5.5a3 3 0 1 1 6 0 3 3 0 0 1-6 0Zm3-2a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z"/></svg>"""
            icon_pie = """<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" fill="currentColor" class="bi bi-pie-chart" viewBox="0 0 16 16"><path d="M7.5 1.018a7 7 0 0 0-4.79 11.566L7.5 7.793V1.018zm1 0V7.5h6.482A7.001 7.001 0 0 0 8.5 1.018zM14.982 8.5H8.207l-4.79 4.79A7 7 0 0 0 14.982 8.5zM0 8a8 8 0 1 1 16 0A8 8 0 0 1 0 8z"/></svg>"""
            icon_check = """<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" fill="currentColor" class="bi bi-check-circle" viewBox="0 0 16 16"><path d="M8 15A7 7 0 1 1 8 1a7 7 0 0 1 0 14zm0 1A8 8 0 1 0 8 0a8 8 0 0 0 0 16z"/><path d="M10.97 4.97a.235.235 0 0 0-.02.022L7.477 9.417 5.384 7.323a.75.75 0 0 0-1.06 1.06L6.97 11.03a.75.75 0 0 0 1.079-.02l3.992-4.99a.75.75 0 0 0-1.071-1.05z"/></svg>"""
            icon_trophy = """<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" fill="currentColor" class="bi bi-trophy" viewBox="0 0 16 16"><path d="M2.5.5A.5.5 0 0 1 3 0h10a.5.5 0 0 1 .5.5c0 .538-.012 1.05-.034 1.536a3 3 0 1 1-1.133 5.89c-.79 1.865-1.878 2.777-2.833 3.011v2.173l1.425.356c.194.048.377.135.537.255L13.3 15.1a.5.5 0 0 1-.3.9H3a.5.5 0 0 1-.3-.9l1.838-1.379c.16-.12.343-.207.537-.255L6.5 13.11v-2.173c-.955-.234-2.043-1.146-2.833-3.012a3 3 0 1 1-1.132-5.89A33.076 33.076 0 0 1 2.5.5zm.099 2.54a2 2 0 0 0 .72 3.935c-.333-1.05-.588-2.346-.72-3.935zm10.083 3.935a2 2 0 0 0 .72-3.935c-.133 1.59-.388 2.885-.72 3.935zM3.504 1c.007.517.026 1.086.054 1.703.043.931.14 2.098.312 3.32.32 2.27 1.06 4.14 2.122 5.04a.5.5 0 0 0 .614.072l1.394-.697a.5.5 0 0 1 .458 0l1.394.697a.5.5 0 0 0 .614-.072c1.062-.9 1.802-2.77 2.122-5.04.172-1.222.27-2.39.312-3.32.028-.617.047-1.186.054-1.703H3.504z"/></svg>"""

            header = Div(
                H3("Segmentation Results", cls="fw-bold mb-0 text-dark", style="font-size: 22px;"),
                Badge(
                    f"Run: {run_date_str} · {run.total_customers:,} customers",
                    cls="rounded-pill border text-dark fw-medium px-3 py-2",
                    style="background-color: #f8f9fa; font-size: 12px;"
                ),
                cls="d-flex justify-content-between align-items-center mb-4 mt-2 flex-wrap gap-3"
            )

            row1 = Div(
                Div(_stat_card("Customers Segmented", f"{run.total_customers:,}", "From uploaded dataset", icon_users, "#0d6efd", "#e7f1ff"), cls="col-12 col-md-6 col-xl-3"),
                Div(_stat_card("Segments Identified", run.num_clusters, "Using K-Means clustering", icon_pie, "#8a2be2", "#f3e8fc"), cls="col-12 col-md-6 col-xl-3"),
                Div(_stat_card("Silhouette Score", f"{float(run.silhouette_score):.2f}", "Cluster quality at the selected K", icon_check, "#198754", "#e8f5e9"), cls="col-12 col-md-6 col-xl-3"),
                Div(_stat_card("Largest Segment", dominant_segment["archetype_name"], f"{int(dominant_segment['count']):,} customers · {dominant_segment['pct']}%", icon_trophy, "#ffb300", "#fff8e6"), cls="col-12 col-md-6 col-xl-3"),
                cls="row g-3 mb-4"
            )

            pca_div = ""
            bar_div = ""
            pie_div = ""

            if run.pca_json:
                df_pca = pd.DataFrame(json.loads(run.pca_json))
                df_pca = df_pca.merge(
                    assignments_df[["customer_ref", "archetype_name"]].drop_duplicates("customer_ref"),
                    left_on="customer_id",
                    right_on="customer_ref",
                    how="left",
                )
                df_pca = df_pca.dropna(subset=["archetype_name"])

                fig_pca = px.scatter(
                    df_pca,
                    x="x",
                    y="y",
                    color="archetype_name",
                    color_discrete_map=SEGMENT_COLORS,
                    category_orders={"archetype_name": ordered_segment_names(df_pca["archetype_name"].unique().tolist())},
                    labels={"x": "PCA Component 1", "y": "PCA Component 2", "archetype_name": "Segment"},
                    hover_data={"customer_id": True, "x": ":.2f", "y": ":.2f"},
                )
                centroids_df = df_pca.groupby("archetype_name", as_index=False).agg(x=("x", "mean"), y=("y", "mean"))
                fig_pca.add_trace(
                    go.Scatter(
                        x=centroids_df["x"],
                        y=centroids_df["y"],
                        mode="text",
                        text=centroids_df["archetype_name"],
                        textposition="top center",
                        showlegend=False,
                        textfont=dict(size=12, color="#212529"),
                    )
                )
                fig_pca.update_layout(
                    margin=dict(l=0, r=0, t=10, b=0),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    showlegend=True,
                    legend=dict(orientation="h", x=0, y=1.12, title=None),
                    height=360,
                    xaxis=dict(showgrid=True, gridcolor="#eef2f7", zeroline=False),
                    yaxis=dict(showgrid=True, gridcolor="#eef2f7", zeroline=False),
                )
                fig_pca.update_traces(marker=dict(size=7, opacity=0.82))
                pca_div = pyo.plot(fig_pca, output_type="div", include_plotlyjs="cdn")

                ordered_df = summary_df.copy()
                ordered_df["archetype_name"] = pd.Categorical(
                    ordered_df["archetype_name"],
                    categories=ordered_segment_names(ordered_df["archetype_name"].tolist()),
                    ordered=True,
                )
                ordered_df = ordered_df.sort_values(["archetype_name", "order"])

                fig_bar = go.Figure(go.Bar(
                    x=ordered_df["count"],
                    y=ordered_df["archetype_name"],
                    orientation="h",
                    marker_color=[segment_color(value) for value in ordered_df["archetype_name"]],
                    text=ordered_df["count"],
                    textposition="auto",
                ))
                fig_bar.update_layout(
                    margin=dict(l=0, r=20, t=20, b=0),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    height=280,
                    xaxis=dict(showgrid=True, gridcolor="#eef2f7"),
                    yaxis=dict(autorange="reversed"),
                    showlegend=False,
                )
                bar_div = pyo.plot(fig_bar, output_type="div", include_plotlyjs=False)

                fig_pie = go.Figure(go.Pie(
                    labels=ordered_df["archetype_name"],
                    values=ordered_df["count"],
                    hole=0.58,
                    marker=dict(colors=[segment_color(value) for value in ordered_df["archetype_name"]]),
                    textinfo="percent",
                ))
                fig_pie.update_layout(
                    margin=dict(l=0, r=0, t=20, b=0),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    height=280,
                    showlegend=True,
                    legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.12),
                )
                pie_div = pyo.plot(fig_pie, output_type="div", include_plotlyjs=False)

            info_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="#6c757d" class="bi bi-info-circle ms-1" viewBox="0 0 16 16"><path d="M8 15A7 7 0 1 1 8 1a7 7 0 0 1 0 14zm0 1A8 8 0 1 0 8 0a8 8 0 0 0 0 16z"/><path d="m8.93 6.588-2.29.287-.082.38.45.083c.294.07.352.176.288.469l-.738 3.468c-.194.897.105 1.319.808 1.319.545 0 1.178-.252 1.465-.598l.088-.416c-.2.176-.492.246-.686.246-.275 0-.375-.193-.304-.533L8.93 6.588zM9 4.5a1 1 0 1 1-2 0 1 1 0 0 1 2 0z"/></svg>"""

            chart_pca_card = Card(
                Div(
                    Span("Customer Segments - PCA Projection", cls="fw-bold text-dark"),
                    NotStr(info_svg),
                    cls="card-header bg-white border-0 pt-3 px-4 pb-0"
                ),
                Div(
                    NotStr(pca_div) if pca_div else Div("PCA data not available for this run.", cls="alert alert-warning m-3"),
                    cls="card-body p-2 pt-0"
                ),
                cls="mb-4",
                style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
            )

            row2 = Div(
                Div(
                    Card(
                        Div("Customers per Segment", cls="card-header bg-white border-0 fw-bold text-dark pt-3 pb-0"),
                        Div(NotStr(bar_div), cls="card-body p-2 pt-0"),
                        cls="h-100",
                        style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
                    ),
                    cls="col-12 col-xl-7"
                ),
                Div(
                    Card(
                        Div("Segment Share", cls="card-header bg-white border-0 fw-bold text-dark pt-3 pb-0"),
                        Div(NotStr(pie_div), cls="card-body p-2 pt-0"),
                        cls="h-100",
                        style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
                    ),
                    cls="col-12 col-xl-5"
                ),
                cls="row g-4 mb-4"
            )

            export_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-download me-2" viewBox="0 0 16 16"><path d="M.5 9.9a.5.5 0 0 1 .5.5v2.5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2.5a.5.5 0 0 1 1 0v2.5a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2v-2.5a.5.5 0 0 1 .5-.5z"/><path d="M7.646 11.854a.5.5 0 0 0 .708 0l3-3a.5.5 0 0 0-.708-.708L8.5 10.293V1.5a.5.5 0 0 0-1 0v8.793L5.354 8.146a.5.5 0 1 0-.708.708l3 3z"/></svg>"""
            pdf_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-file-earmark-pdf me-2" viewBox="0 0 16 16"><path d="M5.523 6.359c.64 0 1.08.17 1.32.512.24.341.36.79.36 1.347 0 .552-.12.996-.36 1.332-.24.336-.68.504-1.32.504H4.75v1.708H3.5V6.359h2.023zm-.128 2.614c.257 0 .442-.061.555-.183.112-.123.168-.313.168-.57 0-.263-.056-.459-.168-.586-.113-.128-.298-.192-.555-.192H4.75v1.531h.645zM8.887 6.359c.796 0 1.4.217 1.812.649.411.432.617 1.088.617 1.967 0 .88-.206 1.536-.617 1.968-.412.432-1.016.648-1.812.648H7.137V6.359h1.75zm-.055 4.149c.422 0 .727-.127.914-.383.187-.256.281-.655.281-1.199 0-.543-.094-.942-.281-1.199-.187-.256-.492-.383-.914-.383h-.445v3.164h.445zM14.5 1.5v13a.5.5 0 0 1-.5.5H2a.5.5 0 0 1-.5-.5V1.5A.5.5 0 0 1 2 1h8.293L14.5 5.207V1.5zM10 1.707V5.5h3.793L10 1.707z"/></svg>"""

            actions_row = Div(
                Div(
                    A("View Detailed Segments ->", href=f"/segments?run_id={run_id}", cls="btn btn-primary fw-medium px-4 py-2 me-2"),
                    A("View Cluster Evaluation ->", href=f"/evaluate?run_id={run_id}", cls="btn btn-light border fw-medium px-4 py-2 text-dark"),
                    cls="d-flex align-items-center flex-wrap gap-2"
                ),
                Div(
                    A(NotStr(pdf_svg), "Download PDF Report", href=f"/reports/run.pdf?run_id={run_id}", cls="btn btn-outline-primary fw-medium px-4 py-2"),
                    A(NotStr(export_svg), "Export Results CSV", href=f"/segments/export?run_id={run_id}", cls="btn btn-outline-success fw-medium px-4 py-2"),
                    cls="d-flex align-items-center flex-wrap gap-2"
                ),
                cls="d-flex justify-content-between align-items-center mt-3 pt-2 flex-wrap gap-3"
            )

            return page_shell("Dashboard", header, row1, chart_pca_card, row2, actions_row, current_path="/dashboard", current_user_name=user_display_name(user))
        finally:
            db.close()
