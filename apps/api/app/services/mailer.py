"""Outgoing email. Every message is stored first; its idempotency key means never twice."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import OutboundEmail, Restaurant
from app.services import email_html, google
from app.services.common import log


class MailError(Exception):
    pass


def _gmail_transport(db: Session, restaurant: Restaurant, email: OutboundEmail) -> str:
    cred = google.credential(db, restaurant.id)
    if cred is None:
        raise MailError("Google is not connected. Connect it in Settings to send emails.")
    try:
        page = email_html.render(email.subject, email.body, restaurant.name)
        return google.gmail_send(cred, email.to_address, email.subject, email.body, page)
    except google.GoogleError as exc:
        cred.last_error = str(exc)
        raise MailError(str(exc)) from exc
    except Exception as exc:  # network errors
        raise MailError("Could not reach Gmail. It will be retried.") from exc


# Tests replace this with a fake.
transport = _gmail_transport


def draft(
    db: Session,
    restaurant: Restaurant,
    key: str,
    kind: str,
    to: str,
    subject: str,
    body: str,
    order_id: str | None = None,
) -> OutboundEmail:
    existing = db.scalar(select(OutboundEmail).where(OutboundEmail.idempotency_key == key))
    if existing:
        return existing
    email = OutboundEmail(
        restaurant_id=restaurant.id,
        idempotency_key=key,
        kind=kind,
        to_address=to,
        subject=subject[:255],
        body=body,
        order_id=order_id,
    )
    db.add(email)
    db.flush()
    return email


def send(db: Session, restaurant: Restaurant, email: OutboundEmail) -> OutboundEmail:
    """Sends a stored email once. Raises MailError if it could not be sent."""
    if email.status == "sent":
        return email
    # Claim the email in the database before calling Gmail. On Postgres a second sender waits
    # for the first one's transaction, then sees the email is no longer a draft and stops.
    db.flush()  # keep any edits made just before sending
    claimed = db.execute(
        update(OutboundEmail)
        .where(OutboundEmail.id == email.id, OutboundEmail.status.in_(("draft", "failed")))
        .values(status="sending")
        .execution_options(synchronize_session=False)
    ).rowcount
    db.refresh(email)
    if not claimed:
        if email.status == "sent":
            return email
        raise MailError("This email is already being sent.")
    try:
        email.provider_id = transport(db, restaurant, email)
    except MailError as exc:
        email.status, email.error = "failed", str(exc)
        log(
            db,
            restaurant.id,
            "system",
            "email_failed",
            f"Could not send '{email.subject}': {exc}",
            status="failed",
            email_id=email.id,
        )
        raise
    email.status, email.error, email.sent_at = "sent", None, google.now()
    return email
