"""Create the initial StockWise schema.

Revision ID: 20261215_0001
Revises:
Create Date: 2026-12-15
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


revision: str = "20261215_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def database_datetime():
    return sa.DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")


def database_float():
    return sa.Float(precision=53, asdecimal=False).with_variant(
        mysql.DOUBLE(asdecimal=False), "mysql"
    )


def upgrade() -> None:
    op.create_table(
        "ingredients",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("unit_of_measure", sa.String(length=20), nullable=False),
        sa.Column("min_threshold", database_float(), nullable=False),
        sa.Column("created_at", database_datetime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ingredients_id", "ingredients", ["id"], unique=False)
    op.create_index("ix_ingredients_name", "ingredients", ["name"], unique=True)

    op.create_table(
        "services",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_services_id", "services", ["id"], unique=False)
    op.create_index("ix_services_name", "services", ["name"], unique=True)

    op.create_table(
        "lots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("quantity", database_float(), nullable=True),
        sa.Column("received_date", database_datetime(), nullable=True),
        sa.Column("expiration_date", database_datetime(), nullable=True),
        sa.Column("estimated_limit_date", database_datetime(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.Column("supplier", sa.String(length=150), nullable=True),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lots_id", "lots", ["id"], unique=False)

    op.create_table(
        "plats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("price", database_float(), nullable=True),
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_plats_id", "plats", ["id"], unique=False)
    op.create_index("ix_plats_name", "plats", ["name"], unique=True)

    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("service_id", sa.Integer(), nullable=True),
        sa.Column("prediction_period", sa.String(length=50), nullable=False),
        sa.Column("predicted_quantity", database_float(), nullable=True),
        sa.Column("unit_of_measure", sa.String(length=20), nullable=True),
        sa.Column("prediction_date", database_datetime(), nullable=True),
        sa.Column("model_version", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=True),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"]),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_predictions_id", "predictions", ["id"], unique=False)

    op.create_table(
        "recettes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("plat_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.ForeignKeyConstraint(["plat_id"], ["plats.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plat_id"),
    )
    op.create_index("ix_recettes_id", "recettes", ["id"], unique=False)

    op.create_table(
        "resultats_optimisation",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("service_id", sa.Integer(), nullable=True),
        sa.Column("period", sa.String(length=50), nullable=False),
        sa.Column("predicted_required_quantity", database_float(), nullable=True),
        sa.Column("available_quantity", database_float(), nullable=True),
        sa.Column("recommended_order_quantity", database_float(), nullable=True),
        sa.Column("recommended_use_quantity", database_float(), nullable=True),
        sa.Column("justification", sa.String(length=255), nullable=True),
        sa.Column("created_at", database_datetime(), nullable=True),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"]),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resultats_optimisation_id", "resultats_optimisation", ["id"], unique=False)

    op.create_table(
        "stocks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("quantity", database_float(), nullable=False),
        sa.Column("updated_at", database_datetime(), nullable=True),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ingredient_id"),
    )
    op.create_index("ix_stocks_id", "stocks", ["id"], unique=False)

    op.create_table(
        "ventes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sale_date", database_datetime(), nullable=True),
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("total_amount", database_float(), nullable=True),
        sa.Column("note", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ventes_id", "ventes", ["id"], unique=False)

    op.create_table(
        "consommations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("plat_id", sa.Integer(), nullable=True),
        sa.Column("service_id", sa.Integer(), nullable=True),
        sa.Column("period_start", database_datetime(), nullable=True),
        sa.Column("period_end", database_datetime(), nullable=True),
        sa.Column("theoretical_quantity", database_float(), nullable=True),
        sa.Column("real_quantity", database_float(), nullable=True),
        sa.Column("deviation", database_float(), nullable=True),
        sa.Column("unit_of_measure", sa.String(length=20), nullable=True),
        sa.Column("created_at", database_datetime(), nullable=True),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"]),
        sa.ForeignKeyConstraint(["plat_id"], ["plats.id"]),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consommations_id", "consommations", ["id"], unique=False)

    op.create_table(
        "details_recettes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recipe_id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("quantity_required", database_float(), nullable=False),
        sa.Column("unit_of_measure", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"]),
        sa.ForeignKeyConstraint(["recipe_id"], ["recettes.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_details_recettes_id", "details_recettes", ["id"], unique=False)

    op.create_table(
        "details_ventes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sale_id", sa.Integer(), nullable=False),
        sa.Column("plat_id", sa.Integer(), nullable=False),
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("quantity_sold", database_float(), nullable=False),
        sa.Column("unit_price", database_float(), nullable=False),
        sa.Column("total_amount", database_float(), nullable=False),
        sa.ForeignKeyConstraint(["plat_id"], ["plats.id"]),
        sa.ForeignKeyConstraint(["sale_id"], ["ventes.id"]),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_details_ventes_id", "details_ventes", ["id"], unique=False)

    op.create_table(
        "mouvements_stock",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("stock_id", sa.Integer(), nullable=True),
        sa.Column("movement_type", sa.String(length=20), nullable=False),
        sa.Column("quantity", database_float(), nullable=False),
        sa.Column("movement_date", database_datetime(), nullable=True),
        sa.Column("reason", sa.String(length=200), nullable=True),
        sa.Column("reference_type", sa.String(length=50), nullable=True),
        sa.Column("reference_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["ingredient_id"], ["ingredients.id"]),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mouvements_stock_id", "mouvements_stock", ["id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_mouvements_stock_id", table_name="mouvements_stock")
    op.drop_table("mouvements_stock")
    op.drop_index("ix_details_ventes_id", table_name="details_ventes")
    op.drop_table("details_ventes")
    op.drop_index("ix_details_recettes_id", table_name="details_recettes")
    op.drop_table("details_recettes")
    op.drop_index("ix_consommations_id", table_name="consommations")
    op.drop_table("consommations")
    op.drop_index("ix_ventes_id", table_name="ventes")
    op.drop_table("ventes")
    op.drop_index("ix_stocks_id", table_name="stocks")
    op.drop_table("stocks")
    op.drop_index("ix_resultats_optimisation_id", table_name="resultats_optimisation")
    op.drop_table("resultats_optimisation")
    op.drop_index("ix_recettes_id", table_name="recettes")
    op.drop_table("recettes")
    op.drop_index("ix_predictions_id", table_name="predictions")
    op.drop_table("predictions")
    op.drop_index("ix_plats_name", table_name="plats")
    op.drop_index("ix_plats_id", table_name="plats")
    op.drop_table("plats")
    op.drop_index("ix_lots_id", table_name="lots")
    op.drop_table("lots")
    op.drop_index("ix_services_name", table_name="services")
    op.drop_index("ix_services_id", table_name="services")
    op.drop_table("services")
    op.drop_index("ix_ingredients_name", table_name="ingredients")
    op.drop_index("ix_ingredients_id", table_name="ingredients")
    op.drop_table("ingredients")
