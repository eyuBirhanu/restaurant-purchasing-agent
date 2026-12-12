"""Turn database rows into JSON for the web app. Money and quantities as numbers."""

from sqlalchemy.orm import Session

from app.models import (
    CreditRequest,
    GoodsReceipt,
    Invoice,
    Item,
    OutboundEmail,
    PurchaseOrder,
    StockCount,
    Supplier,
)


def f(value) -> float | None:
    return None if value is None else float(value)


def order(db: Session, o: PurchaseOrder, full: bool = False) -> dict:
    supplier = db.get(Supplier, o.supplier_id)
    data = {
        "id": o.id,
        "number": o.number,
        "status": o.status,
        "total": f(o.total),
        "supplier": {"id": supplier.id, "name": supplier.name, "email": supplier.email},
        "order_date": o.order_date,
        "expected_delivery": o.expected_delivery,
        "sent_at": o.sent_at,
        "reason": o.reason,
        "policy": o.policy_result or {},
        "version": o.version,
        "last_error": o.last_error,
        "run_key": o.run_key,
        "created_at": o.created_at,
        "line_count": len(o.lines),
        "is_emergency": o.is_emergency,
        "supplier_updates": o.supplier_updates or [],
    }
    if full:
        data["lines"] = [
            {
                "id": line.id,
                "item_id": line.item_id,
                "item": db.get(Item, line.item_id).name,
                "unit": db.get(Item, line.item_id).unit,
                "quantity": f(line.quantity),
                "unit_price": f(line.unit_price),
                "received_quantity": f(line.received_quantity),
                "calculation": line.calculation,
                "confirmed_quantity": f(line.confirmed_quantity),
                "backorder_date": line.backorder_date,
            }
            for line in o.lines
        ]
        from app.models import OutboundEmail
        from app.services.orders import price_changes, shortage_lines

        data["price_changes"] = [
            {k: (f(v) if k in ("agreed", "new") else v) for k, v in x.items()}
            for x in price_changes(db, o)
        ]
        data["shortage"] = [
            {
                k: (f(v) if k in ("ordered", "received", "missing", "value") else v)
                for k, v in x.items()
            }
            for x in shortage_lines(db, o)
        ]
        note = (
            db.query(OutboundEmail)
            .filter(OutboundEmail.order_id == o.id, OutboundEmail.kind == "shortage")
            .first()
        )
        data["shortage_notice"] = (
            {"id": note.id, "status": note.status, "sent_at": note.sent_at, "detail": note.error}
            if note
            else None
        )
        receipt = db.query(GoodsReceipt).filter(GoodsReceipt.order_id == o.id).first()
        data["receipt"] = (
            None
            if receipt is None
            else {
                "received_by": receipt.received_by,
                "received_on": receipt.received_on,
                "note": receipt.note,
            }
        )
        inv = db.query(Invoice).filter(Invoice.order_id == o.id).first()
        data["invoice_id"] = inv.id if inv else None
    return data


def invoice(db: Session, i: Invoice, full: bool = False) -> dict:
    supplier = db.get(Supplier, i.supplier_id) if i.supplier_id else None
    po = db.get(PurchaseOrder, i.order_id) if i.order_id else None
    credit = db.query(CreditRequest).filter(CreditRequest.invoice_id == i.id).first()
    data = {
        "id": i.id,
        "invoice_number": i.invoice_number,
        "status": i.status,
        "supplier": supplier.name if supplier else None,
        "order": {"id": po.id, "number": po.number} if po else None,
        "invoice_total": f(i.invoice_total),
        "disputed_total": f(i.disputed_total),
        "created_at": i.created_at,
        "credit": None
        if credit is None
        else {
            "id": credit.id,
            "status": credit.status,
            "amount": f(credit.amount),
            "subject": credit.subject,
            "body": credit.body,
            "sent_at": credit.sent_at,
        },
    }
    if full:
        data |= {
            "findings": i.findings,
            "review_notes": i.review_notes,
            "ai": (i.extracted or {}).get("ai"),
            "lines": [
                {
                    "description": x.description,
                    "quantity": f(x.quantity),
                    "unit": x.unit,
                    "unit_price": f(x.unit_price),
                    "line_total": f(x.line_total),
                    "matched": x.item_id is not None,
                }
                for x in i.lines
            ],
        }
    return data


def count(db: Session, c: StockCount) -> dict:
    item = db.get(Item, c.item_id)
    return {
        "id": c.id,
        "item": item.name,
        "unit": item.unit,
        "counted_on": c.counted_on,
        "expected": f(c.expected_quantity),
        "counted": f(c.counted_quantity),
        "gap": f(c.gap_quantity),
        "gap_value": f(c.gap_value),
        "status": c.status,
        "reason": c.reason,
        "note": c.note,
        "counted_by": c.counted_by,
        "created_at": c.created_at,
    }


def email(e: OutboundEmail) -> dict:
    return {
        "id": e.id,
        "kind": e.kind,
        "to": e.to_address,
        "subject": e.subject,
        "body": e.body,
        "status": e.status,
        "order_id": e.order_id,
        "sent_at": e.sent_at,
        "error": e.error,
        "created_at": e.created_at,
    }
