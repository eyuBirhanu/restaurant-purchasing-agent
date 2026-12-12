"""Load the fictional demo restaurant (ETB). All names, emails and numbers are made up.

Usage (from apps/api):  python -m scripts.seed           # only if the database is empty
                        python -m scripts.seed --reset   # wipe and reload (demo only)
Demo logins use DEMO_PASSWORD from .env. Supplier emails go to DEMO_SUPPLIER_EMAIL "+" aliases.
"""

import random
import sys
from datetime import timedelta
from decimal import Decimal as D

from sqlalchemy.orm import Session

from app.core.auth import hash_password
from app.core.config import get_settings
from app.core.db import Base, SessionLocal, engine
from app.models import (
    GoodsReceipt,
    GoogleCredential,
    Item,
    ItemSupplier,
    MenuItem,
    OrderLine,
    PurchaseOrder,
    RecipeLine,
    Restaurant,
    Sale,
    Supplier,
    User,
)
from app.services import ledger, orders
from app.services.common import local_today, log, money, qty
from app.services.sales_import import usage_for_sales

# Each dish's weekday demand: Mon..Sun (portions per day, before random noise).
MENU = [
    (
        "Chicken burger",
        "BURGER",
        "420",
        [70, 68, 72, 75, 88, 105, 95],
        [
            ("Chicken", "0.150"),
            ("Burger buns", "1"),
            ("Tomatoes", "0.030"),
            ("Lettuce", "0.020"),
            ("Cooking oil", "0.020"),
        ],
    ),
    (
        "Beef tibs",
        "TIBS",
        "780",
        [40, 38, 42, 45, 55, 70, 65],
        [("Beef", "0.250"), ("Onions", "0.080"), ("Cooking oil", "0.030"), ("Injera", "2")],
    ),
    (
        "Shiro",
        "SHIRO",
        "260",
        [55, 60, 58, 62, 60, 50, 45],
        [("Shiro powder", "0.100"), ("Onions", "0.050"), ("Cooking oil", "0.030"), ("Injera", "2")],
    ),
    (
        "Chicken fried rice",
        "RICE",
        "380",
        [35, 33, 36, 38, 45, 55, 50],
        [
            ("Chicken", "0.120"),
            ("Rice", "0.150"),
            ("Eggs", "1"),
            ("Onions", "0.030"),
            ("Cooking oil", "0.020"),
        ],
    ),
    (
        "Macchiato",
        "MACCH",
        "120",
        [150, 145, 150, 155, 160, 140, 120],
        [("Milk", "0.150"), ("Coffee beans", "0.020")],
    ),
]

# name, unit, category, safety, pack, on_hand_today, supplier key, quoted, agreed, aliases
ITEMS = [
    (
        "Chicken",
        "kg",
        "meat",
        "4",
        "5",
        "30",
        "merkato",
        "650",
        "650",
        "chicken breast,whole chicken",
    ),
    ("Beef", "kg", "meat", "3", "5", "30", "butcher", "900", "900", "beef meat,tibs beef"),
    ("Rice", "kg", "dry goods", "5", "25", "20", "merkato", "120", "120", "basmati rice,rice"),
    (
        "Cooking oil",
        "l",
        "dry goods",
        "4",
        "5",
        "8",
        "merkato",
        "246",
        "220",
        "oil,sunflower oil,vegetable oil",
    ),
    ("Shiro powder", "kg", "dry goods", "2", "5", "14", "merkato", "300", "300", "shiro"),
    ("Coffee beans", "kg", "drinks", "1", "1", "7", "merkato", "1200", "1200", "coffee"),
    ("Onions", "kg", "produce", "4", "10", "12", "produce", "60", "60", "red onion,onion"),
    ("Tomatoes", "kg", "produce", "2", "5", "4", "produce", "80", "80", "tomato"),
    ("Lettuce", "kg", "produce", "1", "2", "6", "produce", "70", "70", "salad"),
    ("Burger buns", "piece", "bakery", "30", "50", "250", "bakery", "25", "25", "buns,bun"),
    ("Injera", "piece", "bakery", "40", "50", "470", "bakery", "20", "20", "enjera"),
    ("Eggs", "piece", "dairy", "30", "30", "170", "dairy", "12", "12", "egg"),
    ("Milk", "l", "dairy", "8", "10", "80", "dairy", "90", "90", "fresh milk"),
]

SUPPLIERS = {
    "merkato": ("Merkato Wholesale", "orders", 1, True),
    "butcher": ("Addis Butchery", "butcher", 1, True),
    "produce": ("Green Valley Produce", "produce", 1, True),
    "bakery": ("Sheger Bakery", "bakery", 1, True),
    "dairy": ("Highland Dairy", "dairy", 2, True),
}


def demo_email(tag: str) -> str:
    user, _, domain = get_settings().demo_supplier_email.partition("@")
    return f"{user}+{tag}@{domain}"


def _wipe(db: Session) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(table.delete())
    db.commit()


def load(db: Session) -> Restaurant:
    s = get_settings()
    r = Restaurant(name="Demo Bistro (fictional)", manager_email=s.demo_manager_email)
    db.add(r)
    db.flush()
    today = local_today(r)
    password = s.demo_password and hash_password(s.demo_password)
    db.add_all(
        [
            User(
                restaurant_id=r.id,
                email=s.demo_manager_email.lower(),
                name="Eyu Birhanu",
                role="manager",
                password_hash=password,
            ),
            User(
                restaurant_id=r.id,
                email="manager@demo-bistro.test",
                name="Demo manager",
                role="manager",
                password_hash=password,
            ),
            User(
                restaurant_id=r.id,
                email="kitchen@demo-bistro.test",
                name="Kitchen staff",
                role="staff",
                password_hash=password,
            ),
        ]
    )
    suppliers = {}
    for key, (name, tag, lead, approved) in SUPPLIERS.items():
        suppliers[key] = Supplier(
            restaurant_id=r.id,
            name=name,
            email=demo_email(tag),
            contact_name="Sales desk",
            lead_time_days=lead,
            approved=approved,
        )
        db.add(suppliers[key])
    db.flush()

    items = {}
    targets = {}
    for name, unit, cat, safety, pack, on_hand, sup, quoted, agreed, aliases in ITEMS:
        item = Item(
            restaurant_id=r.id,
            name=name,
            unit=unit,
            category=cat,
            safety_stock=D(safety),
            pack_size=D(pack),
            preferred_supplier_id=suppliers[sup].id,
            aliases=aliases,
        )
        db.add(item)
        db.flush()
        db.add(
            ItemSupplier(
                item_id=item.id,
                supplier_id=suppliers[sup].id,
                unit_price=D(quoted),
                agreed_price=D(agreed),
            )
        )
        items[name], targets[name] = item, D(on_hand)

    # Backup suppliers (used for emergency orders): pricier, but they can deliver quickly.
    for name, sup, price in (("Chicken", "butcher", "690"), ("Tomatoes", "merkato", "95")):
        db.add(
            ItemSupplier(
                item_id=items[name].id,
                supplier_id=suppliers[sup].id,
                unit_price=D(price),
                agreed_price=D(price),
            )
        )

    menu = {}
    for name, code, price, _, recipe in MENU:
        m = MenuItem(restaurant_id=r.id, name=name, pos_code=code, price=D(price))
        m.recipe = [RecipeLine(item_id=items[i].id, quantity=D(q)) for i, q in recipe]
        db.add(m)
        menu[code] = m
    db.flush()

    # 28 days of sales history (deterministic), with a slight upward trend.
    rng = random.Random(42)
    sales, n = [], 0
    for back in range(28, 0, -1):
        day = today - timedelta(days=back)
        growth = 1 + (28 - back) * 0.004
        for _, code, _, weekly, _ in MENU:
            portions = max(0, round(weekly[day.weekday()] * growth * rng.uniform(0.9, 1.1)))
            n += 1
            sales.append(
                Sale(
                    restaurant_id=r.id,
                    pos_sale_id=f"HIST-{day:%Y%m%d}-{code}",
                    sold_on=day,
                    menu_item_id=menu[code].id,
                    quantity=portions,
                )
            )
    db.add_all(sales)
    db.flush()
    usage = usage_for_sales(db, sales)
    start = today - timedelta(days=29)
    # Opening stock is set so that, after history and the delivery below, stock = target.
    merkato_delivered = {"Chicken": D("17"), "Cooking oil": D("20"), "Rice": D("25")}
    for name, item in items.items():
        used = sum(usage.get(item.id, {}).values(), D(0))
        opening = targets[name] + used - merkato_delivered.get(name, D(0))
        ledger.record(db, item, "opening", opening, start, "seed", "opening", note="Opening stock")
        for day, q in sorted(usage.get(item.id, {}).items()):
            ledger.record(db, item, "sale", -q, day, "seed", f"history:{day}", note="POS sales")

    # A Merkato order sent yesterday and delivered this morning: 17 kg chicken, not 20.
    merkato = suppliers["merkato"]
    po = PurchaseOrder(
        restaurant_id=r.id,
        supplier_id=merkato.id,
        number=1,
        status="sent",
        idempotency_key="seed:po1",
        order_date=today - timedelta(days=1),
        expected_delivery=today,
        reason="Weekly dry goods and chicken.",
        policy_result={"allowed": True, "reasons": [], "decision": "once"},
    )
    for name, q, price in (
        ("Chicken", "20", "650"),
        ("Cooking oil", "20", "220"),
        ("Rice", "25", "120"),
    ):
        po.lines.append(
            OrderLine(
                item_id=items[name].id,
                quantity=D(q),
                unit_price=D(price),
                calculation={"item_name": name},
            )
        )
    po.total = money(sum(D(x.quantity) * D(x.unit_price) for x in po.lines))
    db.add(po)
    db.flush()
    receipt = GoodsReceipt(
        order_id=po.id,
        received_by="kitchen@demo-bistro.test",
        received_on=today,
        note="Chicken: only 17 kg arrived.",
    )
    db.add(receipt)
    db.flush()
    for line, got in zip(po.lines, ("17", "20", "25"), strict=True):
        line.received_quantity = D(got)
        name = line.calculation["item_name"]
        ledger.record(
            db, items[name], "delivery", D(got), today, "receipt", receipt.id, note="Order #1"
        )
    po.status = "partly_received"
    db.flush()
    orders.shortage_notice(db, r, po)  # the note to Merkato, waiting for the owner's approval
    log(
        db,
        r.id,
        "staff",
        "delivery_received",
        "Order #1 received; short: Chicken 17 of 20 kg. A note to the supplier is ready for "
        "approval.",
        status="warning",
        order_id=po.id,
    )
    for name, item in items.items():
        assert qty(item.on_hand) == qty(targets[name]), name
    db.commit()
    return r


def run() -> None:
    Base.metadata.create_all(engine)  # local convenience; production uses Alembic
    with SessionLocal() as db:
        google = None
        if "--reset" in sys.argv:
            cred = db.query(GoogleCredential).first()  # keep the Google connection
            if cred:
                google = {
                    k: getattr(cred, k)
                    for k in ("email", "refresh_token", "scopes", "connected_at")
                }
            _wipe(db)
        elif db.query(Restaurant).first():
            print("Demo data already loaded. Use --reset to reload.")
            return
        r = load(db)
        if google:
            db.add(GoogleCredential(restaurant_id=r.id, **google))
            db.commit()
            print(f"Kept the Google connection ({google['email']}).")
        print(f"Loaded {r.name}: {len(ITEMS)} ingredients, {len(MENU)} dishes, 28 days of sales.")


if __name__ == "__main__":
    run()
