from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import serialize as S
from app.core.auth import Current, current, manager
from app.core.db import get_db
from app.core.errors import AppError
from app.models import (
    Item,
    ItemSupplier,
    MenuItem,
    SalesImport,
    StockCount,
    StockMovement,
    Supplier,
)
from app.services import counts, forecast, ledger, margins, sales_import
from app.services.common import local_today, log, qty
from app.services.external import live_signals

router = APIRouter(tags=["stock and sales"])


def _item(db: Session, ctx: Current, item_id: str) -> Item:
    item = db.get(Item, item_id)
    if not item or item.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Item not found.")
    return item


@router.get("/items")
def items(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Item).where(Item.restaurant_id == ctx.restaurant.id).order_by(Item.name)
    )
    out = []
    for i in rows:
        supplier = db.get(Supplier, i.preferred_supplier_id) if i.preferred_supplier_id else None
        out.append(
            {
                "id": i.id,
                "name": i.name,
                "unit": i.unit,
                "category": i.category,
                "on_hand": S.f(i.on_hand),
                "safety_stock": S.f(i.safety_stock),
                "pack_size": S.f(i.pack_size),
                "unit_cost": S.f(counts.unit_cost(db, i)),
                "supplier": supplier.name if supplier else None,
                "low": Decimal(i.on_hand) <= Decimal(i.safety_stock),
            }
        )
    return {"items": out}


@router.get("/items/{item_id}/movements")
def movements(item_id: str, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    item = _item(db, ctx, item_id)
    rows = db.scalars(
        select(StockMovement)
        .where(StockMovement.item_id == item.id)
        .order_by(StockMovement.created_at.desc())
        .limit(50)
    )
    return {
        "item": item.name,
        "unit": item.unit,
        "on_hand": S.f(item.on_hand),
        "ledger_balance": S.f(ledger.ledger_balance(db, item.id)),
        "movements": [
            {
                "kind": m.kind,
                "quantity": S.f(m.quantity),
                "date": m.occurred_on,
                "note": m.note,
                "source": m.source_type,
            }
            for m in rows
        ],
    }


class WasteBody(BaseModel):
    item_id: str
    quantity: Decimal = Field(gt=0, le=100000)
    reason: str = "waste"
    note: str | None = None


@router.post("/movements")
def record_waste(body: WasteBody, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    item = _item(db, ctx, body.item_id)
    if body.reason not in ("waste", "staff_meal"):
        raise AppError(422, "bad_reason", "Reason must be waste or staff_meal.")
    if qty(body.quantity) > Decimal(item.on_hand):
        raise AppError(
            422,
            "more_than_stock",
            f"That's more than the {qty(item.on_hand).normalize():f} {item.unit} of {item.name} "
            "in stock. Count it first if the stock figure is wrong.",
        )
    today = local_today(ctx.restaurant)
    from app.services.google import now

    ledger.record(
        db,
        item,
        "waste",
        -qty(body.quantity),
        today,
        "web",
        f"web:{now().timestamp()}:{ctx.user.id}",
        note=f"{body.reason}: {body.note or ''}",
    )
    log(
        db,
        ctx.restaurant.id,
        ctx.user.role,
        "stock_change",
        f"{ctx.user.name} recorded {qty(body.quantity):f} {item.unit} {item.name} "
        f"removed ({body.reason.replace('_', ' ')}).",
    )
    db.commit()
    return {"on_hand": S.f(item.on_hand)}


class CountBody(BaseModel):
    item_id: str
    counted: Decimal = Field(ge=0, le=1000000)


@router.post("/counts")
def add_count(body: CountBody, ctx: Current = Depends(current), db: Session = Depends(get_db)):
    count = counts.record_count(
        db, ctx.restaurant, _item(db, ctx, body.item_id), body.counted, ctx.user.email
    )
    db.commit()
    return S.count(db, count)


@router.get("/counts/suggested")
def suggested_counts(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    """The 3 items most worth counting today (most value that could be wrong)."""
    return {"items": counts.suggested(db, ctx.restaurant)}


@router.get("/counts")
def list_counts(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(StockCount)
        .join(Item)
        .where(Item.restaurant_id == ctx.restaurant.id)
        .order_by(StockCount.created_at.desc())
        .limit(50)
    )
    return {"counts": [S.count(db, c) for c in rows]}


class ResolveBody(BaseModel):
    reason: str
    note: str | None = None


@router.post("/counts/{count_id}/resolve")
def resolve_count(
    count_id: str, body: ResolveBody, ctx: Current = Depends(manager), db: Session = Depends(get_db)
):
    count = db.get(StockCount, count_id)
    if not count or _item(db, ctx, count.item_id) is None:
        raise AppError(404, "not_found", "Count not found.")
    counts.resolve(db, ctx.restaurant, count, body.reason, body.note, ctx.user.email)
    db.commit()
    return S.count(db, count)


@router.post("/sales/import")
async def import_sales(
    file: UploadFile = File(...), ctx: Current = Depends(manager), db: Session = Depends(get_db)
):
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise AppError(413, "too_large", "The file is larger than 5 MB.")
    record = sales_import.import_csv(db, ctx.restaurant, file.filename or "sales.csv", content)
    return _import_out(record)


def _import_out(r: SalesImport) -> dict:
    return {
        "id": r.id,
        "filename": r.filename,
        "rows_total": r.rows_total,
        "rows_new": r.rows_new,
        "rows_duplicate": r.rows_duplicate,
        "rows_rejected": r.rows_rejected,
        "errors": (r.errors or "").splitlines(),
        "created_at": r.created_at,
    }


@router.get("/sales/imports")
def imports(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(SalesImport)
        .where(SalesImport.restaurant_id == ctx.restaurant.id)
        .order_by(SalesImport.created_at.desc())
        .limit(100)
    )
    return {"imports": [_import_out(r) for r in rows]}


@router.get("/menu")
def menu(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(MenuItem).where(MenuItem.restaurant_id == ctx.restaurant.id).order_by(MenuItem.name)
    )
    return {
        "menu": [
            {
                "name": m.name,
                "code": m.pos_code,
                "price": S.f(m.price),
                "recipe": [
                    {
                        "item": db.get(Item, r.item_id).name,
                        "unit": db.get(Item, r.item_id).unit,
                        "quantity": S.f(r.quantity),
                    }
                    for r in m.recipe
                ],
            }
            for m in rows
        ]
    }


@router.get("/suppliers")
def suppliers(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Supplier).where(Supplier.restaurant_id == ctx.restaurant.id).order_by(Supplier.name)
    )
    out = []
    for s in rows:
        prices = db.scalars(select(ItemSupplier).where(ItemSupplier.supplier_id == s.id))
        out.append(
            {
                "id": s.id,
                "name": s.name,
                "email": s.email,
                "lead_time_days": s.lead_time_days,
                "approved": s.approved,
                "prices": [
                    {
                        "item": db.get(Item, p.item_id).name,
                        "item_id": p.item_id,
                        "unit": db.get(Item, p.item_id).unit,
                        "quoted": S.f(p.unit_price),
                        "agreed": S.f(p.agreed_price),
                    }
                    for p in prices
                ],
            }
        )
    return {"suppliers": out}


@router.get("/plan")
def plan(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    """The live purchasing plan (calculates only; creates nothing)."""
    today = local_today(ctx.restaurant)
    signals = live_signals(ctx.restaurant, today, today + timedelta(days=7))
    lines = forecast.build_plan(db, ctx.restaurant, today, signals)
    return {
        "date": today,
        "notes": signals.notes,
        "lines": [
            {
                "item_id": p.item.id,
                "item": p.item.name,
                "unit": p.item.unit,
                "supplier": p.supplier.name if p.supplier else None,
                "on_hand": S.f(p.on_hand),
                "order_quantity": S.f(p.order_quantity),
                "unit_price": S.f(p.unit_price),
                "agreed_price": S.f(p.agreed_price),
                "calculation": p.calculation(),
            }
            for p in lines
        ],
    }


@router.get("/margins")
def dish_margins(ctx: Current = Depends(current), db: Session = Depends(get_db)):
    """Food cost per dish at agreed prices, and what today's quoted prices would do."""
    agreed = margins.dish_costs(db, ctx.restaurant)
    quoted = {d["dish"]: d for d in margins.dish_costs(db, ctx.restaurant, field="unit_price")}
    for d in agreed:
        q = quoted[d["dish"]]
        d["quoted_cost"], d["quoted_food_cost_pct"] = q["cost"], q["food_cost_pct"]
    return {"target_food_cost_pct": S.f(ctx.restaurant.target_food_cost_pct), "dishes": agreed}


# ----- editing (manager only). The chat's confirm cards call these same functions. -----


class ItemEdit(BaseModel):
    safety_stock: Decimal | None = Field(default=None, ge=0, le=100000)
    pack_size: Decimal | None = Field(default=None, gt=0, le=100000)
    preferred_supplier_id: str | None = None


@router.patch("/items/{item_id}")
def edit_item(
    item_id: str, body: ItemEdit, ctx: Current = Depends(manager), db: Session = Depends(get_db)
):
    item = _item(db, ctx, item_id)
    changes = []
    if body.safety_stock is not None and qty(body.safety_stock) != qty(item.safety_stock):
        changes.append(
            f"safety stock {qty(item.safety_stock).normalize():f} → "
            f"{qty(body.safety_stock).normalize():f} {item.unit}"
        )
        item.safety_stock = qty(body.safety_stock)
    if body.pack_size is not None and qty(body.pack_size) != qty(item.pack_size):
        changes.append(
            f"pack size {qty(item.pack_size).normalize():f} → "
            f"{qty(body.pack_size).normalize():f} {item.unit}"
        )
        item.pack_size = qty(body.pack_size)
    if body.preferred_supplier_id and body.preferred_supplier_id != item.preferred_supplier_id:
        sells = db.scalar(
            select(ItemSupplier).where(
                ItemSupplier.item_id == item.id,
                ItemSupplier.supplier_id == body.preferred_supplier_id,
            )
        )
        if not sells:
            raise AppError(422, "invalid", "That supplier doesn't sell this item.")
        changes.append(f"main supplier → {db.get(Supplier, body.preferred_supplier_id).name}")
        item.preferred_supplier_id = body.preferred_supplier_id
    if changes:
        log(
            db,
            ctx.restaurant.id,
            "manager",
            "item_changed",
            f"{ctx.user.name} changed {item.name}: {', '.join(changes)}.",
        )
    db.commit()
    return {"ok": True, "changed": changes}


def _dish(db: Session, ctx: Current, menu_item_id: str) -> MenuItem:
    dish = db.get(MenuItem, menu_item_id)
    if not dish or dish.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Dish not found.")
    return dish


class DishEdit(BaseModel):
    price: Decimal = Field(gt=0, le=1000000)


@router.patch("/menu/{menu_item_id}")
def edit_dish(
    menu_item_id: str,
    body: DishEdit,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    dish = _dish(db, ctx, menu_item_id)
    old = Decimal(dish.price)
    dish.price = body.price
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "menu_price_changed",
        f"{ctx.user.name} changed the {dish.name} price: ETB {old:,.2f} → ETB {body.price:,.2f}.",
    )
    db.commit()
    return {"ok": True}


class RecipeEdit(BaseModel):
    item_id: str
    quantity: Decimal = Field(ge=0, le=1000)  # per portion; 0 removes the ingredient


@router.put("/menu/{menu_item_id}/recipe")
def edit_recipe(
    menu_item_id: str,
    body: RecipeEdit,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    from app.models import RecipeLine

    dish, item = _dish(db, ctx, menu_item_id), _item(db, ctx, body.item_id)
    line = next((x for x in dish.recipe if x.item_id == item.id), None)
    q = qty(body.quantity)
    if body.quantity > 0 and q == 0:
        raise AppError(
            422,
            "too_small",
            f"That's too small to store. Use at least 0.001 {item.unit}, or remove the ingredient.",
        )
    old = f"{qty(line.quantity).normalize():f} {item.unit}" if line else "not used"
    if q == 0:
        if not line:
            return {"ok": True}
        if len(dish.recipe) == 1:
            raise AppError(422, "invalid", "A dish needs at least one ingredient.")
        dish.recipe.remove(line)
    elif line:
        line.quantity = q
    else:
        dish.recipe.append(RecipeLine(item_id=item.id, quantity=q))
    new = f"{q.normalize():f} {item.unit}" if q else "removed"
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "recipe_changed",
        f"{ctx.user.name} changed the {dish.name} recipe: {item.name} {old} → {new} per portion.",
    )
    db.commit()
    return {"ok": True}


class NewPrice(BaseModel):
    item_id: str
    price: Decimal = Field(gt=0, le=10000000)


class NewSupplier(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    contact_name: str | None = Field(default=None, max_length=120)
    lead_time_days: int = Field(default=1, ge=0, le=30)
    approved: bool = True
    prices: list[NewPrice] = Field(default_factory=list, max_length=50)


@router.post("/suppliers", status_code=201)
def add_supplier(body: NewSupplier, ctx: Current = Depends(manager), db: Session = Depends(get_db)):
    from app.services.common import money

    name = " ".join(body.name.split())
    taken = db.scalar(
        select(Supplier).where(
            Supplier.restaurant_id == ctx.restaurant.id, Supplier.name.ilike(name)
        )
    )
    if taken:
        raise AppError(409, "exists", f"{taken.name} is already a supplier.")
    if len({p.item_id for p in body.prices}) != len(body.prices):
        raise AppError(422, "duplicate_item", "Each item can only be listed once.")
    sup = Supplier(
        restaurant_id=ctx.restaurant.id,
        name=name,
        email=body.email.strip().lower(),
        contact_name=(body.contact_name or "").strip() or None,
        lead_time_days=body.lead_time_days,
        approved=body.approved,
    )
    db.add(sup)
    db.flush()
    for p in body.prices:
        item = _item(db, ctx, p.item_id)
        db.add(
            ItemSupplier(
                item_id=item.id,
                supplier_id=sup.id,
                unit_price=money(p.price),
                agreed_price=money(p.price),
            )
        )
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "supplier_added",
        f"{ctx.user.name} added the supplier {name} ({len(body.prices)} item price(s)"
        f"{', approved' if body.approved else ', not approved yet'}).",
    )
    db.commit()
    return {"id": sup.id, "name": sup.name}


class PriceEdit(BaseModel):
    agreed_price: Decimal = Field(gt=0, le=10000000)


@router.patch("/suppliers/{supplier_id}/prices/{item_id}")
def edit_price(
    supplier_id: str,
    item_id: str,
    body: PriceEdit,
    ctx: Current = Depends(manager),
    db: Session = Depends(get_db),
):
    from app.services.common import money

    item = _item(db, ctx, item_id)
    p = db.scalar(
        select(ItemSupplier).where(
            ItemSupplier.item_id == item.id, ItemSupplier.supplier_id == supplier_id
        )
    )
    sup = db.get(Supplier, supplier_id)
    if not p or not sup or sup.restaurant_id != ctx.restaurant.id:
        raise AppError(404, "not_found", "Price not found.")
    old = money(p.agreed_price)
    p.agreed_price = money(body.agreed_price)
    if Decimal(p.unit_price) < Decimal(p.agreed_price):
        p.unit_price = p.agreed_price  # a quote below the new agreed price would be stale
    log(
        db,
        ctx.restaurant.id,
        "manager",
        "price_changed",
        f"{ctx.user.name} set the agreed price of {item.name} from {sup.name}: "
        f"ETB {old:,} → ETB {money(body.agreed_price):,} per {item.unit}.",
    )
    db.commit()
    return {"ok": True}


@router.get("/search")
def search(q: str = "", ctx: Current = Depends(current), db: Session = Depends(get_db)):
    """Find items, orders, suppliers, invoices and dishes by name or number (for Ctrl+K)."""
    from app.models import Invoice, PurchaseOrder

    term = q.strip()
    if len(term) < 2 and not term.lstrip("#").isdigit():
        return {"results": []}
    like = f"%{term}%"
    rid = ctx.restaurant.id
    manager_only = ctx.user.role != "manager"
    out: list[dict] = []
    for i in db.scalars(
        select(Item).where(Item.restaurant_id == rid, Item.name.ilike(like)).limit(5)
    ):
        out.append(
            {
                "type": "item",
                "title": i.name,
                "subtitle": f"{qty(i.on_hand).normalize():f} {i.unit} in stock",
                "href": "/stock",
            }
        )
    number = term.lstrip("#")
    orders = select(PurchaseOrder).where(PurchaseOrder.restaurant_id == rid)
    orders = (
        orders.where(PurchaseOrder.number == int(number))
        if number.isdigit()
        else orders.join(Supplier).where(Supplier.name.ilike(like))
    )
    for o in db.scalars(orders.order_by(PurchaseOrder.number.desc()).limit(5)):
        sup = db.get(Supplier, o.supplier_id)
        out.append(
            {
                "type": "order",
                "title": f"Order #{o.number} · {sup.name}",
                "subtitle": f"{o.status.replace('_', ' ')} · ETB {o.total:,.0f}",
                "href": f"/orders/{o.id}",
            }
        )
    if not manager_only:
        for s in db.scalars(
            select(Supplier)
            .where(Supplier.restaurant_id == rid, Supplier.name.ilike(like))
            .limit(5)
        ):
            out.append(
                {
                    "type": "supplier",
                    "title": s.name,
                    "subtitle": f"delivers in {s.lead_time_days} day(s)",
                    "href": "/suppliers",
                }
            )
        for inv in db.scalars(
            select(Invoice)
            .where(Invoice.restaurant_id == rid, Invoice.invoice_number.ilike(like))
            .limit(5)
        ):
            out.append(
                {
                    "type": "invoice",
                    "title": f"Invoice {inv.invoice_number}",
                    "subtitle": inv.status,
                    "href": f"/invoices/{inv.id}",
                }
            )
        for m in db.scalars(
            select(MenuItem)
            .where(MenuItem.restaurant_id == rid, MenuItem.name.ilike(like))
            .limit(5)
        ):
            out.append(
                {
                    "type": "dish",
                    "title": m.name,
                    "subtitle": f"menu price ETB {m.price:,.0f}",
                    "href": "/margins",
                }
            )
    return {"results": out}
