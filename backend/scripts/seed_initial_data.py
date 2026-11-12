"""Insert starting StockWise records into the local development database.

The script refuses any database other than the integrated SQLite file.
Running it again skips rows that are already present. It does not call the
forecast, quality, or purchasing models.
"""

from __future__ import annotations

import os
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
os.chdir(BACKEND_ROOT)
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.configuration import settings  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models.consommation import Consumption  # noqa: E402
from app.models.ingredient import Ingredient  # noqa: E402
from app.models.lot import Lot  # noqa: E402
from app.models.plat import Plat  # noqa: E402
from app.models.recette import Recipe, RecipeDetail  # noqa: E402
from app.models.service import Service  # noqa: E402
from app.models.stock import Stock, StockMovement  # noqa: E402
from app.models.vente import Sale, SaleDetail  # noqa: E402

# name, unit stored by the backend, category, minimum, on-hand quantity.
# Eggs use "unit" because that is the backend name for the model's "pieces".
INGREDIENTS = [
    ("Tomato", "kg", "Vegetables", 5.0, 8.0),
    ("Onion", "kg", "Vegetables", 4.0, 14.0),
    ("Potato", "kg", "Vegetables", 6.0, 28.0),
    ("Carrot", "kg", "Vegetables", 4.0, 1.5),
    ("Green bell pepper", "kg", "Vegetables", 2.0, 6.5),
    ("Red bell pepper", "kg", "Vegetables", 2.0, 5.0),
    ("Zucchini", "kg", "Vegetables", 3.0, 9.0),
    ("Cucumber", "kg", "Vegetables", 2.0, 7.0),
    ("Lettuce", "kg", "Vegetables", 3.0, 1.2),
    ("Garlic", "kg", "Vegetables", 1.0, 3.5),
    ("Lemon", "kg", "Vegetables", 2.0, 6.0),
    ("Parsley", "kg", "Herbs", 0.8, 0.3),
    ("Cilantro", "kg", "Herbs", 0.8, 2.4),
    ("Chicken breast", "kg", "Meat", 4.0, 11.0),
    ("Chicken thigh", "kg", "Meat", 4.0, 9.5),
    ("Beef chuck", "kg", "Meat", 3.0, 8.0),
    ("Ground beef", "kg", "Meat", 3.0, 7.5),
    ("Lamb", "kg", "Meat", 3.0, 6.0),
    ("White fish fillet", "kg", "Seafood", 2.5, 5.5),
    ("Shrimp", "kg", "Seafood", 2.0, 0.8),
    ("Eggs", "unit", "Dairy & Eggs", 30.0, 12.0),
    ("Milk", "L", "Dairy & Eggs", 6.0, 2.0),
    ("Butter", "kg", "Dairy & Eggs", 2.0, 4.5),
    ("Plain yogurt", "kg", "Dairy & Eggs", 3.0, 8.0),
    ("Cooking cream", "L", "Dairy & Eggs", 2.0, 4.0),
    ("Cheddar cheese", "kg", "Dairy & Eggs", 1.5, 3.2),
    ("Rice", "kg", "Dry goods", 5.0, 18.0),
    ("Couscous", "kg", "Dry goods", 5.0, 16.0),
    ("Pasta", "kg", "Dry goods", 4.0, 12.0),
    ("Wheat flour", "kg", "Dry goods", 5.0, 20.0),
    ("Lentils", "kg", "Dry goods", 3.0, 10.0),
    ("Chickpeas", "kg", "Dry goods", 3.0, 9.0),
    ("Bread", "kg", "Bakery", 4.0, 1.0),
    ("Olive oil", "L", "Oils & Condiments", 3.0, 8.5),
    ("Sunflower oil", "L", "Oils & Condiments", 3.0, 7.0),
    ("Tomato paste", "kg", "Oils & Condiments", 2.0, 5.5),
    ("Harissa paste", "kg", "Oils & Condiments", 1.0, 2.8),
    ("Sugar", "kg", "Oils & Condiments", 2.0, 6.0),
    ("Salt", "kg", "Oils & Condiments", 1.0, 4.0),
    ("Paprika", "kg", "Spices", 0.5, 1.4),
    ("Cumin", "kg", "Spices", 0.4, 1.1),
]

EXPIRING_SOON = {"Carrot", "Lettuce", "Chicken breast", "Milk", "Bread", "Parsley"}
ALREADY_EXPIRED = {"Cucumber", "Plain yogurt", "Cooking cream"}

SERVICES = [
    ("Lunch", "Midday service"),
    ("Dinner", "Evening service"),
    ("Breakfast", "Morning service"),
]

# name, service, price, ((ingredient, quantity per dish), ...)
DISHES = [
    ("Tomato salad", "Lunch", 12.5, (("Tomato", 0.25), ("Onion", 0.05), ("Olive oil", 0.02), ("Parsley", 0.01))),
    ("Garden salad", "Lunch", 11.0, (("Lettuce", 0.12), ("Cucumber", 0.08), ("Tomato", 0.1), ("Lemon", 0.03))),
    ("Grilled chicken", "Lunch", 18.0, (("Chicken breast", 0.22), ("Olive oil", 0.015), ("Paprika", 0.004), ("Garlic", 0.01))),
    ("Fish with lemon", "Lunch", 19.5, (("White fish fillet", 0.2), ("Lemon", 0.05), ("Parsley", 0.01), ("Olive oil", 0.015))),
    ("Lentil soup", "Lunch", 9.5, (("Lentils", 0.08), ("Onion", 0.04), ("Carrot", 0.04), ("Cumin", 0.002))),
    ("Rice pilaf", "Lunch", 8.5, (("Rice", 0.12), ("Onion", 0.03), ("Butter", 0.015))),
    ("Chicken couscous", "Dinner", 16.0, (("Couscous", 0.15), ("Chicken thigh", 0.18), ("Chickpeas", 0.05), ("Carrot", 0.04), ("Onion", 0.03))),
    ("Lamb tagine", "Dinner", 24.0, (("Lamb", 0.2), ("Onion", 0.06), ("Tomato", 0.08), ("Cumin", 0.003), ("Olive oil", 0.02))),
    ("Beef stew", "Dinner", 17.5, (("Beef chuck", 0.18), ("Potato", 0.15), ("Carrot", 0.06), ("Onion", 0.04))),
    ("Shrimp pasta", "Dinner", 21.0, (("Pasta", 0.12), ("Shrimp", 0.1), ("Garlic", 0.008), ("Cooking cream", 0.04))),
    ("Harissa chicken", "Dinner", 16.5, (("Chicken thigh", 0.2), ("Harissa paste", 0.02), ("Onion", 0.04), ("Tomato", 0.06))),
    ("Cheese omelette", "Breakfast", 8.0, (("Eggs", 2.0), ("Cheddar cheese", 0.03), ("Butter", 0.01))),
    ("Yogurt and bread", "Breakfast", 6.5, (("Plain yogurt", 0.15), ("Bread", 0.08), ("Sugar", 0.01))),
]

SALE_COUNT = 150
HISTORY_DAYS = 28
SEED = 20261112


def refuse_unless_development_database() -> None:
    url = settings.database_url
    print(f"Environment: {settings.app_env}")
    print(f"Database: {url}")
    print(f"Resolved from working directory: {BACKEND_ROOT}")
    if settings.app_env != "development":
        raise SystemExit("Refusing to seed because APP_ENV is not development.")
    if not url.startswith("sqlite") or not url.endswith("stockwise_integrated.db"):
        raise SystemExit("Refusing to seed because this is not the local stockwise_integrated.db file.")


def day_start(value: date) -> datetime:
    return datetime(value.year, value.month, value.day)


def main() -> None:
    refuse_unless_development_database()
    today = date.today()
    rng = random.Random(SEED)
    inserted = {
        "ingredients": 0,
        "services": 0,
        "plats": 0,
        "recettes": 0,
        "details_recettes": 0,
        "stocks": 0,
        "mouvements_stock": 0,
        "lots": 0,
        "ventes": 0,
        "details_ventes": 0,
        "consommations": 0,
    }
    db = SessionLocal()
    try:
        ingredients = seed_ingredients(db, inserted)
        services = seed_services(db, inserted)
        dishes = seed_dishes(db, ingredients, services, inserted)
        seed_stock_and_lots(db, ingredients, today, inserted)
        seed_sales(db, dishes, services, today, rng, inserted)
        seed_consumption(db, ingredients, services, today, rng, inserted)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print("Inserted:")
    for table, count in inserted.items():
        print(f"  {table}: {count}")


def seed_ingredients(db, inserted) -> dict[str, Ingredient]:
    found = {}
    for name, unit, category, minimum, _quantity in INGREDIENTS:
        current = db.query(Ingredient).filter(Ingredient.name == name).one_or_none()
        if current is None:
            current = Ingredient(
                name=name,
                description=f"{category} ingredient",
                category=category,
                unit_of_measure=unit,
                min_threshold=minimum,
                created_at=datetime.utcnow() - timedelta(days=90),
            )
            db.add(current)
            db.flush()
            inserted["ingredients"] += 1
        found[name] = current
    return found


def seed_services(db, inserted) -> dict[str, Service]:
    found = {}
    for name, description in SERVICES:
        current = db.query(Service).filter(Service.name == name).one_or_none()
        if current is None:
            current = Service(name=name, description=description)
            db.add(current)
            db.flush()
            inserted["services"] += 1
        found[name] = current
    return found


def seed_dishes(db, ingredients, services, inserted) -> list[Plat]:
    dishes = []
    for name, service_name, price, lines in DISHES:
        dish = db.query(Plat).filter(Plat.name == name).one_or_none()
        if dish is None:
            dish = Plat(
                name=name,
                description=name,
                price=price,
                service_id=services[service_name].id,
                is_available=True,
            )
            db.add(dish)
            db.flush()
            inserted["plats"] += 1
        recipe = db.query(Recipe).filter(Recipe.plat_id == dish.id).one_or_none()
        if recipe is None:
            recipe = Recipe(plat_id=dish.id, name=f"Recette {name}")
            db.add(recipe)
            db.flush()
            inserted["recettes"] += 1
            for ingredient_name, quantity in lines:
                ingredient = ingredients[ingredient_name]
                db.add(
                    RecipeDetail(
                        recipe_id=recipe.id,
                        ingredient_id=ingredient.id,
                        quantity_required=quantity,
                        unit_of_measure=ingredient.unit_of_measure,
                    )
                )
                inserted["details_recettes"] += 1
        dishes.append(dish)
    return dishes


def seed_stock_and_lots(db, ingredients, today: date, inserted) -> None:
    for name, _unit, _category, minimum, quantity in INGREDIENTS:
        ingredient = ingredients[name]
        stock = db.query(Stock).filter(Stock.ingredient_id == ingredient.id).one_or_none()
        if stock is None:
            if quantity < 0:
                raise RuntimeError(f"Refusing a negative stock for {name}.")
            stock = Stock(
                ingredient_id=ingredient.id,
                quantity=quantity,
                updated_at=day_start(today - timedelta(days=6)),
            )
            db.add(stock)
            db.flush()
            inserted["stocks"] += 1
            used = round(max(quantity * 0.35, 0.2 if ingredient.unit_of_measure != "unit" else 4), 2)
            received = round(quantity + used, 2)
            db.add(
                StockMovement(
                    ingredient_id=ingredient.id,
                    stock_id=stock.id,
                    movement_type="entry",
                    quantity=received,
                    movement_date=day_start(today - timedelta(days=21)),
                    reason="seed:opening delivery",
                )
            )
            db.add(
                StockMovement(
                    ingredient_id=ingredient.id,
                    stock_id=stock.id,
                    movement_type="exit",
                    quantity=used,
                    movement_date=day_start(today - timedelta(days=6)),
                    reason="seed:kitchen use",
                )
            )
            inserted["mouvements_stock"] += 2
        if db.query(Lot).filter(Lot.ingredient_id == ingredient.id).count() == 0:
            soon = name in EXPIRING_SOON
            expired = name in ALREADY_EXPIRED
            first_expiry = today + timedelta(days=4 if soon else 28)
            second_expiry = today - timedelta(days=4) if expired else today + timedelta(days=70)
            db.add(
                Lot(
                    ingredient_id=ingredient.id,
                    quantity=round(max(quantity * 0.55, 0.4), 2),
                    received_date=day_start(today - timedelta(days=8)),
                    expiration_date=day_start(first_expiry),
                    status="active",
                    supplier="Marche Central",
                )
            )
            db.add(
                Lot(
                    ingredient_id=ingredient.id,
                    quantity=round(max(quantity * 0.35, 0.3), 2),
                    received_date=day_start(today - timedelta(days=18)),
                    expiration_date=day_start(second_expiry),
                    status="active",
                    supplier="Ferme Atlas",
                )
            )
            inserted["lots"] += 2
        if minimum < 0:
            raise RuntimeError(name)


def seed_sales(db, dishes, services, today: date, rng: random.Random, inserted) -> None:
    by_service: dict[int, list[Plat]] = {}
    for dish in dishes:
        by_service.setdefault(dish.service_id, []).append(dish)
    for number in range(1, SALE_COUNT + 1):
        note = f"seed:{number:03d}"
        if db.query(Sale).filter(Sale.note == note).one_or_none() is not None:
            continue
        service = services[rng.choice(("Lunch", "Lunch", "Dinner", "Dinner", "Breakfast"))]
        choices = by_service.get(service.id) or dishes
        line_count = rng.randint(1, min(3, len(choices)))
        selected = rng.sample(choices, line_count)
        sale = Sale(
            sale_date=day_start(today - timedelta(days=rng.randint(1, 45))) + timedelta(hours=rng.choice((12, 19, 8))),
            service_id=service.id,
            total_amount=0,
            note=note,
        )
        db.add(sale)
        db.flush()
        total = 0.0
        for dish in selected:
            quantity = float(rng.randint(1, 6))
            line_total = round(quantity * dish.price, 2)
            total += line_total
            db.add(
                SaleDetail(
                    sale_id=sale.id,
                    plat_id=dish.id,
                    service_id=service.id,
                    quantity_sold=quantity,
                    unit_price=dish.price,
                    total_amount=line_total,
                )
            )
            inserted["details_ventes"] += 1
        sale.total_amount = round(total, 2)
        inserted["ventes"] += 1


def seed_consumption(db, ingredients, services, today: date, rng: random.Random, inserted) -> None:
    del rng
    lunch = services["Lunch"]
    already = single_day_keys(db)
    bases = {
        "kg": 1.4,
        "L": 0.8,
        "unit": 18.0,
    }
    for offset in range(HISTORY_DAYS, 0, -1):
        current_day = today - timedelta(days=offset)
        for index, (name, unit, _category, _minimum, _quantity) in enumerate(INGREDIENTS):
            ingredient = ingredients[name]
            key = (ingredient.id, current_day)
            if key in already:
                continue
            wave = 0.85 + 0.2 * ((index + offset) % 5) / 4
            real = round(bases[unit] * wave, 3)
            theoretical = round(real * 0.96, 3)
            moment = day_start(current_day)
            db.add(
                Consumption(
                    ingredient_id=ingredient.id,
                    service_id=lunch.id,
                    period_start=moment,
                    period_end=moment,
                    theoretical_quantity=theoretical,
                    real_quantity=real,
                    deviation=round(real - theoretical, 3),
                    unit_of_measure=ingredient.unit_of_measure,
                    created_at=moment,
                )
            )
            already.add(key)
            inserted["consommations"] += 1


def single_day_keys(db) -> set[tuple[int, date]]:
    keys = set()
    rows = db.query(Consumption.ingredient_id, Consumption.period_start, Consumption.period_end).all()
    for ingredient_id, period_start, period_end in rows:
        if period_start.date() == period_end.date():
            keys.add((ingredient_id, period_start.date()))
    return keys


if __name__ == "__main__":
    main()
