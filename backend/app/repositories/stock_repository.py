from __future__ import annotations
from sqlalchemy.orm import Session, contains_eager, joinedload
from app.models.ingredient import Ingredient
from app.models.stock import Stock, StockMovement

class StockRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all(self):
        return self.db.query(Stock).order_by(Stock.id).all()

    def get_by_ingredient_id(self, ingredient_id: int):
        return self.db.query(Stock).filter(Stock.ingredient_id == ingredient_id).first()

    def save_stock(self, ingredient_id: int, quantity: float):
        stock = self.get_by_ingredient_id(ingredient_id)
        if stock is None:
            stock = Stock(ingredient_id=ingredient_id, quantity=0.0)
            self.db.add(stock)
        stock.quantity = quantity
        self.db.commit()
        self.db.refresh(stock)
        return stock

    def add_movement(self, **data):
        move = StockMovement(**data)
        self.db.add(move)
        self.db.commit()
        self.db.refresh(move)
        return move

    def get_movement_history(self):
        return (
            self.db.query(StockMovement)
            .options(joinedload(StockMovement.ingredient))
            .order_by(StockMovement.movement_date.desc())
            .all()
        )

    def get_low_stock(self):
        return (
            self.db.query(Stock)
            .join(Stock.ingredient)
            .options(contains_eager(Stock.ingredient))
            .filter(Stock.quantity <= Ingredient.min_threshold)
            .order_by(Stock.ingredient_id)
            .all()
        )

    def check_available(self, ingredient_id: int, quantity: float):
        stock = self.get_by_ingredient_id(ingredient_id)
        return bool(stock is not None and stock.quantity >= quantity)
