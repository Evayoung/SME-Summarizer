import os
from pathlib import Path

from fasthtml.common import RedirectResponse
from starlette.requests import Request

from app.domain.models.customer import Customer
from app.domain.models.segment import SegmentAssignment, SegmentationRun
from app.domain.models.transaction import Transaction
from app.domain.services.auth import require_user
from app.infrastructure.database.session import get_db

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def purge_generated_artifacts(run_ids=None, user_id=None, temp_storage=None):
    if temp_storage:
        for session_key, entry in list(temp_storage.items()):
            if user_id is not None and isinstance(entry, dict) and entry.get("user_id") != user_id:
                continue
            path = entry.get("path") if isinstance(entry, dict) else entry
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
            temp_storage.pop(session_key, None)

    models_dir = Path(os.environ.get("MODELS_DIR", "app/presentation/assets/models"))
    if not models_dir.is_absolute():
        models_dir = PROJECT_ROOT / models_dir

    if models_dir.exists():
        if run_ids:
            for run_id in run_ids:
                for artifact_name in (f"pipeline_{run_id}.joblib", f"archetypes_{run_id}.joblib"):
                    artifact = models_dir / artifact_name
                    if artifact.exists():
                        try:
                            artifact.unlink()
                        except OSError:
                            continue
        elif user_id is None:
            for artifact in models_dir.glob("*.joblib"):
                try:
                    artifact.unlink()
                except OSError:
                    continue

    for stale_csv in PROJECT_ROOT.glob("temp_*.csv"):
        try:
            stale_csv.unlink()
        except OSError:
            continue


def purge_system_state(user_id: int, temp_storage=None):
    db_gen = get_db()
    db = next(db_gen)

    try:
        run_ids = [
            row[0]
            for row in db.query(SegmentationRun.run_id).filter(SegmentationRun.user_id == user_id).all()
        ]

        db.query(SegmentAssignment).filter(SegmentAssignment.user_id == user_id).delete()
        db.query(SegmentationRun).filter(SegmentationRun.user_id == user_id).delete()
        db.query(Transaction).filter(Transaction.user_id == user_id).delete()
        db.query(Customer).filter(Customer.user_id == user_id).delete()
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    purge_generated_artifacts(run_ids=run_ids, user_id=user_id, temp_storage=temp_storage)


def setup_system_routes(app, temp_storage):
    @app.post("/system/reset")
    def reset_system(req: Request):
        db_gen = get_db()
        db = next(db_gen)
        try:
            user, redirect = require_user(req, db)
            if redirect:
                return redirect
        finally:
            db.close()

        purge_system_state(user.id, temp_storage=temp_storage)
        return RedirectResponse(url="/upload?reset=1", status_code=303)
