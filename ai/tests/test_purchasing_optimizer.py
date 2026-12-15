"""Tests for the seven-day purchasing rules. No AI models are loaded."""

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from purchasing_optimizer import recommend_purchase


START = date(2026, 11, 11)  # Wednesday


def dates(count=7):
    return [START + timedelta(days=offset) for offset in range(count)]


def forecast(product_id, unit, quantities, name="Tomato", category="Vegetables"):
    return {
        "product_id": product_id,
        "product_name": name,
        "unit": unit,
        "category": category,
        "daily_predictions": [
            {"date": day.isoformat(), "quantity": quantity}
            for day, quantity in zip(dates(), quantities)
        ],
    }


def supplier(name, price, lead_time, product_id="ING001", unit="kg"):
    return {
        "supplier_id": name,
        "supplier_name": name,
        "product_id": product_id,
        "unit": unit,
        "unit_price": price,
        "lead_time_days": lead_time,
    }


def config(safety=0, closed=None):
    return {
        "planning_start_date": START.isoformat(),
        "horizon_days": 7,
        "safety_stock": safety,
        "closed_weekdays": closed or [],
    }


class PurchasingOptimizerTests(unittest.TestCase):
    def test_enough_inventory_means_no_purchase(self):
        result = recommend_purchase(
            forecast("ING001", "kg", [2, 2, 2, 2, 2, 2, 2]),
            {"product_id": "ING001", "unit": "kg", "quantity": 20},
            [],
            [supplier("Supplier A", 12, 1)],
            config(safety=1),
        )
        self.assertFalse(result["recommendation"]["purchase_needed"])
        self.assertEqual(result["required_quantity"], 0)
        self.assertEqual(result["recommendation"]["estimated_total_cost"], 0)

    def test_insufficient_inventory_keeps_the_decimal_quantity(self):
        result = recommend_purchase(
            forecast("ING001", "kg", [3, 3, 3, 3, 3, 3, 2], name="Tomatoes"),
            {"product_id": "ING001", "unit": "kg", "quantity": 8},
            [
                {
                    "product_id": "ING001",
                    "unit": "kg",
                    "quantity": 4.5,
                    "expected_arrival_date": START.isoformat(),
                    "status": "ordered",
                }
            ],
            [supplier("Supplier A", 12, 1)],
            config(safety=1),
        )
        self.assertTrue(result["recommendation"]["purchase_needed"])
        self.assertEqual(result["weekly_predicted_demand"], 20)
        self.assertEqual(result["usable_inventory"], 8)
        self.assertEqual(result["eligible_incoming_quantity"], 4.5)
        self.assertEqual(result["required_quantity"], 8.5)
        self.assertEqual(result["recommendation"]["quantity"], 8.5)
        self.assertEqual(result["recommendation"]["supplier"], "Supplier A")
        self.assertEqual(result["recommendation"]["estimated_total_cost"], 102)
        self.assertEqual(result["recommendation"]["expected_delivery_date"], "2026-11-12")
        self.assertNotIn("package", result["explanation"].lower())

    def test_missing_supplier_still_returns_the_buy_quantity(self):
        result = recommend_purchase(
            forecast("ING001", "kg", [3, 3, 3, 3, 3, 3, 2], name="Eggs"),
            {"product_id": "ING001", "unit": "kg", "quantity": 8},
            [],
            [],
            config(safety=1),
        )
        self.assertTrue(result["recommendation"]["purchase_needed"])
        self.assertEqual(result["weekly_predicted_demand"], 20)
        self.assertEqual(result["usable_inventory"], 8)
        self.assertEqual(result["required_quantity"], 13)
        self.assertIsNone(result["recommendation"]["supplier"])
        self.assertIsNone(result["recommendation"]["estimated_total_cost"])
        combined = " ".join(result["warnings"]) + " " + result["explanation"]
        self.assertNotIn("no supplier can deliver", combined.lower())
        self.assertIn("Buy 13 kg", result["explanation"])

    def test_incoming_delivery_is_counted_when_it_arrives_in_time(self):
        without_delivery = recommend_purchase(
            forecast("ING001", "kg", [3, 3, 3, 3, 3, 3, 2]),
            {"product_id": "ING001", "unit": "kg", "quantity": 8},
            [
                {
                    "product_id": "ING001",
                    "unit": "kg",
                    "quantity": 4.5,
                    "expected_arrival_date": START.isoformat(),
                    "status": "cancelled",
                }
            ],
            [supplier("Supplier A", 12, 1)],
            config(safety=1),
        )
        with_delivery = recommend_purchase(
            forecast("ING001", "kg", [3, 3, 3, 3, 3, 3, 2]),
            {"product_id": "ING001", "unit": "kg", "quantity": 8},
            [
                {
                    "product_id": "ING001",
                    "unit": "kg",
                    "quantity": 4.5,
                    "expected_arrival_date": START.isoformat(),
                    "status": "confirmed",
                },
                {
                    "product_id": "ING001",
                    "unit": "kg",
                    "quantity": 100,
                    "expected_arrival_date": START.isoformat(),
                    "status": "received",
                },
            ],
            [supplier("Supplier A", 12, 1)],
            config(safety=1),
        )
        self.assertEqual(without_delivery["required_quantity"], 13)
        self.assertEqual(with_delivery["required_quantity"], 8.5)
        self.assertEqual(with_delivery["eligible_incoming_quantity"], 4.5)

    def test_late_incoming_delivery_does_not_cover_earlier_demand(self):
        # 2 kg on hand, 5 kg demanded on day 1, then 1 kg per day.
        # 10 kg arrives only on the last day.
        quantities = [5, 1, 1, 1, 1, 1, 1]
        result = recommend_purchase(
            forecast("ING001", "kg", quantities),
            {"product_id": "ING001", "unit": "kg", "quantity": 2},
            [
                {
                    "product_id": "ING001",
                    "unit": "kg",
                    "quantity": 10,
                    "expected_arrival_date": dates()[-1].isoformat(),
                    "status": "in_transit",
                }
            ],
            [supplier("Supplier A", 4, 0)],
            config(safety=0),
        )
        # Days before the last delivery are short by 3 + 1 + 1 + 1 + 1 + 1 = 8.
        # The last day is covered by the incoming 10 kg.
        self.assertEqual(result["required_quantity"], 8)
        self.assertGreater(result["daily_projection"][0]["shortage"], 0)
        self.assertEqual(result["daily_projection"][-1]["shortage"], 0)
        self.assertEqual(result["recommendation"]["expected_delivery_date"], START.isoformat())

    def test_fast_supplier_beats_a_cheaper_supplier_who_arrives_too_late(self):
        # Demand starts on day 3. Fast Co arrives the next day and can cover it.
        # Cheap Co arrives on day 6, after the shortage has already started.
        result = recommend_purchase(
            forecast("ING001", "kg", [0, 0, 4, 4, 0, 0, 0]),
            {"product_id": "ING001", "unit": "kg", "quantity": 0},
            [],
            [
                supplier("Fast Co", 10, 1),
                supplier("Cheap Co", 6, 5),
            ],
            config(safety=0),
        )
        self.assertEqual(result["recommendation"]["supplier"], "Fast Co")
        self.assertEqual(result["recommendation"]["estimated_unit_price"], 10)
        self.assertEqual(result["required_quantity"], 8)
        self.assertEqual(result["recommendation"]["expected_delivery_date"], "2026-11-12")

    def test_official_expiration_removes_stock_during_the_week(self):
        # 10 kg can be used on Nov 11 and Nov 12 only. Expiry date Nov 13.
        result = recommend_purchase(
            forecast("ING001", "kg", [2, 2, 2, 2, 2, 2, 2]),
            {
                "product_id": "ING001",
                "unit": "kg",
                "batches": [
                    {"quantity": 10, "official_expiry_date": "2026-11-13"},
                ],
            },
            [],
            [supplier("Supplier A", 5, 0)],
            config(safety=0),
        )
        self.assertEqual(result["usable_inventory"], 10)
        self.assertEqual(result["daily_projection"][0]["shortage"], 0)
        self.assertEqual(result["daily_projection"][1]["shortage"], 0)
        self.assertEqual(result["daily_projection"][2]["expired_removed"], 6)
        self.assertEqual(result["required_quantity"], 10)
        self.assertTrue(any("official expiration" in warning for warning in result["warnings"]))

    def test_quality_life_prediction_warns_without_discarding_stock(self):
        result = recommend_purchase(
            forecast("ING012", "kg", [1, 1, 1, 1, 1, 1, 1], name="Parsley", category="Herbs"),
            {
                "product_id": "ING012",
                "unit": "kg",
                "batches": [
                    {
                        "quantity": 10,
                        "official_expiry_date": "2026-11-30",
                        "predicted_remaining_days": 2,
                        "assessment_date": START.isoformat(),
                        "estimate_source": "xgboost",
                    }
                ],
            },
            [],
            [supplier("Supplier A", 9, 1, product_id="ING012")],
            config(safety=0),
        )
        self.assertFalse(result["recommendation"]["purchase_needed"])
        self.assertEqual(result["usable_inventory"], 10)
        self.assertTrue(any("Advisory only" in warning for warning in result["warnings"]))
        self.assertTrue(any("not an official expiration" in warning for warning in result["warnings"]))

    def test_pieces_round_up_to_a_whole_number(self):
        result = recommend_purchase(
            forecast("ING021", "pieces", [2, 2, 2, 2, 1.5, 1, 0], name="Eggs", category="Dairy & Eggs"),
            {"product_id": "ING021", "unit": "pieces", "quantity": 3},
            [],
            [supplier("Egg Farm", 1.5, 0, product_id="ING021", unit="pieces")],
            config(safety=0),
        )
        # Demand 10.5 - inventory 3 = 7.5, rounded up to 8 pieces.
        self.assertEqual(result["required_quantity"], 8)
        self.assertIsInstance(result["recommendation"]["quantity"], int)
        self.assertEqual(result["recommendation"]["estimated_total_cost"], 12)
        self.assertIn("rounded up", result["explanation"])

    def test_closure_day_has_zero_demand(self):
        result = recommend_purchase(
            forecast("ING001", "kg", [5, 5, 5, 5, 5, 5, 5]),
            {"product_id": "ING001", "unit": "kg", "quantity": 0},
            [],
            [supplier("Supplier A", 2, 0)],
            config(safety=0, closed=[1]),
        )
        tuesday = result["daily_projection"][6]
        self.assertEqual(tuesday["date"], "2026-11-17")
        self.assertEqual(tuesday["demand"], 0)
        self.assertEqual(result["weekly_predicted_demand"], 30)
        self.assertEqual(result["required_quantity"], 30)

    def test_no_supplier_can_prevent_an_early_shortage(self):
        result = recommend_purchase(
            forecast("ING001", "kg", [4, 4, 4, 1, 1, 1, 1]),
            {"product_id": "ING001", "unit": "kg", "quantity": 0},
            [],
            [supplier("Slow Co", 3, 2)],
            config(safety=0),
        )
        self.assertTrue(result["recommendation"]["purchase_needed"])
        self.assertEqual(result["recommendation"]["expected_delivery_date"], "2026-11-13")
        self.assertEqual(result["daily_projection"][0]["shortage"], 4)
        self.assertEqual(result["daily_projection"][1]["shortage"], 4)
        # From Nov 13 onward the uncovered demand is 4 + 1 + 1 + 1 + 1 = 8.
        self.assertEqual(result["required_quantity"], 8)
        self.assertTrue(any("remains short" in warning for warning in result["warnings"]))

    def test_rejects_a_unit_mismatch(self):
        with self.assertRaises(ValueError):
            recommend_purchase(
                forecast("ING001", "kg", [1, 0, 0, 0, 0, 0, 0]),
                {"product_id": "ING001", "unit": "L", "quantity": 0},
                [],
                [],
                config(),
            )


if __name__ == "__main__":
    unittest.main()
