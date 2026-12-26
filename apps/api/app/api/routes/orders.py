from decimal import Decimal

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import serialize as S
from app.core.auth import Current, current, manager
from app.core.db import get_db
from app.core.errors import AppError
from app.models import CreditRequest, Invoice, OutboundEmail, PurchaseOrder, Supplier
from app.services import invoices, mailer, orders, policy, stockout
from app.services.common import log, money

router = APIRouter(tags=["orders and invoices"])


def _order(db: Session, ctx: Current, order_id: str) -> PurchaseOrder:
    o = db.get(PurchaseOrder, order_id)
    if not o or o.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Order not found.")
    return o


@router.get("/orders")
def list_orders(status: str = "", ctx: Current = Depends(current), db: Session = Depends(get_db)):
    q = select(PurchaseOrder).where(PurchaseOrder.restaurant_id == ctx.restaurant.id)
    if status:
        q = q.where(PurchaseOrder.status.in_(status.split(",")))
    rows = db.scalars(q.order_by(PurchaseOrder.number.desc()).limit(100))
    return {"orders": [S.order(db, o) for o in rows]}


@router.get("/orders/{order_id}")
def get_order(order_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    return S.order(db, _order(db, ctx, order_id), full=True)


class DecisionBody(BaseModel):
    mode: str  # once | task | window | always | deny
    hours: int | None = Field(default=None, ge=1, le=72)
    max_amount: Decimal | None = Field(default=None, gt=0)
    note: str | None = None
    # The version the person looked at. If the order changed since, nothing is decided.
    expected_version: int | None = None


def decide(db: Session, ctx: Current, order: PurchaseOrder, body: DecisionBody) -> dict:
    if body.mode not in ("once", "task", "window", "always", "deny"):
        raise AppError(422, "bad_mode", "Unknown permission mode.")
    if order.status not in ("awaiting_approval", "approved", "draft"):
        raise AppError(409, "already_decided", f"Order #{order.number} is already {order.status}.")
    if body.expected_version is not None and body.expected_version != order.version:
        raise AppError(
            409,
            "order_changed",
            f"Order #{order.number} changed since you looked at it. The total is now "
            f"ETB {money(order.total):,}. Please review it again.",
        )
    others = policy.covered_by(db, ctx.restaurant, order, body.mode, body.max_amount)
    g = policy.grant(
        db, ctx.restaurant, order, body.mode, ctx.user.email, body.hours, body.max_amount, body.note
    )
    labels = {
        "once": "allowed once",
        "task": "allowed for this task",
        "window": f"allowed for {body.hours or 8} hours for this supplier",
        "always": f"made a standing rule (this supplier, up to ETB {money(g.max_amount or 0):,})",
        "deny": "denied",
    }
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "permission_given",
        f"{ctx.user.name} {labels[body.mode]}: order #{order.number}.",
        grant_id=g.id,
        mode=body.mode,
    )
    if body.mode == "deny":
        order.status = "rejected"
        db.commit()
        return {"order": S.order(db, order), "sent": []}
    targets = [order, *others]  # exactly the orders the person was shown
    sent = []
    for o in targets:
        decision = orders.try_send(db, ctx.restaurant, o, "manager")
        if o.status == "sent":
            sent.append(o.number)
        elif o is order and not decision.allowed:
            raise AppError(409, "still_held", decision.detail)
    db.commit()
    return {"order": S.order(db, order, full=True), "sent": sent}


@router.post("/orders/{order_id}/decision")
def order_decision(
    order_id: str,
    body: DecisionBody,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    return decide(db, ctx, _order(db, ctx, order_id), body)


@router.get("/orders/{order_id}/decision-preview")
def decision_preview(
    order_id: str,
    mode: str,
    max_amount: Decimal | None = None,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    """Which other held orders a broad permission would also send (shown before Confirm)."""
    order = _order(db, ctx, order_id)
    others = policy.covered_by(db, ctx.restaurant, order, mode, max_amount)
    return {
        "also": [
            {
                "number": o.number,
                "supplier": db.get(Supplier, o.supplier_id).name,
                "total": S.f(o.total),
            }
            for o in others
        ],
        "total": S.f(order.total + sum((o.total for o in others), 0)),
    }


@router.post("/orders/{order_id}/retry-send")
def retry_send(order_id: str, ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    order = _order(db, ctx, order_id)
    decision = orders.try_send(db, ctx.restaurant, order, "manager")
    db.commit()
    return {"order": S.order(db, order, full=True), "detail": decision.detail}


class LineEdit(BaseModel):
    line_id: str
    quantity: Decimal = Field(ge=0, le=100000)


@router.patch("/orders/{order_id}/lines")
def edit_line(
    order_id: str, body: LineEdit, ctx: Current = Depends(manager), db: Session = Depends(get_db)
):
    order = orders.edit_line(
        db, ctx.restaurant, _order(db, ctx, order_id), body.line_id, body.quantity, ctx.user.email
    )
    db.commit()
    return S.order(db, order, full=True)


class SupplierUpdate(BaseModel):
    message: str = Field(min_length=5, max_length=2000)


@router.post("/orders/{order_id}/supplier-update")
def supplier_update(
    order_id: str,
    body: SupplierUpdate,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    """A supplier reply (simulated in the demo; a real inbox needs a restricted Gmail scope)."""
    order = _order(db, ctx, order_id)
    result = stockout.handle_update(db, ctx.restaurant, order, body.message, ctx.user.email)
    return {"update": result, "order": S.order(db, order, full=True)}


class ReceiptBody(BaseModel):
    lines: dict[str, Decimal]  # line_id -> received quantity
    note: str | None = None


@router.post("/orders/{order_id}/receipt")
def receive(
    order_id: str, body: ReceiptBody, ctx: Current = Depends(current), db: Session = Depends(get_db)
):
    order = _order(db, ctx, order_id)
    orders.record_receipt(db, ctx.restaurant, order, body.lines, ctx.user.email, body.note)
    db.commit()
    return S.order(db, order, full=True)


@router.post("/orders/{order_id}/invoice")
async def upload_invoice(
    order_id: str,
    file: UploadFile = File(...),
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    order = _order(db, ctx, order_id)
    image = await file.read(invoices.MAX_IMAGE_BYTES + 1)  # enough to know it's too large
    invoice, duplicate = invoices.check_invoice(
        db, ctx.restaurant, order, image, file.content_type or "", ctx.user.email
    )
    db.commit()
    return {"duplicate": duplicate, "invoice": S.invoice(db, invoice, full=True)}


def _invoice(db: Session, ctx: Current, invoice_id: str) -> Invoice:
    i = db.get(Invoice, invoice_id)
    if not i or i.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Invoice not found.")
    return i


@router.get("/invoices")
def list_invoices(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Invoice)
        .where(Invoice.restaurant_id == ctx.restaurant.id)
        .order_by(Invoice.created_at.desc())
        .limit(50)
    )
    return {"invoices": [S.invoice(db, i) for i in rows]}


@router.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    return S.invoice(db, _invoice(db, ctx, invoice_id), full=True)


@router.get("/invoices/{invoice_id}/image")
def invoice_image(invoice_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    i = _invoice(db, ctx, invoice_id)
    if not i.image:
        raise AppError(404, "not_found", "No image.")
    return Response(
        i.image,
        media_type=i.image_mime or "image/png",
        headers={"Cache-Control": "private, max-age=3600"},
    )


class CreditEdit(BaseModel):
    subject: str = Field(min_length=3, max_length=255)
    body: str = Field(min_length=10, max_length=8000)


def _credit(db: Session, invoice: Invoice) -> CreditRequest:
    c = db.scalar(select(CreditRequest).where(CreditRequest.invoice_id == invoice.id))
    if not c:
        raise AppError(404, "not_found", "No credit request for this invoice.")
    return c


@router.patch("/invoices/{invoice_id}/credit")
def edit_credit(
    invoice_id: str,
    body: CreditEdit,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    c = _credit(db, _invoice(db, ctx, invoice_id))
    if c.status != "draft":
        raise AppError(409, "already_sent", "This credit request was already sent.")
    c.subject, c.body = body.subject, body.body
    db.commit()
    return {"ok": True}


@router.post("/invoices/{invoice_id}/credit/send")
def send_credit(invoice_id: str, ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    """The manager approves the credit request; it's emailed once (a second click is refused)."""
    invoice = _invoice(db, ctx, invoice_id)
    c = _credit(db, invoice)
    if c.status != "draft":
        raise AppError(409, "already_sent", "This credit request was already approved and sent.")
    supplier = db.get(Supplier, invoice.supplier_id)
    email = mailer.draft(
        db, ctx.restaurant, f"credit:{c.id}", "credit_request", supplier.email, c.subject, c.body
    )
    if email.status in (
        "draft",
        "failed",
    ):  # a retry after a failed send uses the text approved now
        email.subject, email.body, email.to_address = c.subject, c.body, supplier.email
    try:
        mailer.send(db, ctx.restaurant, email)
    except mailer.MailError as exc:
        db.commit()
        raise AppError(502, "send_failed", str(exc)) from exc
    c.status, c.sent_at, c.gmail_message_id = "sent", email.sent_at, email.provider_id
    _retire_shortage_note(db, ctx, invoice)
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "credit_requested",
        f"{ctx.user.name} approved the credit request for ETB {money(c.amount):,} "
        f"(invoice {invoice.invoice_number}); emailed to {supplier.name}. Counted as disputed "
        "until the supplier issues the credit.",
        invoice_id=invoice.id,
    )
    db.commit()
    return S.invoice(db, invoice, full=True)


def _retire_shortage_note(db: Session, ctx: Current, invoice: Invoice) -> None:
    """The credit asks for money back for goods billed but not delivered. A short-delivery
    note asking for the same goods would claim them twice, so it is withdrawn."""
    covers = any(
        "billed but not delivered" in p for f in (invoice.findings or []) for p in f["problems"]
    )
    if not covers or not invoice.order_id:
        return
    note = db.scalar(
        select(OutboundEmail).where(
            OutboundEmail.order_id == invoice.order_id,
            OutboundEmail.kind == "shortage",
            OutboundEmail.status.in_(("draft", "failed")),
        )
    )
    if note:
        note.status = "withdrawn"
        note.error = f"Covered by the credit request for invoice {invoice.invoice_number}."
        log(
            db,
            ctx.restaurant.id,
            "agent",
            "shortage_note_withdrawn",
            f"The short-delivery note for this order was withdrawn: the credit request for "
            f"invoice {invoice.invoice_number} already covers the missing goods.",
            invoice_id=invoice.id,
        )


@router.post("/invoices/{invoice_id}/credit/received")
def credit_received(
    invoice_id: str, ctx: Current = Depends(manager), db: Session = Depends(get_db)
):
    invoice = _invoice(db, ctx, invoice_id)
    c = _credit(db, invoice)
    if c.status != "sent":
        raise AppError(409, "not_sent", "Send the credit request first.")
    c.status = "credited"
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "credit_received",
        f"Supplier issued the credit: ETB {money(c.amount):,} recovered.",
        invoice_id=invoice.id,
    )
    db.commit()
    return S.invoice(db, invoice, full=True)
