"""POS sales import. Each sale has a unique POS id, so the same file twice changes nothing.

Expected CSV columns: sale_id, date (YYYY-MM-DD), item_code, quantity
"""

import csv
import io
from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Item, MenuItem, Restaurant, Sale, SalesImport
from app.services import ledger
from app.services.common import log, qty

REQUIRED = {"sale_id", "date", "item_code", "quantity"}
MAX_ROWS = 20_000


def import_csv(db: Session, restaurant: Restaurant, filename: str, content: bytes) -> SalesImport:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppError(422, "bad_file", "The file must be a UTF-8 CSV export.") from exc
    reader = csv.DictReader(io.StringIO(text))
    headers = {h.strip().lower() for h in (reader.fieldnames or [])}
    if not REQUIRED <= headers:
        missing = ", ".join(sorted(REQUIRED - headers))
        raise AppError(422, "bad_columns", f"Missing columns: {missing}.")

    menu = {
        m.pos_code.lower(): m
        for m in db.scalars(select(MenuItem).where(MenuItem.restaurant_id == restaurant.id))
    }
    record = SalesImport(restaurant_id=restaurant.id, filename=filename[:255])
    db.add(record)
    db.flush()

    errors: list[str] = []
    seen: set[str] = set()
    new_sales: list[Sale] = []
    for n, raw in enumerate(reader, start=2):
        if n > MAX_ROWS:
            errors.append(f"Stopped after {MAX_ROWS} rows.")
            break
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        record.rows_total += 1
        sale_id = row["sale_id"]
        try:
            sold_on = date.fromisoformat(row["date"])
            quantity = int(row["quantity"])
            if quantity <= 0 or not sale_id:
                raise ValueError
        except ValueError:
            record.rows_rejected += 1
            errors.append(f"Row {n}: invalid date, quantity or sale id.")
            continue
        menu_item = menu.get(row["item_code"].lower())
        if menu_item is None:
            record.rows_rejected += 1
            errors.append(f"Row {n}: unknown menu item code '{row['item_code']}'.")
            continue
        if sale_id in seen or db.scalar(
            select(Sale.id).where(Sale.restaurant_id == restaurant.id, Sale.pos_sale_id == sale_id)
        ):
            record.rows_duplicate += 1
            continue
        seen.add(sale_id)
        sale = Sale(
            restaurant_id=restaurant.id,
            pos_sale_id=sale_id,
            sold_on=sold_on,
            menu_item_id=menu_item.id,
            quantity=quantity,
            import_id=record.id,
        )
        db.add(sale)
        new_sales.append(sale)
        record.rows_new += 1

    usage = usage_for_sales(db, new_sales)
    items = {i.id: i for i in db.scalars(select(Item).where(Item.id.in_(usage.keys())))}
    by_item: dict[str, Decimal] = defaultdict(Decimal)
    last_day: dict[str, date] = {}
    for item_id, per_day in usage.items():
        for day, used in per_day.items():
            by_item[item_id] += used
            last_day[item_id] = max(last_day.get(item_id, day), day)
    for item_id, used in by_item.items():
        ledger.record(
            db,
            items[item_id],
            "sale",
            -used,
            last_day[item_id],
            "sales_import",
            record.id,
            note=f"Used by sales in {record.filename}",
        )
    record.errors = "\n".join(errors[:50]) or None
    log(
        db,
        restaurant.id,
        "agent",
        "sales_imported",
        f"Imported {record.rows_new} sales from {record.filename}"
        + (f" ({record.rows_duplicate} already imported)" if record.rows_duplicate else "")
        + f"; deducted ingredients for {len(by_item)} items.",
        status="ok" if not record.rows_rejected else "warning",
        import_id=record.id,
    )
    db.commit()
    return record


def usage_for_sales(db: Session, sales: list[Sale]) -> dict[str, dict[date, Decimal]]:
    """Ingredients used: {item_id: {day: quantity}} from sales × recipes."""
    if not sales:
        return {}
    ids = {s.menu_item_id for s in sales}
    recipes = {m.id: m.recipe for m in db.scalars(select(MenuItem).where(MenuItem.id.in_(ids)))}
    usage: dict[str, dict[date, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for sale in sales:
        for line in recipes.get(sale.menu_item_id, []):
            usage[line.item_id][sale.sold_on] += qty(Decimal(line.quantity) * sale.quantity)
    return usage
