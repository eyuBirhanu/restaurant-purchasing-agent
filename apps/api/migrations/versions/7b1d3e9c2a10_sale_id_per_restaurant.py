"""Sale IDs are unique per restaurant, not across all restaurants.

Revision ID: 7b1d3e9c2a10
Revises: 62c9664ef2f6
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7b1d3e9c2a10"
down_revision: str | Sequence[str] | None = "62c9664ef2f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _old_constraint() -> str | None:
    """The unnamed unique constraint from the first schema (its name depends on the database)."""
    for c in sa.inspect(op.get_bind()).get_unique_constraints("sales"):
        if c["column_names"] == ["pos_sale_id"]:
            return c["name"]
    return None


def upgrade() -> None:
    with op.batch_alter_table("sales") as batch:
        old = _old_constraint()
        if old:
            batch.drop_constraint(old, type_="unique")
        batch.create_unique_constraint(
            "uq_sales_restaurant_pos_sale", ["restaurant_id", "pos_sale_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("sales") as batch:
        batch.drop_constraint("uq_sales_restaurant_pos_sale", type_="unique")
        batch.create_unique_constraint("uq_sales_pos_sale_id", ["pos_sale_id"])
