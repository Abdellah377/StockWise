"""Show how model outputs are passed into the purchasing rules.

The models are not called here. In the application, predict_demand and
predict_remaining_shelf_life produce these dictionaries.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from purchasing_optimizer import recommend_purchase


# Shape returned by predict_demand. The numbers are the worked example:
# 20 kg of demand, spread across the week.
lstm_output = {
    "product_id": "ING001",
    "product_name": "Tomatoes",
    "unit": "kg",
    "forecast_start_date": "2026-11-11",
    "daily_predictions": [
        {"date": "2026-11-11", "quantity": 3.0},
        {"date": "2026-11-12", "quantity": 3.0},
        {"date": "2026-11-13", "quantity": 3.0},
        {"date": "2026-11-14", "quantity": 3.0},
        {"date": "2026-11-15", "quantity": 3.0},
        {"date": "2026-11-16", "quantity": 3.0},
        {"date": "2026-11-17", "quantity": 2.0},
    ],
    "weekly_total": 20.0,
    "model_version": "lstm-demand-v1",
}

# Shape returned by predict_remaining_shelf_life, then attached to a batch.
# The official expiry is later. The estimate must not discard the tomatoes.
xgboost_output = {
    "product_id": "ING001",
    "assessment_date": "2026-11-11",
    "predicted_remaining_days": 4.0,
    "estimated_quality_limit_date": "2026-11-15",
    "model_version": "xgboost-quality-v1",
    "prediction_type": "estimated_quality_life",
}

inventory = {
    "product_id": lstm_output["product_id"],
    "unit": lstm_output["unit"],
    "batches": [
        {
            "quantity": 8.0,
            "official_expiry_date": "2026-11-20",
            "predicted_remaining_days": xgboost_output["predicted_remaining_days"],
            "predicted_quality_limit_date": xgboost_output["estimated_quality_limit_date"],
            "assessment_date": xgboost_output["assessment_date"],
            "estimate_source": "xgboost",
        }
    ],
}

incoming = [
    {
        "product_id": "ING001",
        "unit": "kg",
        "quantity": 4.5,
        "expected_arrival_date": "2026-11-11",
        "status": "ordered",
    }
]

suppliers = [
    {
        "supplier_id": "SUP-A",
        "supplier_name": "Supplier A",
        "product_id": "ING001",
        "unit": "kg",
        "unit_price": 12.0,
        "lead_time_days": 1,
    }
]

config = {
    "planning_start_date": lstm_output["forecast_start_date"],
    "horizon_days": 7,
    "safety_stock": 1.0,
    "closed_weekdays": [],
}

recommendation = recommend_purchase(
    {
        "product_id": lstm_output["product_id"],
        "product_name": lstm_output["product_name"],
        "unit": lstm_output["unit"],
        "category": "Vegetables",
        "daily_predictions": lstm_output["daily_predictions"],
    },
    inventory,
    incoming,
    suppliers,
    config,
)

print(json.dumps({key: value for key, value in recommendation.items() if key != "daily_projection"}, indent=2))
