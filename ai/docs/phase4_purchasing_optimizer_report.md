# Phase 4 — Purchasing optimizer

The optimizer turns a seven-day demand forecast into one purchase recommendation per ingredient. It is ordinary Python. It does not train or call the LSTM or the XGBoost model, and it does not create a purchase order. A manager still has to approve the recommendation.

There are no supplier pack sizes. A result of 8.5 kg is an order for 8.5 kg. Pieces are the only unit that is rounded, and only upward to the next whole piece, because a fraction of an egg cannot be ordered.

## Inputs

`recommend_purchase(demand_forecast, inventory, incoming_deliveries, suppliers, config)`

| Input | What it contains |
| --- | --- |
| Demand forecast | Product id, unit, and seven daily quantities. This is the LSTM output, passed in as data. |
| Inventory | On-hand quantity, or batches with an official expiry date. A predicted remaining life can be attached to a batch. |
| Incoming deliveries | Quantity, arrival date, and status. Counted statuses are `ordered`, `confirmed`, `in_transit`, and `outstanding`. Cancelled, draft, and received orders are ignored. |
| Suppliers | Price per inventory unit and lead time in days. No pack size. |
| Config | Planning start date, a horizon of 7 days, optional safety stock, and optional closure weekdays (Monday = 0). |

An overdue outstanding delivery is treated as available on the first planning day. A delivery after the seventh day is not counted in this week.

## Calculation

The week is simulated one day at a time, before any new purchase is added.

1. Add deliveries that arrive that morning.
2. Remove batches whose official expiry date is that day or earlier. The last usable day is the day before the expiry date.
3. Subtract that day's predicted consumption. If several batches exist, the one with the earliest official expiry is used first. Stock with no official date is used last.
4. Record any shortage and the stock left at the end of the day.

A configured closure weekday sets that day's demand to zero even if the forecast is positive.

The new purchase is a single delivery. Its quantity is:

```text
shortages on and after the arrival date
+ max(0, safety stock - stock left after the last day)
```

Shortages before the supplier can arrive are not added to the order. Buying more on a later day cannot feed those earlier days. The order is never negative.

When every incoming delivery is available before the first shortage and nothing expires, this matches the simple balance:

```text
weekly demand + safety stock - usable inventory - eligible incoming stock
```

The tomato example is that case: `20 + 1 - 8 - 4.5 = 8.5 kg`.

## Supplier and quality life

The order is placed on the planning start date. A supplier arrives `lead_time_days` later, before that day's consumption.

Among suppliers who arrive on or before the first day stock runs short, the lowest unit price is chosen. If none can arrive in time, the earliest arrival inside the week is chosen and the early shortage is reported. If nobody can arrive inside the week, no purchase is recommended.

Cost is quantity times the price per unit.

Official expiry changes the stock projection. A predicted quality-life date does not. For vegetables, meat, seafood, herbs, dairy, and bread, the caller attaches the XGBoost estimate. For long-life ingredients, the caller attaches the historical-mean fallback and sets `estimate_source` to `historical_mean`. If that estimate falls inside the week, the result includes an advisory warning. The warning says the figure is not an official expiration date and must not extend a known use-by date. The stock stays in the usable quantity.

## Sample recommendation

`examples/purchasing_example.py` passes an LSTM-shaped forecast and an XGBoost-shaped batch estimate into the optimizer. The models themselves are not loaded.

```json
{
  "product_id": "ING001",
  "ingredient": "Tomatoes",
  "unit": "kg",
  "weekly_predicted_demand": 20.0,
  "usable_inventory": 8.0,
  "eligible_incoming_quantity": 4.5,
  "safety_stock": 1.0,
  "required_quantity": 8.5,
  "recommendation": {
    "purchase_needed": true,
    "quantity": 8.5,
    "unit": "kg",
    "supplier": "Supplier A",
    "estimated_unit_price": 12.0,
    "estimated_total_cost": 102.0,
    "expected_delivery_date": "2026-11-12"
  }
}
```

The first shortage in that week is 15 November. Supplier A arrives on 12 November, which is in time. The attached quality estimate through 15 November produces an advisory warning and does not remove the 8 kg already in stock.

## Tests

`python tests/test_purchasing_optimizer.py` — 11 tests, all passed.

| Test | Result |
| --- | --- |
| Enough inventory | No purchase |
| Short inventory | Exactly 8.5 kg, cost 102 |
| Incoming delivery in time | The 4.5 kg reduces the order; a cancelled order and a received order are ignored |
| Incoming delivery on the last day | Earlier shortages are still purchased; the late 10 kg is not treated as already on hand |
| Fast expensive supplier versus slow cheap supplier | The fast supplier is selected |
| Official expiry during the week | 6 kg is removed on the expiry date and replaced by a purchase |
| XGBoost quality-life warning | Stock is kept; the warning says it is not an official expiry |
| Pieces | A 7.5 piece gap becomes 8 pieces |
| Tuesday closure | That day's demand becomes 0, so weekly demand is 30 kg rather than 35 kg |
| Supplier lead time of 2 days | The first two days stay short; the order covers only the later 8 kg |
| Unit mismatch | The call is rejected |

## Limits

- One new purchase per ingredient per week. A second order is not scheduled.
- The optimizer does not look up prices, stock, or model predictions. The caller supplies them.
- Predicted quality life never discards food and never replaces an official date.
- Safety stock is the quantity that should remain after the seventh day, not a separate buffer on every day.
- The recommendation is not an order until a manager approves it.
