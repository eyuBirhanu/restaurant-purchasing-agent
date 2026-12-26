"""Gmail (send only) and Google Calendar over plain HTTPS with the manager's OAuth token."""

import base64
from datetime import UTC, date, datetime, timedelta
from email.message import EmailMessage
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import GoogleCredential

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
CONNECT_SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.events",
]
LOGIN_SCOPES = ["openid", "email", "profile"]


class GoogleError(Exception):
    pass


class GoogleUncertain(GoogleError):
    """The request left, but we don't know if Gmail accepted it."""


def auth_url(state: str, scopes: list[str], offline: bool) -> str:
    s = get_settings()
    params = {
        "client_id": s.google_client_id,
        "redirect_uri": s.google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "state": state,
        "include_granted_scopes": "true",
    }
    if offline:
        params |= {"access_type": "offline", "prompt": "consent"}
    return f"{AUTH_URL}?{urlencode(params)}"


def exchange_code(code: str) -> dict:
    s = get_settings()
    r = httpx.post(
        TOKEN_URL,
        data={
            "code": code,
            "client_id": s.google_client_id,
            "client_secret": s.google_client_secret,
            "redirect_uri": s.google_redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=15,
    )
    if r.status_code != 200:
        raise GoogleError(f"Google sign-in failed ({r.status_code}).")
    return r.json()


def user_email(access_token: str) -> str:
    r = httpx.get(USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}, timeout=10)
    if r.status_code != 200:
        raise GoogleError("Could not read the Google account email.")
    return r.json()["email"].lower()


def credential(db: Session, restaurant_id: str) -> GoogleCredential | None:
    return db.scalar(
        select(GoogleCredential).where(GoogleCredential.restaurant_id == restaurant_id)
    )


def _access_token(cred: GoogleCredential) -> str:
    s = get_settings()
    r = httpx.post(
        TOKEN_URL,
        data={
            "client_id": s.google_client_id,
            "client_secret": s.google_client_secret,
            "refresh_token": cred.refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=15,
    )
    if r.status_code != 200:
        raise GoogleError(
            "Google access expired or was revoked. Reconnect Google in Settings "
            "(in Testing mode Google access lasts 7 days)."
        )
    return r.json()["access_token"]


def gmail_send(
    cred: GoogleCredential, to: str, subject: str, body: str, html_body: str | None = None
) -> str:
    message = EmailMessage()
    message["To"], message["From"], message["Subject"] = to, cred.email, subject
    message.set_content(body)  # plain text: always readable
    if html_body:
        message.add_alternative(html_body, subtype="html")
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    token = _access_token(cred)  # a failure here is before the email, so it's safe to retry
    try:
        r = httpx.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {token}"},
            json={"raw": raw},
            timeout=20,
        )
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:  # Gmail never got the email
        raise GoogleError("Could not reach Gmail. Please try again.") from exc
    except httpx.HTTPError as exc:  # it went out, but the answer never came back
        raise GoogleUncertain("Gmail did not answer in time.") from exc
    if r.status_code not in (200, 201):
        raise GoogleError(f"Gmail refused the message ({r.status_code}).")
    return r.json()["id"]


def calendar_add_delivery(
    cred: GoogleCredential, title: str, day: date, details: str, event_id: str
) -> str:
    """All-day event. event_id is deterministic, so a retry never creates a duplicate."""
    r = httpx.post(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events",
        headers={"Authorization": f"Bearer {_access_token(cred)}"},
        json={
            "id": event_id,
            "summary": title,
            "description": details,
            "start": {"date": day.isoformat()},
            "end": {"date": (day + timedelta(days=1)).isoformat()},
        },
        timeout=15,
    )
    if r.status_code == 409:  # already created by an earlier attempt
        return event_id
    if r.status_code not in (200, 201):
        raise GoogleError(f"Calendar refused the event ({r.status_code}).")
    return r.json()["id"]


def now() -> datetime:
    return datetime.now(UTC)
