"""Add the real daily customer-count source required by V6.

Revision ID: 20261223_0002
Revises: 20261215_0001
Create Date: 2026-12-23

This migration is additive and reversible. It does not create, update or
delete any existing operational record and it does not seed invented counts.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


revision: str = "20261223_0002"
down_revision: Union[str, None] = "20261215_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def database_datetime():
    return sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")


def upgrade() -> None:
    op.create_table(
        "customer_counts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=40), nullable=False),
        sa.Column("count_date", database_datetime(), nullable=False),
        sa.Column("customer_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "count_date", name="uq_customer_counts_store_day"),
    )
    op.create_index("ix_customer_counts_id", "customer_counts", ["id"], unique=False)
    op.create_index("ix_customer_counts_restaurant_id", "customer_counts", ["restaurant_id"], unique=False)
    op.create_index("ix_customer_counts_count_date", "customer_counts", ["count_date"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_customer_counts_count_date", table_name="customer_counts")
    op.drop_index("ix_customer_counts_restaurant_id", table_name="customer_counts")
    op.drop_index("ix_customer_counts_id", table_name="customer_counts")
    op.drop_table("customer_counts")
