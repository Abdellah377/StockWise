from __future__ import annotations
from datetime import datetime
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.repositories.stock_repository import StockRepository
from app.repositories.ingredient_repository import IngredientRepository

class InventoryService:
    def __init__(self, db: Session):
        self.db = db
        self.stock_repo = StockRepository(db)
        self.ingredient_repo = IngredientRepository(db)

    def add_stock(self, ingredient_id: int, quantity: float, reason: str = "manual"):
        if quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be positive")
        ingredient = self.ingredient_repo.get_by_id(ingredient_id)
        if not ingredient:
            raise HTTPException(status_code=404, detail="Ingredient not found")
        current = self.stock_repo.get_by_ingredient_id(ingredient_id)
        new_quantity = (current.quantity if current else 0.0) + quantity
        stock = self.stock_repo.save_stock(ingredient_id, new_quantity)
        self.stock_repo.add_movement(
            ingredient_id=ingredient_id,
            stock_id=stock.id,
            movement_type="entry",
            quantity=quantity,
            movement_date=datetime.utcnow(),
            reason=reason,
        )
        return stock

    def remove_stock(self, ingredient_id: int, quantity: float, reason: str = "manual"):
        if quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity must be positive")
        current = self.stock_repo.get_by_ingredient_id(ingredient_id)
        if current is None or current.quantity < quantity:
            raise HTTPException(status_code=400, detail="Insufficient stock available")
        new_quantity = current.quantity - quantity
        self.stock_repo.save_stock(ingredient_id, new_quantity)
        self.stock_repo.add_movement(
            ingredient_id=ingredient_id,
            stock_id=current.id,
            movement_type="exit",
            quantity=quantity,
            movement_date=datetime.utcnow(),
            reason=reason,
        )
        return self.stock_repo.get_by_ingredient_id(ingredient_id)

    def list_stock(self):
        return self.stock_repo.get_all()

    def list_movements(self):
        return self.stock_repo.get_movement_history()

    def check_available(self, ingredient_id: int, required_quantity: float):
        stock = self.stock_repo.get_by_ingredient_id(ingredient_id)
        if not stock:
            return False
        return stock.quantity >= required_quantity

    def low_stock(self):
        reported = []
        seen = set()
        for stock in self.stock_repo.get_low_stock():
            ingredient = stock.ingredient
            seen.add(stock.ingredient_id)
            reported.append(self._alert(stock.ingredient_id, stock.quantity, ingredient, stock.id, True))
        for ingredient in self.ingredient_repo.get_all():
            if ingredient.id in seen or ingredient.min_threshold <= 0:
                continue
            if self.stock_repo.get_by_ingredient_id(ingredient.id) is None:
                reported.append(self._alert(ingredient.id, 0.0, ingredient, None, False))
        return reported

    def _alert(self, ingredient_id, quantity, ingredient, stock_id, stock_record):
        return {
            "id": stock_id,
            "ingredient_id": ingredient_id,
            "ingredient_name": ingredient.name if ingredient else None,
            "quantity": quantity,
            "min_threshold": ingredient.min_threshold if ingredient else None,
            "unit_of_measure": ingredient.unit_of_measure if ingredient else None,
            "stock_record": stock_record,
        }

