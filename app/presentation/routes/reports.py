from sqlalchemy import func
from starlette.requests import Request
from starlette.responses import Response

from app.domain.models.segment import SegmentAssignment, SegmentationRun
from app.domain.services.auth import require_user
from app.domain.services.reporting import build_run_report_pdf
from app.infrastructure.database.session import get_db


def setup_report_routes(app):
    @app.get("/reports/run.pdf")
    def download_run_report(req: Request, run_id: str):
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
                return Response("Run not found.", media_type="text/plain", status_code=404)

            groups = (
                db.query(
                    SegmentAssignment.archetype_name.label("archetype_name"),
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
                .order_by(func.count(SegmentAssignment.id).desc())
                .all()
            )
            if not groups:
                return Response("No segment data found for this run.", media_type="text/plain", status_code=404)

            segment_rows = [
                {
                    "archetype_name": row.archetype_name,
                    "count": int(row.count),
                    "avg_recency": float(row.avg_recency or 0),
                    "avg_frequency": float(row.avg_frequency or 0),
                    "avg_monetary": float(row.avg_monetary or 0),
                }
                for row in groups
            ]
            pdf_bytes = build_run_report_pdf(run, segment_rows)
            safe_name = (run.filename or f"segmentation_{run.run_id}").replace(" ", "_").replace(".csv", "")

            return Response(
                pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{safe_name}_report.pdf"'},
            )
        finally:
            db.close()
