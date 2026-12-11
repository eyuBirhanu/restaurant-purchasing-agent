"""Scheduler secret check and signed approval-link tokens."""

import hmac

from fastapi import Header
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import get_settings
from app.core.errors import AppError

APPROVAL_LINK_MAX_AGE_SECONDS = 24 * 60 * 60


def require_cron_secret(x_cron_secret: str = Header(default="")) -> None:
    expected = get_settings().cron_secret
    if not expected or not hmac.compare_digest(x_cron_secret, expected):
        raise AppError(401, "unauthorized", "Missing or invalid scheduler secret.")


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().approval_link_secret, salt="approval-link")


def sign_approval_link(link_id: str) -> str:
    return _serializer().dumps({"link_id": link_id})


def read_approval_link(token: str) -> str:
    """Returns the link id. Single use is enforced in the database (approval_links.used_at)."""
    try:
        data = _serializer().loads(token, max_age=APPROVAL_LINK_MAX_AGE_SECONDS)
    except SignatureExpired as exc:
        raise AppError(410, "link_expired", "This approval link has expired.") from exc
    except BadSignature as exc:
        raise AppError(404, "link_invalid", "This approval link is not valid.") from exc
    return data["link_id"]
