from __future__ import annotations

from sqlalchemy.orm import Session, joinedload

from app.models.stock import Stock
from app.repositories.consommation_repository import ConsommationRepository
from app.repositories.lot_repository import LotRepository
from app.services.inventory_service import InventoryService

class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db
        self.consumption_repo = ConsommationRepository(db)
        self.lot_repo = LotRepository(db)

    def dashboard(self):
        rows = self.consumption_repo.get_all()
        return {
            "consumption_by_unit": self.group_by_unit(rows),
            "low_stock": InventoryService(self.db).low_stock(),
            "lots_expiring": [self.lot_brief(lot) for lot in self.lot_repo.expiring_soon()],
            "note": "Quantities stay in their own unit. Kilograms, liters, and pieces are not added together.",
        }

    def consumption_records(self):
        return [self.consumption_brief(item) for item in self.consumption_repo.get_all()]

    def consumption_by_service(self):
        return self._group(
            self.consumption_repo.get_all(),
            lambda item: (item.service_id, item.unit_of_measure),
            lambda item: {"service_id": item.service_id},
        )

    def consumption_by_ingredient(self):
        return self._group(
            self.consumption_repo.get_all(),
            lambda item: (item.ingredient_id, item.unit_of_measure),
            lambda item: {"ingredient_id": item.ingredient_id},
        )

    def gaps(self):
        return self.consumption_by_ingredient()

    def stock_summary(self):
        rows = self.db.query(Stock).options(joinedload(Stock.ingredient)).order_by(Stock.id).all()
        return [
            {
                "id": stock.id,
                "ingredient_id": stock.ingredient_id,
                "ingredient_name": stock.ingredient.name if stock.ingredient else None,
                "unit_of_measure": stock.ingredient.unit_of_measure if stock.ingredient else None,
                "quantity": stock.quantity,
                "min_threshold": stock.ingredient.min_threshold if stock.ingredient else None,
            }
            for stock in rows
        ]

    def alerts(self):
        return {
            "low_stock": InventoryService(self.db).low_stock(),
            "expired_lots": [self.lot_brief(lot) for lot in self.lot_repo.expired()],
            "lots_expiring_within_7_days": [self.lot_brief(lot) for lot in self.lot_repo.expiring_soon()],
        }

    @staticmethod
    def group_by_unit(rows):
        return AnalyticsService._group(rows, lambda item: item.unit_of_measure, lambda item: {})

    @staticmethod
    def _group(rows, key_fn, extras):
        grouped = {}
        for item in rows:
            key = key_fn(item)
            if key not in grouped:
                grouped[key] = {
                    "unit_of_measure": item.unit_of_measure,
                    "theoretical_quantity": 0.0,
                    "real_quantity": 0.0,
                    "deviation": 0.0,
                    "records": 0,
                    **extras(item),
                }
            bucket = grouped[key]
            bucket["theoretical_quantity"] += float(item.theoretical_quantity or 0)
            bucket["real_quantity"] += float(item.real_quantity or 0)
            bucket["deviation"] += float(item.deviation or 0)
            bucket["records"] += 1
        return list(grouped.values())

    @staticmethod
    def consumption_brief(item):
        return {
            "id": item.id,
            "ingredient_id": item.ingredient_id,
            "plat_id": item.plat_id,
            "service_id": item.service_id,
            "theoretical_quantity": item.theoretical_quantity,
            "real_quantity": item.real_quantity,
            "deviation": item.deviation,
            "unit_of_measure": item.unit_of_measure,
            "period_start": item.period_start.isoformat() if item.period_start else None,
            "period_end": item.period_end.isoformat() if item.period_end else None,
        }

    @staticmethod
    def lot_brief(lot):
        ingredient = lot.ingredient
        return {
            "id": lot.id,
            "ingredient_id": lot.ingredient_id,
            "ingredient_name": ingredient.name if ingredient else None,
            "unit_of_measure": ingredient.unit_of_measure if ingredient else None,
            "quantity": lot.quantity,
            "expiration_date": lot.expiration_date.isoformat() if lot.expiration_date else None,
            "estimated_limit_date": lot.estimated_limit_date.isoformat() if lot.estimated_limit_date else None,
            "status": lot.status,
            "supplier": lot.supplier,
        }
