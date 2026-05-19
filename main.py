import os
from pathlib import Path

from fasthtml.common import FastHTML, serve
from faststrap import add_bootstrap
from starlette.middleware.sessions import SessionMiddleware

from app.infrastructure.database.init_db import init_db

from app.presentation.routes.auth import setup_auth_routes
from app.presentation.routes.upload import TEMP_STORAGE, cleanup_stale_uploads, setup_upload_routes
from app.presentation.routes.segment import setup_segment_routes
from app.presentation.routes.dashboard import setup_dashboard_routes
from app.presentation.routes.segments import setup_segments_routes
from app.presentation.routes.evaluate import setup_evaluate_routes
from app.presentation.routes.predict import setup_predict_routes
from app.presentation.routes.reports import setup_report_routes
from app.presentation.routes.system import setup_system_routes


def _session_secret():
    env_secret = os.environ.get("SESSION_SECRET")
    if env_secret:
        return env_secret

    secret_file = Path(".sesskey")
    if secret_file.exists():
        return secret_file.read_text(encoding="utf-8").strip()

    generated_secret = os.urandom(32).hex()
    secret_file.write_text(generated_secret, encoding="utf-8")
    return generated_secret


app = FastHTML()
add_bootstrap(app, theme="blue-ocean")
app.add_middleware(SessionMiddleware, secret_key=_session_secret(), same_site="lax")

# Register routes using the setup pattern
setup_auth_routes(app)
setup_upload_routes(app)
setup_segment_routes(app, TEMP_STORAGE)
setup_dashboard_routes(app)
setup_segments_routes(app)
setup_evaluate_routes(app)
setup_predict_routes(app)
setup_report_routes(app)
setup_system_routes(app, TEMP_STORAGE)

def create_app():
    init_db()
    cleanup_stale_uploads()
    models_dir = os.environ.get("MODELS_DIR", "app/presentation/assets/models")
    os.makedirs(models_dir, exist_ok=True)

    return app

create_app()

if __name__ == "__main__":
    serve(port=5017)
