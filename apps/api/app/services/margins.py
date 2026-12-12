"""Dish margin watch: food cost per dish from recipes × agreed prices (plain arithmetic).

Agreed price = the last price the restaurant accepted on a sent order. Disputed invoice prices
never become the agreed price."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Item, ItemSupplier, MenuItem, PurchaseOrder, Restaurant, Sale
from app.services.common import local_today, log, money


def _prices(db: Session, item: Item, field: str) -> Decimal:
    p = db.scalar(
        select(ItemSupplier).where(
            ItemSupplier.item_id == item.id, ItemSupplier.supplier_id == item.preferred_supplier_id
        )
    )
    return Decimal(getattr(p, field)) if p else Decimal(0)


def dish_costs(
    db: Session,
    restaurant: Restaurant,
    overrides: dict[str, Decimal] | None = None,
    field: str = "agreed_price",
) -> list[dict]:
    """Food cost of every dish. overrides = {item_id: price} to test a price change."""
    overrides = overrides or {}
    today = local_today(restaurant)
    weekly = defaultdict(int)
    for s in db.scalars(
        select(Sale).where(
            Sale.restaurant_id == restaurant.id, Sale.sold_on >= today - timedelta(days=28)
        )
    ):
        weekly[s.menu_item_id] += s.quantity
    target = Decimal(restaurant.target_food_cost_pct)
    out = []
    for dish in db.scalars(
        select(MenuItem).where(MenuItem.restaurant_id == restaurant.id).order_by(MenuItem.name)
    ):
        parts, cost = [], Decimal(0)
        for line in dish.recipe:
            item = db.get(Item, line.item_id)
            price = overrides.get(item.id, _prices(db, item, field))
            c = Decimal(line.quantity) * price
            cost += c
            parts.append(
                {
                    "item": item.name,
                    "item_id": item.id,
                    "quantity": float(line.quantity),
                    "unit": item.unit,
                    "price": float(money(price)),
                    "cost": float(money(c)),
                }
            )
        pct = (cost / Decimal(dish.price) * 100) if dish.price else Decimal(0)
        out.append(
            {
                "dish": dish.name,
                "id": dish.id,
                "price": float(dish.price),
                "cost": float(money(cost)),
                "food_cost_pct": float(pct.quantize(Decimal("0.1"))),
                "margin": float(money(Decimal(dish.price) - cost)),
                "portions_per_week": round(weekly[dish.id] / 4),
                "over_target": pct > target,
                "ingredients": parts,
            }
        )
    return out


def accept_prices(db: Session, restaurant: Restaurant, order: PurchaseOrder) -> None:
    """A sent order's prices become the agreed prices. Logs the effect on dish margins."""
    changed = {}
    for line in order.lines:
        p = db.scalar(
            select(ItemSupplier).where(
                ItemSupplier.item_id == line.item_id, ItemSupplier.supplier_id == order.supplier_id
            )
        )
        if p and money(p.agreed_price) != money(line.unit_price):
            changed[line.item_id] = (p, Decimal(p.agreed_price), Decimal(line.unit_price))
    if not changed:
        return
    before = {d["dish"]: d for d in dish_costs(db, restaurant)}
    for p, _, new in changed.values():
        p.agreed_price = money(new)
    db.flush()
    after = dish_costs(db, restaurant)
    names = ", ".join(
        f"{db.get(Item, i).name} ETB {money(old)} → ETB {money(new)}"
        for i, (_, old, new) in changed.items()
    )
    affected = [d for d in after if d["cost"] != before[d["dish"]]["cost"]]
    weekly = sum((d["cost"] - before[d["dish"]]["cost"]) * d["portions_per_week"] for d in affected)
    crossed = [
        d["dish"] for d in affected if d["over_target"] and not before[d["dish"]]["over_target"]
    ]
    log(
        db,
        restaurant.id,
        "agent",
        "price_accepted",
        f"New agreed price: {names}. Affects {len(affected)} dish(es); food cost up about "
        f"ETB {weekly:,.0f} a week."
        + (
            f" Now above the {restaurant.target_food_cost_pct.normalize():f}% target: "
            f"{', '.join(crossed)}."
            if crossed
            else ""
        ),
        status="warning" if crossed else "ok",
        order_id=order.id,
    )
