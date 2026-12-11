"""Load a fictional demo restaurant. All names and emails are made up.

Usage (from apps/api):  python -m scripts.seed
Supplier emails go to addresses you control: set DEMO_SUPPLIER_EMAIL in .env
(Gmail "+" aliases work, e.g. you+supplier-a@gmail.com).
"""

from datetime import date, timedelta
from decimal import Decimal as D

from app.core.config import get_settings
from app.core.db import Base, SessionLocal, engine
from app.models import Item, ItemSupplier, Restaurant, Supplier


def demo_email(tag: str) -> str:
    base = get_settings().demo_supplier_email
    user, _, domain = base.partition("@")
    return f"{user}+{tag}@{domain}"


def run() -> None:
    Base.metadata.create_all(engine)  # local convenience; production uses Alembic
    with SessionLocal() as db:
        if db.query(Restaurant).first():
            print("Demo data already loaded.")
            return

        r = Restaurant(
            name="Demo Bistro (fictional)",
            manager_email=get_settings().demo_manager_email,
        )
        db.add(r)
        db.flush()

        fresh = Supplier(
            restaurant_id=r.id,
            name="Green Valley Produce",
            email=demo_email("produce"),
            contact_name="Sales desk",
            lead_time_days=1,
            reliability=0.95,
        )
        cheap = Supplier(
            restaurant_id=r.id,
            name="Budget Wholesale",
            email=demo_email("wholesale"),
            contact_name="Orders team",
            lead_time_days=3,
            reliability=0.85,
        )
        dairy = Supplier(
            restaurant_id=r.id,
            name="Highland Dairy",
            email=demo_email("dairy"),
            contact_name="Dispatch",
            lead_time_days=2,
            reliability=0.98,
        )
        db.add_all([fresh, cheap, dairy])
        db.flush()

        # name, unit, on_hand, par, safety, daily use, pack, supplier, price, alt price, expiry days
        rows = [
            ("Onions", "kg", 8, 40, 4, 6, 10, fresh, "1.10", "0.85", None),
            ("Tomatoes", "kg", 12, 45, 5, 7, 5, fresh, "1.60", "1.30", 4),
            ("Potatoes", "kg", 30, 60, 6, 8, 25, cheap, "0.70", None, None),
            ("Garlic", "kg", 1.5, 5, 0.5, 0.6, 1, fresh, "4.20", "3.60", None),
            ("Milk", "l", 10, 30, 4, 6, 6, dairy, "0.95", None, 3),
            ("Butter", "kg", 2, 8, 1, 1, 1, dairy, "7.50", None, 20),
            ("Eggs", "piece", 60, 240, 30, 45, 30, dairy, "0.18", None, 10),
            ("Rice", "kg", 18, 40, 5, 4, 25, cheap, "1.05", None, None),
            ("Olive oil", "l", 4, 12, 2, 1.2, 5, cheap, "6.80", None, None),
            ("Chicken breast", "kg", 6, 25, 3, 5, 5, fresh, "6.20", None, 2),
        ]
        today = date.today()
        for name, unit, on_hand, par, safety, use, pack, sup, price, alt, exp in rows:
            item = Item(
                restaurant_id=r.id,
                name=name,
                unit=unit,
                on_hand=D(str(on_hand)),
                par_level=D(str(par)),
                safety_stock=D(str(safety)),
                avg_daily_usage=D(str(use)),
                pack_size=D(str(pack)),
                preferred_supplier_id=sup.id,
                earliest_expiry=today + timedelta(days=exp) if exp else None,
            )
            db.add(item)
            db.flush()
            db.add(ItemSupplier(item_id=item.id, supplier_id=sup.id, unit_price=D(price)))
            if alt:  # cheaper but slower: used for the "cheap supplier too slow" scenario
                db.add(ItemSupplier(item_id=item.id, supplier_id=cheap.id, unit_price=D(alt)))

        db.commit()
        print(f"Loaded demo restaurant with {len(rows)} items and 3 suppliers.")


if __name__ == "__main__":
    run()
