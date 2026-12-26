"""Approval links, policies, permissions, the agent, activity, emails and the dashboard."""

from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api import serialize as S
from app.api.routes.orders import DecisionBody, decide
from app.core.auth import Current, current, manager
from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import read_approval_link
from app.models import (
    ActivityLog,
    AgentAction,
    AgentConversation,
    AgentRun,
    ApprovalGrant,
    ApprovalLink,
    CreditRequest,
    Invoice,
    Item,
    OutboundEmail,
    PurchaseOrder,
    StockCount,
    Supplier,
)
from app.services import agent, mailer, report, runs
from app.services.common import local_today, log
from app.services.google import credential, now

router = APIRouter()


# ----- approval links from the morning email (preview never approves) -----
def _link(db: Session, token: str) -> ApprovalLink:
    link = db.get(ApprovalLink, read_approval_link(token))
    if link is None:
        raise AppError(404, "link_invalid", "This approval link is not valid.")
    return link


@router.get("/approval-links/{token}", tags=["approvals"])
def preview_link(token: str, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    link = _link(db, token)
    order = db.get(PurchaseOrder, link.order_id)
    if order.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "link_invalid", "This approval link is not valid.")
    return {
        "order": S.order(db, order, full=True),
        "used": link.used_at is not None,
        "expires_at": link.expires_at,
    }


@router.post("/approval-links/{token}/confirm", tags=["approvals"])
def confirm_link(
    token: str, body: DecisionBody, ctx: Current = Depends(manager), db: Session = Depends(get_db)
):
    link = _link(db, token)
    if link.used_at is not None:
        raise AppError(409, "link_used", "This link was already used.")
    order = db.get(PurchaseOrder, link.order_id)
    if order.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "link_invalid", "This approval link is not valid.")
    link.used_at = now()
    return decide(db, ctx, order, body)


# ----- spending rules and standing permissions -----
class Policies(BaseModel):
    single_order_limit: Decimal = Field(gt=0, le=10_000_000)
    daily_spend_limit: Decimal = Field(gt=0, le=10_000_000)
    max_price_rise_pct: Decimal = Field(ge=0, le=100)
    auto_send_enabled: bool
    holiday_uplift_pct: Decimal = Field(ge=-50, le=200)
    rain_uplift_pct: Decimal = Field(ge=-50, le=200)
    target_food_cost_pct: Decimal = Field(default=Decimal(35), gt=0, le=100)
    cash_budget: Decimal | None = Field(default=None, ge=0, le=10_000_000)


def _policies(r) -> dict:
    return {
        k: (S.f(getattr(r, k)) if k != "auto_send_enabled" else r.auto_send_enabled)
        for k in Policies.model_fields
    }


@router.get("/policies", tags=["rules"])
def get_policies(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    suppliers = db.scalars(select(Supplier).where(Supplier.restaurant_id == ctx.restaurant.id))
    return _policies(ctx.restaurant) | {
        "suppliers": [{"id": s.id, "name": s.name, "approved": s.approved} for s in suppliers]
    }


@router.put("/policies", tags=["rules"])
def put_policies(body: Policies, ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    r = ctx.restaurant
    before = _policies(r)
    for key, value in body.model_dump().items():
        setattr(r, key, value)
    changed = [k.replace("_", " ") for k, v in _policies(r).items() if before[k] != v]
    if changed:
        log(db, r.id, "manager", "rules_changed", f"{ctx.user.name} changed: {', '.join(changed)}.")
    db.commit()
    return _policies(r)


class SupplierApproval(BaseModel):
    approved: bool


@router.put("/suppliers/{supplier_id}/approved", tags=["rules"])
def approve_supplier(
    supplier_id: str,
    body: SupplierApproval,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    s = db.get(Supplier, supplier_id)
    if not s or s.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Supplier not found.")
    s.approved = body.approved
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "rules_changed",
        f"{s.name} {'added to' if body.approved else 'removed from'} the approved suppliers.",
    )
    db.commit()
    return {"approved": s.approved}


@router.get("/grants", tags=["rules"])
def grants(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ApprovalGrant)
        .where(ApprovalGrant.restaurant_id == ctx.restaurant.id)
        .order_by(ApprovalGrant.created_at.desc())
        .limit(50)
    )
    at = now()
    out = []
    for g in rows:
        expired = g.expires_at is not None and g.expires_at.replace(tzinfo=at.tzinfo) <= at
        active = g.revoked_at is None and not expired and not (g.mode == "once" and g.used_at)
        out.append(
            {
                "id": g.id,
                "mode": g.mode,
                "active": active,
                "granted_by": g.granted_by,
                "created_at": g.created_at,
                "expires_at": g.expires_at,
                "used_at": g.used_at,
                "max_amount": S.f(g.max_amount),
                "supplier": db.get(Supplier, g.supplier_id).name if g.supplier_id else None,
                "order_number": db.get(PurchaseOrder, g.order_id).number if g.order_id else None,
            }
        )
    return {"grants": out}


@router.delete("/grants/{grant_id}", tags=["rules"])
def revoke(grant_id: str, ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    g = db.get(ApprovalGrant, grant_id)
    if not g or g.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Permission not found.")
    g.revoked_at = now()
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "permission_revoked",
        f"{ctx.user.name} revoked a '{g.mode}' permission.",
    )
    db.commit()
    return {"ok": True}


# ----- the agent -----
class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    page: str | None = Field(default=None, max_length=200)  # the screen the person is on


def _run(r: AgentRun) -> dict:
    return {
        "id": r.id,
        "trigger": r.trigger,
        "status": r.status,
        "input": r.input_text,
        "reply": r.reply_text,
        "steps": r.steps,
        "input_tokens": r.input_tokens,
        "output_tokens": r.output_tokens,
        "duration_ms": r.duration_ms,
        "created_at": r.created_at,
        "error": r.error,
    }


def _conversation(db: Session, ctx: Current, conversation_id: str | None, first: str):
    if conversation_id:
        conv = db.get(AgentConversation, conversation_id)
        if not conv or conv.user_id != ctx.user.id:
            raise AppError(404, "not_found", "Conversation not found.")
        return conv
    title = " ".join(first.split())[:80]
    conv = AgentConversation(restaurant_id=ctx.restaurant.id, user_id=ctx.user.id, title=title)
    db.add(conv)
    db.flush()
    return conv


def _history(db: Session, conv) -> list[dict]:
    """The last few turns of this conversation, with what happened to proposed actions."""
    runs = list(
        db.scalars(
            select(AgentRun)
            .where(AgentRun.conversation_id == conv.id)
            .order_by(AgentRun.created_at.desc())
            .limit(6)
        )
    )[::-1]
    out = []
    for r in runs:
        out.append({"role": "user", "text": r.input_text or ""})
        acts = db.scalars(select(AgentAction).where(AgentAction.run_id == r.id))
        note = "".join(f"\n[Proposed: {a.title} - {a.status}]" for a in acts)
        out.append({"role": "agent", "text": (r.reply_text or "") + note})
    return out


PAGES = {
    "/": "Today (what needs a decision)",
    "/plan": "Purchasing plan",
    "/orders": "Orders list",
    "/suppliers": "Suppliers and prices",
    "/invoices": "Invoices list",
    "/stock": "Stock & counts",
    "/sales": "Sales import and recipes",
    "/margins": "Dish margins",
    "/report": "Weekly report",
    "/activity": "Activity",
    "/settings": "Rules & settings",
}


def _page(db: Session, ctx: Current, path: str | None) -> str:
    """Describe the screen in words, with the record it shows, so "approve this" works."""
    if not path:
        return ""
    parts = path.split("?")[0].rstrip("/").split("/")
    if len(parts) == 3 and parts[1] == "orders":
        o = db.get(PurchaseOrder, parts[2])
        if o and o.restaurant_id == ctx.restaurant.id:
            sup = db.get(Supplier, o.supplier_id).name
            return f"order #{o.number} to {sup} ({o.status.replace('_', ' ')})"
    if len(parts) == 3 and parts[1] == "invoices":
        inv = db.get(Invoice, parts[2])
        if inv and inv.restaurant_id == ctx.restaurant.id:
            return f"invoice {inv.invoice_number} ({inv.status})"
    return PAGES.get("/" + (parts[1] if len(parts) > 1 else ""), "the app")


def _turn(db: Session, ctx: Current, body: ChatBody, on_step=None) -> dict:
    from app.services.actions import describe

    conv = _conversation(db, ctx, body.conversation_id, body.message)
    history = _history(db, conv)
    run, actions = agent.chat(
        db,
        ctx.restaurant,
        ctx.user.email,
        body.message,
        role=ctx.user.role,
        history=history,
        user_name=ctx.user.name,
        conversation_id=conv.id,
        on_step=on_step,
        page=_page(db, ctx, body.page),
    )
    conv = db.merge(conv)
    if not body.conversation_id and run.status == "ok":  # first answer: give the chat a title
        conv.title = agent.title_for(body.message, run.reply_text or "")
    conv.updated_at = now()
    db.commit()
    return _run(run) | {
        "actions": [describe(a) for a in actions],
        "changed": False,  # every change now goes through a Confirm card
        "conversation_id": conv.id,
        "title": conv.title,
    }


@router.post("/agent/chat", tags=["agent"])
def chat(body: ChatBody, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    return _turn(db, ctx, body)


@router.post("/agent/chat/stream", tags=["agent"])
def chat_stream(body: ChatBody, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    """Same as /agent/chat, but sends progress as it happens: one JSON object per line."""
    import json
    import queue
    import threading

    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import StreamingResponse

    if body.conversation_id:  # fail fast, before the stream starts
        _conversation(db, ctx, body.conversation_id, body.message)
    events: queue.Queue = queue.Queue()

    def work():
        try:
            events.put({"type": "done", "result": _turn(db, ctx, body, events.put)})
        except AppError as exc:
            events.put({"type": "error", "message": exc.message})
        except Exception:  # noqa: BLE001 - report, never hang the stream
            db.rollback()
            events.put({"type": "error", "message": "Something went wrong. Nothing was changed."})
        finally:
            events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def lines():
        while (event := events.get()) is not None:
            yield json.dumps(jsonable_encoder(event)) + "\n"

    return StreamingResponse(
        lines(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/agent/conversations", tags=["agent"])
def conversations(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(AgentConversation)
        .where(AgentConversation.user_id == ctx.user.id)
        .order_by(AgentConversation.updated_at.desc())
        .limit(50)
    )
    return {
        "conversations": [{"id": c.id, "title": c.title, "updated_at": c.updated_at} for c in rows]
    }


@router.get("/agent/conversations/{conversation_id}", tags=["agent"])
def conversation(
    conversation_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)
):
    from app.services.actions import describe

    conv = _conversation(db, ctx, conversation_id, "")
    runs = db.scalars(
        select(AgentRun).where(AgentRun.conversation_id == conv.id).order_by(AgentRun.created_at)
    )
    messages = []
    for r in runs:
        acts = db.scalars(
            select(AgentAction).where(AgentAction.run_id == r.id).order_by(AgentAction.created_at)
        )
        messages.append({"role": "user", "text": r.input_text or "", "created_at": r.created_at})
        messages.append(
            {
                "role": "agent",
                "text": r.reply_text or "",
                "run": _run(r),
                "actions": [describe(a) for a in acts],
                "created_at": r.created_at,
            }
        )
    return {"id": conv.id, "title": conv.title, "messages": messages}


@router.delete("/agent/conversations/{conversation_id}", tags=["agent"])
def delete_conversation(
    conversation_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)
):
    conv = _conversation(db, ctx, conversation_id, "")
    for r in db.scalars(select(AgentRun).where(AgentRun.conversation_id == conv.id)):
        r.conversation_id = None  # keep the run in the audit trail
    db.delete(conv)
    db.commit()
    return {"ok": True}


@router.post("/agent/actions/{action_id}/confirm", tags=["agent"])
def confirm_action(action_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    """A person confirms an action the agent proposed. Runs the same checks as the screens."""
    from app.api import agent_actions
    from app.services.actions import describe

    action = db.get(AgentAction, action_id)
    if action is None:
        raise AppError(404, "not_found", "Action not found.")
    return describe(agent_actions.confirm(db, ctx, action))


@router.post("/agent/actions/{action_id}/cancel", tags=["agent"])
def cancel_action(action_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    from app.api import agent_actions
    from app.services.actions import describe

    action = db.get(AgentAction, action_id)
    if action is None:
        raise AppError(404, "not_found", "Action not found.")
    return describe(agent_actions.cancel(db, ctx, action))


@router.get("/agent/runs", tags=["agent"])
def list_runs(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    q = select(AgentRun).where(AgentRun.restaurant_id == ctx.restaurant.id)
    if ctx.user.role != "manager":  # staff: scheduled runs and their own chats only
        own = select(AgentConversation.id).where(AgentConversation.user_id == ctx.user.id)
        q = q.where((AgentRun.trigger != "chat") | AgentRun.conversation_id.in_(own))
    rows = db.scalars(q.order_by(AgentRun.created_at.desc()).limit(200))
    return {
        "runs": [_run(r) for r in rows],
        "tokens_24h": agent.tokens_used_today(db, ctx.restaurant.id),
    }


@router.post("/agent/run-morning", tags=["agent"])
def run_morning_now(ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    """Run the 07:00 planning now (for demos). A manual run gets its own key."""
    key = f"morning:{ctx.restaurant.id}:manual:{now().strftime('%Y%m%d%H%M%S')}"
    return _run(runs.morning_run(db, ctx.restaurant, force_key=key))


@router.post("/agent/run-followup", tags=["agent"])
def run_followup_now(ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    key = f"followup:{ctx.restaurant.id}:manual:{now().strftime('%Y%m%d%H%M%S')}"
    return _run(runs.followup_run(db, ctx.restaurant, force_key=key))


@router.get("/activity", tags=["agent"])
def activity(limit: int = 60, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ActivityLog)
        .where(ActivityLog.restaurant_id == ctx.restaurant.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(max(1, min(limit, 200)))
    )
    return {
        "activity": [
            {
                "id": a.id,
                "actor": a.actor,
                "action": a.action,
                "summary": a.summary,
                "status": a.status,
                "run_id": a.run_id,
                "created_at": a.created_at,
                "details": a.details,
            }
            for a in rows
        ]
    }


# ----- emails (reminders wait for approval) -----
@router.get("/emails", tags=["emails"])
def emails(ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(OutboundEmail)
        .where(OutboundEmail.restaurant_id == ctx.restaurant.id)
        .order_by(OutboundEmail.created_at.desc())
        .limit(200)
    )
    return {"emails": [S.email(e) for e in rows]}


SENDABLE = ("reminder", "shortage")  # drafts the agent writes that a manager approves


@router.get("/emails/{email_id}/html", tags=["emails"])
def email_html_view(email_id: str, ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    """The email as the recipient sees it (the same template the mailer sends)."""
    from app.services import email_html

    e = db.get(OutboundEmail, email_id)
    if not e or e.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Email not found.")
    return {"html": email_html.render(e.subject, e.body, ctx.restaurant.name)}


@router.post("/emails/{email_id}/send", tags=["emails"])
def approve_email(email_id: str, ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    e = db.get(OutboundEmail, email_id)
    if not e or e.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Email not found.")
    if e.kind not in SENDABLE:
        raise AppError(409, "not_allowed", "Only reminders and shortage notes are approved here.")
    if e.status == "sent":
        raise AppError(409, "already_sent", "This email was already sent.")
    try:
        mailer.send(db, ctx.restaurant, e)
    except mailer.MailError as exc:
        db.commit()
        raise AppError(502, "send_failed", str(exc)) from exc
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "reminder_sent",
        f"{ctx.user.name} approved sending: {e.subject}.",
    )
    db.commit()
    return S.email(e)


class EmailCheck(BaseModel):
    was_sent: bool


@router.post("/emails/{email_id}/resolve", tags=["emails"])
def resolve_email(
    email_id: str, body: EmailCheck, ctx: Current = Depends(manager), db: Session = Depends(get_db)
):
    """After an interrupted send, the manager says whether it's in Gmail's Sent folder."""
    e = db.get(OutboundEmail, email_id)
    if not e or e.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Email not found.")
    try:
        mailer.resolve(db, e, body.was_sent, ctx.user.email)
    except mailer.MailError as exc:
        raise AppError(409, "not_waiting", str(exc)) from exc
    db.commit()
    return S.email(e)


# ----- Today screen -----
@router.get("/dashboard", tags=["dashboard"])
def dashboard(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rid = ctx.restaurant.id
    today = local_today(ctx.restaurant)
    held = list(
        db.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.restaurant_id == rid,
                PurchaseOrder.status.in_(("awaiting_approval", "approved")),
            )
        )
    )
    disputes = list(
        db.scalars(
            select(Invoice).where(
                Invoice.restaurant_id == rid, Invoice.status.in_(("disputed", "review"))
            )
        )
    )
    credits = {
        c.invoice_id: c
        for c in db.scalars(select(CreditRequest).join(Invoice).where(Invoice.restaurant_id == rid))
    }
    gaps = list(
        db.scalars(
            select(StockCount)
            .join(Item)
            .where(Item.restaurant_id == rid, StockCount.status == "open")
        )
    )
    reminders = list(
        db.scalars(
            select(OutboundEmail).where(
                OutboundEmail.restaurant_id == rid,
                OutboundEmail.kind.in_(SENDABLE),
                OutboundEmail.status == "draft",
            )
        )
    )
    to_receive = list(
        db.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.restaurant_id == rid,
                PurchaseOrder.status == "sent",
                PurchaseOrder.expected_delivery <= today + timedelta(days=1),
            )
        )
    )
    items = list(db.scalars(select(Item).where(Item.restaurant_id == rid)))
    checked = set(db.scalars(select(Invoice.order_id).where(Invoice.restaurant_id == rid)))
    to_check = [
        o
        for o in db.scalars(
            select(PurchaseOrder).where(
                PurchaseOrder.restaurant_id == rid,
                PurchaseOrder.status.in_(("partly_received", "received")),
            )
        )
        if o.id not in checked
    ]
    disputed_open = sum(
        (Decimal(c.amount) for c in credits.values() if c.status in ("draft", "sent")), Decimal(0)
    )
    recovered = sum(
        (Decimal(c.amount) for c in credits.values() if c.status == "credited"), Decimal(0)
    )
    gap_value = sum((abs(Decimal(g.gap_value)) for g in gaps), Decimal(0))
    sent_today = (
        db.scalar(
            select(func.count())
            .select_from(PurchaseOrder)
            .where(
                PurchaseOrder.restaurant_id == rid,
                PurchaseOrder.sent_at.is_not(None),  # sent today, even if delivered since
                PurchaseOrder.order_date == today,
            )
        )
        or 0
    )
    last_runs = list(
        db.scalars(
            select(AgentRun)
            .where(AgentRun.restaurant_id == rid, AgentRun.trigger != "chat")
            .order_by(AgentRun.created_at.desc())
            .limit(3)
        )
    )
    decisions = (
        [
            {
                "kind": "order",
                "id": o.id,
                "title": f"Order #{o.number}: {db.get(Supplier, o.supplier_id).name}",
                "amount": S.f(o.total),
                "detail": " ".join((o.policy_result or {}).get("reasons", []))
                or o.last_error
                or "Needs approval.",
            }
            for o in held
        ]
        + [
            {
                "kind": "invoice",
                "id": i.id,
                "title": f"Invoice {i.invoice_number}: {db.get(Supplier, i.supplier_id).name}",
                "amount": S.f(i.disputed_total),
                "detail": "Credit request ready to approve."
                if credits.get(i.id) and credits[i.id].status == "draft"
                else "Needs review.",
            }
            for i in disputes
            if not credits.get(i.id) or credits[i.id].status == "draft"
        ]
        + [
            {
                "kind": "gap",
                "id": g.id,
                "title": f"Stock gap: {db.get(Item, g.item_id).name}",
                "amount": abs(S.f(g.gap_value)),
                "detail": f"{abs(S.f(g.gap_quantity))} {db.get(Item, g.item_id).unit} "
                "below expected.",
            }
            for g in gaps
        ]
        + [
            {
                "kind": "order",
                "id": o.id,
                "title": f"Check the invoice: order #{o.number}, "
                f"{db.get(Supplier, o.supplier_id).name}",
                "amount": None,
                "detail": "Delivered. Upload the invoice photo to compare it with the order "
                "and what arrived.",
            }
            for o in to_check
        ]
        + [
            {
                "kind": "shortage" if e.kind == "shortage" else "reminder",
                "id": e.order_id if e.kind == "shortage" else e.id,
                "title": e.subject,
                "amount": None,
                "detail": "Short-delivery note to the supplier, ready to send."
                if e.kind == "shortage"
                else "Reminder to the supplier, ready to send.",
            }
            for e in reminders
        ]
    )
    decisions.sort(key=lambda d: -(d["amount"] or 0))
    cred = credential(db, rid)
    return {
        "date": today,
        "restaurant": ctx.restaurant.name,
        "money": {
            "disputed_open": S.f(disputed_open),
            "recovered": S.f(recovered),
            "stock_gaps": S.f(gap_value),
        },
        "counts": {
            "orders_sent_today": sent_today,
            "decisions": len(decisions),
            "low_stock": sum(1 for i in items if i.on_hand <= i.safety_stock),
            "deliveries_due": len(to_receive),
        },
        "decisions": decisions,
        "deliveries_due": [S.order(db, o) for o in to_receive],
        "low_stock": [
            {
                "id": i.id,
                "name": i.name,
                "on_hand": S.f(i.on_hand),
                "unit": i.unit,
                "safety_stock": S.f(i.safety_stock),
            }
            for i in items
            if i.on_hand <= i.safety_stock
        ],
        "runs": [_run(r) for r in last_runs],
        "google": {
            "connected": cred is not None,
            "email": cred.email if cred else None,
            "last_error": cred.last_error if cred else None,
        },
    }


# ----- weekly owner report -----
@router.get("/reports/weekly", tags=["report"])
def weekly_report(ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    r = report.build(db, ctx.restaurant)
    return r | {"text": report.to_text(r)}


@router.post("/reports/weekly/send", tags=["report"])
def send_weekly_report(ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    """Email the report now (it's also sent automatically every Monday at 07:00)."""
    key = f"weekly:{ctx.restaurant.id}:manual:{now().strftime('%Y%m%d%H%M%S')}"
    try:
        r = report.send(db, ctx.restaurant, key)
    except mailer.MailError as exc:
        db.commit()
        raise AppError(502, "send_failed", str(exc)) from exc
    db.commit()
    return r
