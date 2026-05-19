from fasthtml.common import Title, Style, Div, Header, A, Span, NotStr, Form, Button
from faststrap import Container

def app_navbar(current_path="/dashboard", current_user_name=None):
    brand_svg = """<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" fill="#0d6efd" class="bi bi-bar-chart-fill me-2" viewBox="0 0 16 16"><path d="M1 11a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1H2a1 1 0 0 1-1-1v-3zm5-4a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V7zm5-5a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1h-2a1 1 0 0 1-1-1V2z"/></svg>"""
    
    links = [
        ("Upload", "/upload"),
        ("Dashboard", "/dashboard"),
        ("Segments", "/segments"),
        ("Evaluate", "/evaluate"),
        ("Predict", "/predict")
    ]
    
    nav_items = []
    for text, href in links:
        # Determine if this nav item is active based on current_path
        is_active = (current_path == href)
        
        if is_active:
            nav_items.append(A(
                text,
                href=href,
                cls="btn btn-primary btn-sm rounded-pill px-3 fw-bold shadow-sm mx-1",
                style="font-size: 14px;"
            ))
        else:
            nav_items.append(A(
                text,
                href=href,
                cls="btn btn-sm rounded-pill px-3 mx-1 text-dark border-0",
                style="font-size: 14px; font-weight: 500; background: transparent;",
            ))
            
    reset_form = Form(
        Button(
            "Reset My Data",
            type="submit",
            cls="btn btn-outline-danger btn-sm rounded-pill px-3 ms-2",
            style="font-size: 13px; font-weight: 600;"
        ),
        action="/system/reset",
        method="post",
        onsubmit="return confirm('This will delete your saved runs, transactions, and trained models. Continue?');",
        cls="mb-0"
    )

    logout_form = Form(
        Button(
            "Logout",
            type="submit",
            cls="btn btn-sm rounded-pill px-3 ms-2 text-dark border",
            style="font-size: 13px; font-weight: 600; background: white;"
        ),
        action="/auth/logout",
        method="post",
        cls="mb-0"
    )

    user_badge = (
        Span(
            current_user_name,
            cls="badge rounded-pill text-dark border px-3 py-2 ms-2",
            style="background-color: #f8f9fa; font-size: 12px; font-weight: 600;"
        )
        if current_user_name else None
    )

    return Header(
        Container(
            Div(
                A(NotStr(brand_svg), Span("SME Segmentor", cls="fw-bold text-dark", style="font-size: 18px;"), href="/", cls="d-flex align-items-center text-decoration-none"),
                Div(*nav_items, user_badge, reset_form, logout_form, cls="d-flex align-items-center flex-wrap justify-content-end"),
                cls="d-flex justify-content-between align-items-center py-3 gap-3 flex-wrap"
            )
        ),
        cls="bg-white border-bottom mb-4", style="border-color: rgba(0,0,0,0.07) !important;"
    )

def page_shell(page_title: str, *content, current_path="/dashboard", current_user_name=None):
    return (
        Title(f"{page_title} - SME Segmentor"),
        Style("""
body { background-color: #f8f9fa; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; color: #212529; }
.card { box-shadow: 0 1px 4px rgba(0,0,0,0.03); border-radius: 12px; border: 1px solid rgba(0,0,0,0.08); }
.btn-sm.border-0:hover { background-color: rgba(0, 0, 0, 0.05) !important; }
.htmx-indicator { display: none !important; }
.htmx-request .htmx-indicator, .htmx-request.htmx-indicator { display: inline-flex !important; }
.htmx-request .default-label { display: none !important; }
.table > :not(caption) > * > * { padding-top: 0.85rem; padding-bottom: 0.85rem; }
#upload-dropzone.drag-active { border-color: #0d6efd !important; background-color: #e9f2ff !important; transform: translateY(-1px); }
.upload-form { position: relative; }
.upload-progress-overlay { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; pointer-events: none; z-index: 2; }
.upload-progress-badge { padding: 0.75rem 1rem; border-radius: 999px; background: rgba(13, 110, 253, 0.92); color: #fff; font-size: 13px; font-weight: 600; box-shadow: 0 12px 30px rgba(13, 110, 253, 0.22); }
.upload-form.htmx-request #upload-dropzone { opacity: 0.6; pointer-events: none; cursor: progress !important; }
.upload-form.htmx-request #csv-file-input { pointer-events: none; }
        """),
        app_navbar(current_path, current_user_name=current_user_name),
        Div(*content, cls="container pb-5")
    )

def empty_shell(page_title: str, *content, current_path="/upload"):
    return (
        Title(f"{page_title} - SME Segmentor"),
        Style("""
body { background-color: #f8f9fa; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
.card { box-shadow: 0 1px 4px rgba(0,0,0,0.03); border-radius: 12px; border: 1px solid rgba(0,0,0,0.08); }
#upload-dropzone.drag-active { border-color: #0d6efd !important; background-color: #e9f2ff !important; transform: translateY(-1px); }
.htmx-indicator { display: none !important; }
.htmx-request .htmx-indicator, .htmx-request.htmx-indicator { display: inline-flex !important; }
.htmx-request .default-label { display: none !important; }
.upload-form { position: relative; }
.upload-progress-overlay { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; pointer-events: none; z-index: 2; }
.upload-progress-badge { padding: 0.75rem 1rem; border-radius: 999px; background: rgba(13, 110, 253, 0.92); color: #fff; font-size: 13px; font-weight: 600; box-shadow: 0 12px 30px rgba(13, 110, 253, 0.22); }
.upload-form.htmx-request #upload-dropzone { opacity: 0.6; pointer-events: none; cursor: progress !important; }
.upload-form.htmx-request #csv-file-input { pointer-events: none; }
        """),
        Div(*content, cls="container d-flex justify-content-center pt-5 flex-column align-items-center mb-5", style="min-height: 100vh;")
    )
