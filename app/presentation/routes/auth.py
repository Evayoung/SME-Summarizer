from fasthtml.common import A, Button, Div, Form, H2, Input, Label, P, RedirectResponse
from faststrap import Alert, Card
from starlette.requests import Request

from app.domain.models.user import User
from app.domain.services.auth import (
    get_current_user,
    hash_password,
    login_user,
    logout_user,
    normalize_email,
    verify_password,
)
from app.infrastructure.database.session import get_db
from app.presentation.components.layout import empty_shell


def _auth_shell(title, subtitle, form_content, alt_copy, alt_href, notice=None):
    card = Card(
        Div(
            P("SME SEGMENTOR", cls="text-uppercase text-primary fw-bold mb-2", style="font-size: 12px; letter-spacing: 0.08em;"),
            H2(title, cls="fw-bold text-dark mb-1", style="font-size: 28px;"),
            P(subtitle, cls="text-muted mb-4", style="font-size: 14px;"),
            notice,
            form_content,
            Div(
                P(alt_copy, cls="text-muted mb-0", style="font-size: 13px;"),
                A("Continue here", href=alt_href, cls="fw-semibold text-decoration-none"),
                cls="d-flex justify-content-between align-items-center pt-3 mt-4 border-top flex-wrap gap-2"
            ),
            cls="p-4 p-md-5"
        ),
        style="max-width: 520px; width: 100%; border-top: 4px solid #0d6efd;"
    )
    return empty_shell(title, card)


def setup_auth_routes(app):
    @app.get("/auth/login")
    def login_page(req: Request, registered: int = 0, logged_out: int = 0):
        db_gen = get_db()
        db = next(db_gen)

        try:
            if get_current_user(req, db):
                return RedirectResponse(url="/upload", status_code=303)
        finally:
            db.close()

        notice = None
        if registered:
            notice = Alert("Account created successfully. You can now sign in.", variant="success", dismissible=True)
        if logged_out:
            notice = Alert("You have been signed out.", variant="info", dismissible=True)

        form = Form(
            Div(
                Label("Email Address", cls="form-label fw-semibold"),
                Input(type="email", name="email", placeholder="name@example.com", required=True, cls="form-control"),
                cls="mb-3"
            ),
            Div(
                Label("Password", cls="form-label fw-semibold"),
                Input(type="password", name="password", placeholder="Enter your password", required=True, cls="form-control"),
                cls="mb-4"
            ),
            Button("Sign In", type="submit", cls="btn btn-primary w-100 fw-semibold py-2"),
            action="/auth/login",
            method="post",
        )
        return _auth_shell(
            "Welcome back",
            "Sign in to access your segmentation runs, exports, and reports.",
            form,
            "Need an account?",
            "/auth/register",
            notice=notice,
        )

    @app.post("/auth/login")
    async def login(req: Request):
        form = await req.form()
        email = normalize_email(form.get("email", ""))
        password = str(form.get("password", "")).strip()

        db_gen = get_db()
        db = next(db_gen)
        try:
            user = db.query(User).filter(User.email == email).first()
            if not user or not verify_password(password, user.password_hash):
                notice = Alert("Invalid email or password. Please try again.", variant="danger", dismissible=True)
                form_content = Form(
                    Div(
                        Label("Email Address", cls="form-label fw-semibold"),
                        Input(type="email", name="email", value=email, placeholder="name@example.com", required=True, cls="form-control"),
                        cls="mb-3"
                    ),
                    Div(
                        Label("Password", cls="form-label fw-semibold"),
                        Input(type="password", name="password", placeholder="Enter your password", required=True, cls="form-control"),
                        cls="mb-4"
                    ),
                    Button("Sign In", type="submit", cls="btn btn-primary w-100 fw-semibold py-2"),
                    action="/auth/login",
                    method="post",
                )
                return _auth_shell(
                    "Welcome back",
                    "Sign in to access your segmentation runs, exports, and reports.",
                    form_content,
                    "Need an account?",
                    "/auth/register",
                    notice=notice,
                )

            login_user(req, user)
            return RedirectResponse(url="/upload", status_code=303)
        finally:
            db.close()

    @app.get("/auth/register")
    def register_page(req: Request):
        db_gen = get_db()
        db = next(db_gen)

        try:
            if get_current_user(req, db):
                return RedirectResponse(url="/upload", status_code=303)
        finally:
            db.close()

        form = Form(
            Div(
                Label("Full Name", cls="form-label fw-semibold"),
                Input(type="text", name="full_name", placeholder="Your full name", required=True, cls="form-control"),
                cls="mb-3"
            ),
            Div(
                Label("Email Address", cls="form-label fw-semibold"),
                Input(type="email", name="email", placeholder="name@example.com", required=True, cls="form-control"),
                cls="mb-3"
            ),
            Div(
                Label("Password", cls="form-label fw-semibold"),
                Input(type="password", name="password", placeholder="Create a password", required=True, cls="form-control"),
                cls="mb-3"
            ),
            Div(
                Label("Confirm Password", cls="form-label fw-semibold"),
                Input(type="password", name="confirm_password", placeholder="Repeat your password", required=True, cls="form-control"),
                cls="mb-4"
            ),
            Button("Create Account", type="submit", cls="btn btn-primary w-100 fw-semibold py-2"),
            action="/auth/register",
            method="post",
        )
        return _auth_shell(
            "Create your workspace",
            "Each user gets a separate account and only sees their own segmentation runs.",
            form,
            "Already have an account?",
            "/auth/login",
        )

    @app.post("/auth/register")
    async def register(req: Request):
        form = await req.form()
        full_name = str(form.get("full_name", "")).strip()
        email = normalize_email(form.get("email", ""))
        password = str(form.get("password", "")).strip()
        confirm_password = str(form.get("confirm_password", "")).strip()

        error_message = None
        if len(full_name) < 2:
            error_message = "Please enter your full name."
        elif len(password) < 6:
            error_message = "Password must be at least 6 characters long."
        elif password != confirm_password:
            error_message = "Password confirmation does not match."

        db_gen = get_db()
        db = next(db_gen)
        try:
            if not error_message and db.query(User).filter(User.email == email).first():
                error_message = "An account with that email already exists."

            if error_message:
                notice = Alert(error_message, variant="danger", dismissible=True)
                form_content = Form(
                    Div(
                        Label("Full Name", cls="form-label fw-semibold"),
                        Input(type="text", name="full_name", value=full_name, placeholder="Your full name", required=True, cls="form-control"),
                        cls="mb-3"
                    ),
                    Div(
                        Label("Email Address", cls="form-label fw-semibold"),
                        Input(type="email", name="email", value=email, placeholder="name@example.com", required=True, cls="form-control"),
                        cls="mb-3"
                    ),
                    Div(
                        Label("Password", cls="form-label fw-semibold"),
                        Input(type="password", name="password", placeholder="Create a password", required=True, cls="form-control"),
                        cls="mb-3"
                    ),
                    Div(
                        Label("Confirm Password", cls="form-label fw-semibold"),
                        Input(type="password", name="confirm_password", placeholder="Repeat your password", required=True, cls="form-control"),
                        cls="mb-4"
                    ),
                    Button("Create Account", type="submit", cls="btn btn-primary w-100 fw-semibold py-2"),
                    action="/auth/register",
                    method="post",
                )
                return _auth_shell(
                    "Create your workspace",
                    "Each user gets a separate account and only sees their own segmentation runs.",
                    form_content,
                    "Already have an account?",
                    "/auth/login",
                    notice=notice,
                )

            user = User(full_name=full_name, email=email, password_hash=hash_password(password))
            db.add(user)
            db.commit()
            db.refresh(user)
            login_user(req, user)
            return RedirectResponse(url="/upload", status_code=303)
        finally:
            db.close()

    @app.post("/auth/logout")
    def logout(req: Request):
        logout_user(req)
        return RedirectResponse(url="/auth/login?logged_out=1", status_code=303)
