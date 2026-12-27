import os
import time
from collections import defaultdict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import Current, current, issue_token, read_state, sign_state, verify_password
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.models import GoogleCredential, User
from app.services import google
from app.services.common import log

router = APIRouter(tags=["sign-in"])


class LoginBody(BaseModel):
    email: str
    password: str


def _user_out(user: User) -> dict:
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}


# Per email 5; per address 30, because behind a proxy many people can share one address.
LIMITS = {"email": 5, "ip": 30}
WINDOW_SECONDS = 15 * 60
_failures: dict[str, list[float]] = defaultdict(list)


def _address(request: Request) -> str:
    """The visitor's address. On Vercel it comes in a header that Vercel itself sets; anywhere
    else that header could be faked, so it is ignored."""
    if os.environ.get("VERCEL") and (real := request.headers.get("x-real-ip")):
        return real
    return request.client.host if request.client else "?"


def _recent(key: str) -> list[float]:
    cutoff = time.monotonic() - WINDOW_SECONDS
    _failures[key] = [t for t in _failures[key] if t > cutoff]
    return _failures[key]


@router.post("/auth/login")
def login(body: LoginBody, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    keys = (f"email:{email}", f"ip:{_address(request)}")
    locked = [k for k in keys if len(_recent(k)) >= LIMITS[k.split(":", 1)[0]]]
    if locked:
        # unlocks when the oldest counted failure is 15 minutes old
        wait = max(_recent(k)[0] + WINDOW_SECONDS - time.monotonic() for k in locked)
        minutes = max(1, round(wait / 60))
        raise AppError(
            429,
            "too_many_attempts",
            f"Sign-in is locked after too many wrong passwords. Please try again in "
            f"{minutes} minute{'s' if minutes != 1 else ''}.",
        )
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not user or not verify_password(body.password, user.password_hash):
        for k in keys:
            _failures[k].append(time.monotonic())
        raise AppError(401, "bad_login", "Wrong email or password.")
    return {"token": issue_token(user), "user": _user_out(user)}


@router.get("/auth/me")
def me(ctx: Current = Depends(current)):
    return {
        "user": _user_out(ctx.user),
        "restaurant": {
            "id": ctx.restaurant.id,
            "name": ctx.restaurant.name,
            "currency": ctx.restaurant.currency,
        },
    }


@router.get("/auth/google/start")
def google_login_start():
    """Sign in with Google (owner/manager). Only emails already registered can sign in."""
    if not get_settings().google_client_id:
        raise AppError(503, "google_not_configured", "Google sign-in isn't configured.")
    url = google.auth_url(sign_state({"purpose": "login"}), google.LOGIN_SCOPES, offline=False)
    return RedirectResponse(url)


@router.get("/google/connect")
def google_connect(ctx: Current = Depends(current)):
    if ctx.user.role != "manager":
        raise AppError(403, "forbidden", "Only the manager can connect Google.")
    state = sign_state({"purpose": "connect", "uid": ctx.user.id})
    return {"url": google.auth_url(state, google.CONNECT_SCOPES, offline=True)}


@router.get("/google/status")
def google_status(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    cred = google.credential(db, ctx.restaurant.id)
    return {
        "connected": cred is not None,
        "email": cred.email if cred else None,
        "connected_at": cred.connected_at if cred else None,
        "last_error": cred.last_error if cred else None,
    }


@router.post("/google/disconnect")
def google_disconnect(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    if ctx.user.role != "manager":
        raise AppError(403, "forbidden", "Only the manager can disconnect Google.")
    cred = google.credential(db, ctx.restaurant.id)
    if cred:
        db.delete(cred)
        db.commit()
    return {"connected": False}


@router.get("/google/callback")
def google_callback(
    code: str = "", state: str = "", error: str = "", db: Session = Depends(get_db)
):
    web = get_settings().public_web_url
    if error or not code:
        return RedirectResponse(f"{web}/login?error=google_cancelled")
    data = read_state(state)
    try:
        tokens = google.exchange_code(code)
        email = google.user_email(tokens["access_token"])
    except google.GoogleError:
        return RedirectResponse(f"{web}/login?error=google_failed")
    if data["purpose"] == "login":
        user = db.scalar(select(User).where(func.lower(User.email) == email))
        if not user or user.role != "manager":
            return RedirectResponse(f"{web}/login?error=not_registered")
        return RedirectResponse(f"{web}/login#token={issue_token(user)}")
    user = db.get(User, data.get("uid"))
    if not user or "refresh_token" not in tokens:
        return RedirectResponse(f"{web}/settings?google=failed")
    cred = google.credential(db, user.restaurant_id) or GoogleCredential(
        restaurant_id=user.restaurant_id
    )
    cred.email, cred.refresh_token = email, tokens["refresh_token"]
    cred.scopes, cred.connected_at, cred.last_error = tokens.get("scope", ""), google.now(), None
    db.add(cred)
    log(
        db,
        user.restaurant_id,
        "manager",
        "google_connected",
        f"Connected Google account {email} for sending emails and calendar events.",
    )
    db.commit()
    return RedirectResponse(f"{web}/settings?google=connected")
