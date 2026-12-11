"""Sign-in: signed bearer tokens, demo passwords (scrypt) and role checks."""

import hashlib
import hmac
import os
from dataclasses import dataclass

from fastapi import Depends, Header
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.models import Restaurant, User

SESSION_MAX_AGE = 7 * 24 * 60 * 60


def _serializer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().approval_link_secret, salt=salt)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("scrypt$"):
        return False
    _, salt, digest = stored.split("$")
    check = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(check.hex(), digest)


def issue_token(user: User) -> str:
    return _serializer("session").dumps({"uid": user.id})


def sign_state(data: dict) -> str:
    return _serializer("oauth-state").dumps(data)


def read_state(state: str) -> dict:
    try:
        return _serializer("oauth-state").loads(state, max_age=600)
    except (BadSignature, SignatureExpired) as exc:
        raise AppError(400, "bad_state", "The sign-in request expired. Please try again.") from exc


@dataclass
class Current:
    user: User
    restaurant: Restaurant


def current(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> Current:
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise AppError(401, "unauthenticated", "Please sign in.")
    try:
        data = _serializer("session").loads(token, max_age=SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired) as exc:
        raise AppError(401, "unauthenticated", "Your session expired. Please sign in.") from exc
    user = db.get(User, data["uid"])
    if user is None:
        raise AppError(401, "unauthenticated", "Please sign in.")
    return Current(user=user, restaurant=db.get(Restaurant, user.restaurant_id))


def manager(ctx: Current = Depends(current)) -> Current:
    if ctx.user.role != "manager":
        raise AppError(403, "forbidden", "Only the owner or manager can do this.")
    return ctx
