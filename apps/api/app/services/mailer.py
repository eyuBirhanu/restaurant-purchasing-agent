"""Outgoing email. Every message is stored first, and claimed in the database before Gmail is
called. Gmail has no "send only once" key, so if a send is interrupted we can't know whether it
went out. Such an email stays "sending" and is never retried by itself: a person checks the Sent
folder and decides (resolve)."""

from datetime import UTC, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import OutboundEmail, Restaurant
from app.services import email_html, google
from app.services.common import log


class MailError(Exception):
    pass


class MailBusy(MailError):
    """Another request is sending this email, or an earlier send was interrupted."""


class MailUncertain(MailError):
    """Gmail may or may not have accepted it."""


CHECK_SENT = (
    "Check the Sent folder in Gmail, then choose what happened in Activity → Emails. "
    "It won't be sent again by itself."
)
RESOLVE_AFTER = timedelta(minutes=2)  # longer than any send can take


def _gmail_transport(db: Session, restaurant: Restaurant, email: OutboundEmail) -> str:
    cred = google.credential(db, restaurant.id)
    if cred is None:
        raise MailError("Google is not connected. Connect it in Settings to send emails.")
    try:
        page = email_html.render(email.subject, email.body, restaurant.name)
        return google.gmail_send(cred, email.to_address, email.subject, email.body, page)
    except google.GoogleUncertain as exc:
        raise MailUncertain(f"This email may have been sent. {CHECK_SENT}") from exc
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
    # Claim the email and COMMIT before calling Gmail. A second sender sees it's taken, and if
    # the server stops mid-send the claim survives, so a retry can't send it a second time.
    db.flush()  # keep any edits made just before sending
    claimed = db.execute(
        update(OutboundEmail)
        .where(OutboundEmail.id == email.id, OutboundEmail.status.in_(("draft", "failed")))
        .values(status="sending", error=None)
        .execution_options(synchronize_session=False)
    ).rowcount
    if claimed:
        db.commit()
    db.refresh(email)
    if not claimed:
        if email.status == "sent":
            return email
        raise MailBusy(f"This email is being sent, or sending was interrupted. {CHECK_SENT}")
    try:
        email.provider_id = transport(db, restaurant, email)
    except MailError as exc:
        if not isinstance(exc, MailUncertain):  # an uncertain one stays "sending"
            email.status = "failed"
        email.error = str(exc)
        log(
            db,
            restaurant.id,
            "system",
            "email_failed",
            f"Could not send '{email.subject}': {exc}",
            status="failed",
            email_id=email.id,
        )
        db.commit()
        raise
    email.status, email.error, email.sent_at = "sent", None, google.now()
    db.commit()  # saved before anything else can fail
    return email


def resolve(db: Session, email: OutboundEmail, was_sent: bool, by: str) -> OutboundEmail:
    """A person checked Gmail's Sent folder after an interrupted send."""
    changed = email.updated_at
    if changed.tzinfo is None:
        changed = changed.replace(tzinfo=UTC)
    if email.status != "sending":
        raise MailError("This email isn't waiting for a check.")
    if not email.error and google.now() - changed < RESOLVE_AFTER:
        raise MailError("This email is still being sent. Try again in 2 minutes.")
    if was_sent:
        email.status, email.error, email.sent_at = "sent", None, google.now()
    else:
        email.status, email.error = "failed", "It was not sent. You can send it again."
    log(
        db,
        email.restaurant_id,
        "manager",
        "email_checked",
        f"Checked '{email.subject}' in Gmail: "
        + ("it was sent." if was_sent else "it was not sent."),
        email_id=email.id,
        by=by,
    )
    return email
