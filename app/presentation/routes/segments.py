from datetime import datetime

import pandas as pd
from fasthtml.common import A, Div, H2, P, Span, Table, Tbody, Td, Th, Thead, Tr, NotStr
from faststrap import Badge, Card
from sqlalchemy import func
from starlette.requests import Request
from starlette.responses import Response

from app.domain.models.segment import SegmentAssignment, SegmentationRun
from app.domain.services.auth import require_user, user_display_name
from app.domain.services.segment_meta import (
    SEGMENT_ORDER,
    ordered_segment_names,
    segment_action,
    segment_color,
)
from app.infrastructure.database.session import get_db
from app.presentation.components.layout import page_shell


def _recommended_action_card(archetype: str, color_hex: str):
    return Div(
        P("RECOMMENDED ACTION", cls="fw-bold mb-1", style=f"font-size: 10px; color: {color_hex};"),
        P(segment_action(archetype), cls="mb-0 text-dark", style="font-size: 13px;"),
        cls="p-3 mt-4",
        style=f"background-color: {color_hex}15; border-radius: 10px;"
    )


def _empty_segments_state(current_user_name=None):
    return page_shell(
        "Segments",
        Div(
            P("Please upload a transaction dataset first to generate segments.", cls="alert alert-warning mx-auto mt-5"),
            cls="mx-auto",
            style="max-width: 640px;"
        ),
        current_path="/segments",
        current_user_name=current_user_name,
    )


def setup_segments_routes(app):
    @app.get("/segments")
    def segments(req: Request, run_id: str = None):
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
                    return _empty_segments_state(user_display_name(user))

            run = (
                db.query(SegmentationRun)
                .filter(
                    SegmentationRun.run_id == run_id,
                    SegmentationRun.user_id == user.id,
                )
                .first()
            )
            if not run:
                return _empty_segments_state(user_display_name(user))

            groups = (
                db.query(
                    SegmentAssignment.archetype_name,
                    func.count(SegmentAssignment.id).label("count"),
                    func.avg(SegmentAssignment.recency_value).label("avg_recency"),
                    func.avg(SegmentAssignment.frequency_value).label("avg_frequency"),
                    func.avg(SegmentAssignment.monetary_value).label("avg_monetary"),
                )
                .filter(
                    SegmentAssignment.run_id == run_id,
                    SegmentAssignment.user_id == user.id,
                )
                .group_by(SegmentAssignment.archetype_name)
                .all()
            )

            if not groups:
                return _empty_segments_state(user_display_name(user))

            groups = sorted(groups, key=lambda row: SEGMENT_ORDER.get(row[0], 999))
            run_date_str = run.created_at.strftime("%d %b %Y") if run.created_at else datetime.now().strftime("%d %b %Y")

            export_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" class="bi bi-download me-1" viewBox="0 0 16 16"><path d="M.5 9.9a.5.5 0 0 1 .5.5v2.5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2.5a.5.5 0 0 1 1 0v2.5a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2v-2.5a.5.5 0 0 1 .5-.5z"/><path d="M7.646 11.854a.5.5 0 0 0 .708 0l3-3a.5.5 0 0 0-.708-.708L8.5 10.293V1.5a.5.5 0 0 0-1 0v8.793L5.354 8.146a.5.5 0 1 0-.708.708l3 3z"/></svg>"""

            header = Div(
                H2("Customer Segment Profiles", cls="fw-bold mb-0 text-dark", style="font-size: 22px;"),
                Div(
                    Badge(f"Run: {run_date_str}", cls="rounded-pill border text-dark fw-medium px-3 py-2 me-3", style="background-color: #f8f9fa; font-size: 13px;"),
                    A("Download PDF Report", href=f"/reports/run.pdf?run_id={run_id}", cls="btn btn-outline-primary fw-medium px-3 py-1"),
                    A(NotStr(export_svg), " Export All CSV", href=f"/segments/export?run_id={run_id}", cls="btn btn-outline-success fw-medium px-3 py-1"),
                    cls="d-flex align-items-center flex-wrap gap-2"
                ),
                cls="d-flex justify-content-between align-items-center mb-4 mt-2 flex-wrap gap-3"
            )

            cal_icon = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" class="bi bi-calendar3 me-2 text-muted" viewBox="0 0 16 16"><path d="M14 0H2a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V2a2 2 0 0 0-2-2zM1 3.857C1 3.384 1.448 3 2 3h12c.552 0 1 .384 1 .857v10.286c0 .473-.448.857-1 .857H2c-.552 0-1-.384-1-.857V3.857z"/></svg>"""
            ref_icon = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" class="bi bi-arrow-repeat me-2 text-muted" viewBox="0 0 16 16"><path d="M11.534 7h3.932a.25.25 0 0 1 .192.41l-1.966 2.36a.25.25 0 0 1-.384 0l-1.966-2.36a.25.25 0 0 1 .192-.41zm-11 2h3.932a.25.25 0 0 0 .192-.41L2.692 6.23a.25.25 0 0 0-.384 0L.342 8.59A.25.25 0 0 0 .534 9z"/><path fill-rule="evenodd" d="M8 3c-1.552 0-2.94.707-3.857 1.818a.5.5 0 1 1-.771-.636A6.002 6.002 0 0 1 13.917 7H12.9A5.002 5.002 0 0 0 8 3zM3.1 9a5.002 5.002 0 0 0 8.757 2.182.5.5 0 1 1 .771.636A6.002 6.002 0 0 1 2.083 9H3.1z"/></svg>"""
            mon_icon = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" fill="currentColor" class="bi bi-cash-stack me-2 text-muted" viewBox="0 0 16 16"><path d="M14 12V4a1 1 0 0 0-1-1H3a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h10a1 1 0 0 0 1-1z"/><path d="M4 5a1 1 0 0 1 1-1h6a1 1 0 1 1 0 2H5a1 1 0 0 1-1-1zm0 6a1 1 0 0 1 1-1h6a1 1 0 1 1 0 2H5a1 1 0 0 1-1-1z"/></svg>"""

            cards = []
            for index, group in enumerate(groups):
                archetype_name = group[0]
                color_hex = segment_color(archetype_name)
                pct = round((group[1] / run.total_customers) * 100, 1) if run.total_customers else 0

                stat_rows = Div(
                    Div(NotStr(cal_icon), Span("Avg. Recency", cls="text-muted", style="font-size: 13px;"), Span(f"{int(group[2])} days", cls="fw-bold ms-auto", style="font-size: 13px;"), cls="d-flex align-items-center py-2 border-bottom", style="border-color: #f1f3f5 !important;"),
                    Div(NotStr(ref_icon), Span("Avg. Frequency", cls="text-muted", style="font-size: 13px;"), Span(f"{int(group[3])} purchases", cls="fw-bold ms-auto", style="font-size: 13px;"), cls="d-flex align-items-center py-2 border-bottom", style="border-color: #f1f3f5 !important;"),
                    Div(NotStr(mon_icon), Span("Avg. Monetary", cls="text-muted", style="font-size: 13px;"), Span(f"N{int(group[4]):,} total spend", cls="fw-bold ms-auto", style="font-size: 13px;"), cls="d-flex align-items-center py-2"),
                    cls="mb-2"
                )

                footer = Div(
                    Span(f"{pct}% of total customer base", cls="text-muted", style="font-size: 11px;"),
                    A(
                        "View customers in this segment ->",
                        href=f"/segments/detail?run_id={run_id}&archetype={archetype_name}",
                        cls="text-decoration-none",
                        style="font-size: 13px; font-weight: 500; color: #0d6efd;"
                    ),
                    cls="d-flex justify-content-between align-items-center mt-3 pt-3 flex-wrap gap-2"
                )

                col_cls = "col-12 col-lg-6"
                if len(groups) % 2 == 1 and index == len(groups) - 1:
                    col_cls += " mx-auto"

                cards.append(
                    Div(
                        Card(
                            Div(
                                Div(
                                    Span("•", style=f"color: {color_hex}; font-size: 18px;", cls="me-2"),
                                    Span(archetype_name, cls="fw-bold text-dark", style="font-size: 18px;"),
                                    Badge(f"{group[1]:,} customers", cls="rounded-pill border text-dark fw-medium ms-auto", style="background-color: #f8f9fa; font-size: 11px;"),
                                    cls="d-flex align-items-center mb-4"
                                ),
                                stat_rows,
                                _recommended_action_card(archetype_name, color_hex),
                                footer,
                                cls="p-4"
                            ),
                            cls="h-100",
                            style=f"border-radius: 14px; border: 1px solid #dee2e6; border-left: 4px solid {color_hex}; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
                        ),
                        cls=col_cls
                    )
                )

            return page_shell("Segments", header, Div(*cards, cls="row g-4"), current_path="/segments", current_user_name=user_display_name(user))
        finally:
            db.close()

    @app.get("/segments/detail")
    def segment_detail(req: Request, run_id: str, archetype: str):
        db_gen = get_db()
        db = next(db_gen)

        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect

            run = (
                db.query(SegmentationRun)
                .filter(
                    SegmentationRun.run_id == run_id,
                    SegmentationRun.user_id == user.id,
                )
                .first()
            )
            if not run:
                return _empty_segments_state(user_display_name(user))

            detail_df = pd.read_sql(
                db.query(SegmentAssignment)
                .filter(
                    SegmentAssignment.run_id == run_id,
                    SegmentAssignment.user_id == user.id,
                    SegmentAssignment.archetype_name == archetype,
                )
                .statement,
                db.bind,
            )
            if detail_df.empty:
                return page_shell(
                    "Segment Detail",
                    Div(P("No customers were found in that segment.", cls="alert alert-warning mx-auto mt-5"), cls="mx-auto", style="max-width: 640px;"),
                    current_path="/segments",
                    current_user_name=user_display_name(user),
                )

            detail_df = detail_df.sort_values(["monetary_value", "frequency_value"], ascending=[False, False])
            color_hex = segment_color(archetype)

            rows = []
            for row in detail_df.itertuples(index=False):
                rows.append(
                    Tr(
                        Td(str(row.customer_ref)),
                        Td(f"{float(row.recency_value):.0f}"),
                        Td(f"{float(row.frequency_value):.0f}"),
                        Td(f"N{float(row.monetary_value):,.2f}"),
                    )
                )

            table = Table(
                Thead(Tr(Th("Customer ID"), Th("Recency"), Th("Frequency"), Th("Monetary"))),
                Tbody(*rows),
                cls="table table-hover align-middle mb-0"
            )

            header = Div(
                Div(
                    H2(archetype, cls="fw-bold mb-1 text-dark"),
                    P("Customer-level view for this segment.", cls="text-muted mb-0"),
                ),
                Div(
                    A("Back to Segments", href=f"/segments?run_id={run_id}", cls="btn btn-light border me-2"),
                    A("Export This Segment", href=f"/segments/export?run_id={run_id}&archetype={archetype}", cls="btn btn-outline-success"),
                    cls="d-flex align-items-center flex-wrap gap-2"
                ),
                cls="d-flex justify-content-between align-items-center mb-4 flex-wrap gap-3"
            )

            summary = Card(
                Div(
                    Span("Segment Snapshot", cls="fw-bold"),
                    Badge(f"{len(detail_df):,} customers", cls="rounded-pill", style=f"background-color: {color_hex};"),
                    cls="d-flex justify-content-between align-items-center mb-3"
                ),
                Div(
                    Div(P("Avg. Recency", cls="text-muted mb-1"), P(f"{detail_df['recency_value'].mean():.0f} days", cls="fw-bold mb-0")),
                    Div(P("Avg. Frequency", cls="text-muted mb-1"), P(f"{detail_df['frequency_value'].mean():.0f} purchases", cls="fw-bold mb-0")),
                    Div(P("Avg. Monetary", cls="text-muted mb-1"), P(f"N{detail_df['monetary_value'].mean():,.2f}", cls="fw-bold mb-0")),
                    cls="d-flex justify-content-between flex-wrap gap-3"
                ),
                cls="p-4 mb-4",
                style=f"border-radius: 14px; border: 1px solid #dee2e6; border-top: 4px solid {color_hex}; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);"
            )

            table_card = Card(Div(table, cls="table-responsive"), style="border-radius: 14px; border: 1px solid #dee2e6; box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);")
            return page_shell("Segment Detail", header, summary, table_card, current_path="/segments", current_user_name=user_display_name(user))
        finally:
            db.close()

    @app.get("/segments/export")
    def export_segments(req: Request, run_id: str, archetype: str = None):
        db_gen = get_db()
        db = next(db_gen)

        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect

            query = db.query(SegmentAssignment).filter(
                SegmentAssignment.run_id == run_id,
                SegmentAssignment.user_id == user.id,
            )
            if archetype:
                query = query.filter(SegmentAssignment.archetype_name == archetype)

            export_df = pd.read_sql(query.statement, db.bind)
            if export_df.empty:
                return Response("No rows available for export.", media_type="text/plain", status_code=404)

            filename_suffix = archetype.lower().replace(" ", "_").replace("/", "_") if archetype else "all_segments"
            csv_data = export_df.drop(columns=["id", "user_id"], errors="ignore").to_csv(index=False)
            return Response(
                content=csv_data,
                media_type="text/csv",
                headers={"Content-Disposition": f'attachment; filename="{filename_suffix}_{run_id}.csv"'},
            )
        finally:
            db.close()
