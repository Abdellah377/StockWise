import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

os.environ["APP_ENV"] = "testing"
SQLALCHEMY_DATABASE_URL = os.environ["DATABASE_URL"]
_test_database_path = SQLALCHEMY_DATABASE_URL.removeprefix("sqlite:///")

from app.database import Base, engine as application_engine, get_db
from app.main import app

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=NullPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


@pytest.fixture(scope="session", autouse=True)
def _remove_disposable_test_database():
    yield
    engine.dispose()
    application_engine.dispose()
    from pathlib import Path

    Path(_test_database_path).unlink(missing_ok=True)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ingredient_lifecycle():
    unique_name = f"Poulet-{uuid.uuid4().hex[:6]}"
    payload = {"name": unique_name, "description": "Poulet", "category": "viande", "unit_of_measure": "kg", "min_threshold": 1.0}
    create = client.post("/api/ingredients", json=payload)
    assert create.status_code == 200, create.text
    ingredient_id = create.json()["id"]
    got = client.get(f"/api/ingredients/{ingredient_id}")
    assert got.status_code == 200
    update = client.put(f"/api/ingredients/{ingredient_id}", json={"min_threshold": 3.0})
    assert update.status_code == 200
    assert update.json()["min_threshold"] == 3.0
    delete = client.delete(f"/api/ingredients/{ingredient_id}")
    assert delete.status_code == 200


def test_stock_negative_prevention():
    unique_name = f"Tomates-{uuid.uuid4().hex[:6]}"
    ingredient = client.post("/api/ingredients", json={"name": unique_name, "category": "legume", "unit_of_measure": "kg", "min_threshold": 2.0})
    ingredient_id = ingredient.json()["id"]
    client.post("/api/stocks/entrees", json={"ingredient_id": ingredient_id, "quantity": 5.0})
    response = client.post("/api/stocks/sorties", json={"ingredient_id": ingredient_id, "quantity": 10.0})
    assert response.status_code == 400


def test_recipe_and_sale_flow():
    service_name = f"Burger-{uuid.uuid4().hex[:6]}"
    service = client.post("/api/services", json={"name": service_name, "description": "Service burger"})
    service_id = service.json()["id"]
    ingredient1 = client.post("/api/ingredients", json={"name": f"Pain-{uuid.uuid4().hex[:6]}", "unit_of_measure": "unit", "min_threshold": 1.0})
    ingredient2 = client.post("/api/ingredients", json={"name": f"Steak-{uuid.uuid4().hex[:6]}", "unit_of_measure": "kg", "min_threshold": 0.5})
    plat_name = f"Burger-{uuid.uuid4().hex[:6]}"
    plat = client.post("/api/plats", json={"name": plat_name, "description": "Burger maison", "price": 12.0, "service_id": service_id, "is_available": True})
    plat_id = plat.json()["id"]
    recipe = client.post(
        "/api/recettes",
        json={
            "plat_id": plat_id,
            "name": f"Burger recette {uuid.uuid4().hex[:6]}",
            "details": [
                {"ingredient_id": ingredient1.json()["id"], "quantity_required": 2, "unit_of_measure": "unit"},
                {"ingredient_id": ingredient2.json()["id"], "quantity_required": 0.2, "unit_of_measure": "kg"},
            ],
        },
    )
    assert recipe.status_code == 200

    sale = client.post(
        "/api/ventes",
        json={
            "service_id": service_id,
            "details": [{"plat_id": plat_id, "service_id": service_id, "quantity_sold": 5, "unit_price": 12.0}],
        },
    )
    assert sale.status_code == 200
    assert sale.json()["total_amount"] == 60.0


def test_ai_services_unavailable():
    response = client.post("/api/predictions", json={"ingredient_id": 1, "prediction_period": "7d", "predicted_quantity": 100.0})
    assert response.status_code in (200, 503)

    response = client.post("/api/optimisations", json={"ingredient_id": 1, "period": "7d", "predicted_required_quantity": 5.0, "available_quantity": 2.0})
    assert response.status_code in (200, 503)
