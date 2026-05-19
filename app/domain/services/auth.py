import hashlib
import hmac
import os

from fasthtml.common import RedirectResponse

from app.domain.models.user import User

PBKDF2_ITERATIONS = 120_000


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        _, iterations, salt_hex, digest_hex = stored_hash.split("$", 3)
        expected = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(expected.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def login_user(request, user: User):
    request.session.clear()
    request.session["user_id"] = user.id


def logout_user(request):
    request.session.clear()


def get_current_user(request, db):
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.query(User).filter(User.id == user_id).first()


def require_user(request, db):
    user = get_current_user(request, db)
    if user:
        return user, None

    request.session.clear()
    return None, RedirectResponse(url="/auth/login", status_code=303)


def user_display_name(user: User) -> str:
    return (user.full_name or user.email or "User").strip()
