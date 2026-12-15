from datetime import datetime

import pytest
from sqlalchemy import create_engine, select

import app.models  # noqa: F401
from app.database import Base
from app.models.ingredient import Ingredient
from app.models.plat import Plat
from app.models.recette import Recipe, RecipeDetail
from app.models.service import Service
from app.models.stock import Stock
from scripts.migrate_sqlite_to_mysql import (
    MigrationError,
    business_consistency,
    enforce_source_hash,
    import_rows,
    load_and_validate_source,
    preflight_target,
)


def _sqlite_engine(path):
    return create_engine(f"sqlite:///{path}")


def _source_fixture(path):
    engine = _sqlite_engine(path)
    Base.metadata.create_all(engine)
    timestamp = datetime(2026, 12, 15, 9, 8, 7, 654321)
    with engine.begin() as connection:
        connection.execute(Service.__table__.insert(), {"id": 7, "name": "Dinner", "description": "Fixture"})
        connection.execute(
            Ingredient.__table__.insert(),
            {
                "id": 11,
                "name": "Tomato fixture",
                "description": "Fixture",
                "category": "Vegetable",
                "unit_of_measure": "kg",
                "min_threshold": 1.23456789012345,
                "created_at": timestamp,
            },
        )
        connection.execute(
            Stock.__table__.insert(),
            {"id": 13, "ingredient_id": 11, "quantity": 9.87654321098765, "updated_at": timestamp},
        )
        connection.execute(
            Plat.__table__.insert(),
            {"id": 17, "name": "Fixture dish", "price": 12.3456789012345, "service_id": 7, "is_available": True},
        )
        connection.execute(Recipe.__table__.insert(), {"id": 19, "plat_id": 17, "name": "Fixture recipe"})
        connection.execute(
            RecipeDetail.__table__.insert(),
            {"id": 23, "recipe_id": 19, "ingredient_id": 11, "quantity_required": 0.123456789012345, "unit_of_measure": "kg"},
        )
    engine.dispose()
    return timestamp


def test_disposable_import_preserves_ids_relationships_precision_and_dates(tmp_path):
    source_path = tmp_path / "source.db"
    timestamp = _source_fixture(source_path)
    rows, source_report = load_and_validate_source(source_path)

    target = _sqlite_engine(tmp_path / "target.db")
    Base.metadata.create_all(target)
    preflight = preflight_target(target, rows)
    result = import_rows(target, rows)

    assert source_report["source_counts"]["ingredients"] == 1
    assert source_report["source_total_rows"] == 6
    assert preflight["target_is_empty"] is True
    assert result["target_counts_after"] == source_report["source_counts"]
    assert all(count == 0 for count in result["orphan_counts"].values())
    with target.connect() as connection:
        ingredient = connection.execute(select(Ingredient.__table__)).mappings().one()
        stock = connection.execute(select(Stock.__table__)).mappings().one()
        detail = connection.execute(select(RecipeDetail.__table__)).mappings().one()
    assert ingredient["id"] == 11
    assert ingredient["created_at"] == timestamp
    assert ingredient["min_threshold"] == 1.23456789012345
    assert stock["ingredient_id"] == 11
    assert stock["quantity"] == 9.87654321098765
    assert detail["recipe_id"] == 19
    assert detail["ingredient_id"] == 11
    target.dispose()


def test_execute_requires_and_verifies_the_approved_source_hash(tmp_path):
    source_path = tmp_path / "source.db"
    _source_fixture(source_path)
    _rows, report = load_and_validate_source(source_path)

    with pytest.raises(MigrationError, match="requires --expected-source-sha256"):
        enforce_source_hash(report, None, execute=True)
    with pytest.raises(MigrationError, match="does not match"):
        enforce_source_hash(report, "0" * 64, execute=True)

    enforce_source_hash(report, report["source_sha256"].upper(), execute=True)
    assert report["source_hash_verified"] is True


def test_business_consistency_flags_financial_mismatches():
    summary = business_consistency(
        {
            "ventes": [{"id": 1, "total_amount": 10.0}],
            "details_ventes": [
                {
                    "id": 2,
                    "sale_id": 1,
                    "quantity_sold": 2.0,
                    "unit_price": 3.0,
                    "total_amount": 5.0,
                }
            ],
        }
    )

    assert summary["sale_header_detail_mismatch_count"] == 1
    assert summary["sale_line_total_mismatch_count"] == 1


def test_nonempty_target_is_reported_and_never_overwritten(tmp_path):
    source_path = tmp_path / "source.db"
    _source_fixture(source_path)
    rows, _report = load_and_validate_source(source_path)

    target = _sqlite_engine(tmp_path / "target.db")
    Base.metadata.create_all(target)
    with target.begin() as connection:
        connection.execute(Service.__table__.insert(), {"id": 7, "name": "Different", "description": None})

    preflight = preflight_target(target, rows)
    assert preflight["target_is_empty"] is False
    assert preflight["conflicting_row_count"] == 1
    with pytest.raises(MigrationError, match="not empty"):
        import_rows(target, rows)
    with target.connect() as connection:
        service = connection.execute(select(Service.__table__)).mappings().one()
    assert service["name"] == "Different"
    target.dispose()
