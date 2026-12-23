> **Historical note:** this report describes the retired 28-day LSTM. V6 is now the only demand model. See `docs/v6_migration.md`.

# Phase 2 — LSTM demand forecasting

The LSTM forecasts the next seven days of consumption for one ingredient. It does not decide purchase quantities. A later optimizer will combine these daily forecasts with inventory, usable life, and supplier lead times.

The series are simulated. The scores below measure performance on this simulated restaurant, not on a live service.

## 1. What the network sees

Each training example belongs to one ingredient.

- Input: the previous 28 daily quantities, after that ingredient's own scaling.
- Output: seven quantities, one for each of the next seven days, produced together. The model does not feed a one-day prediction back in as the next input.
- Weekly demand is the sum of those seven days, in the ingredient's own unit.

Tensor shapes for one batch:

| Tensor | Shape | Meaning |
| --- | --- | --- |
| LSTM input | `(batch, 28, 1)` | Scaled consumption |
| Final LSTM state | `(batch, 64)` | Summary of the 28 days |
| Ingredient embedding | `(batch, 8)` | Which ingredient this is |
| Combined vector | `(batch, 72)` | State and embedding joined |
| Output | `(batch, 7)` | Scaled forecast |

One shared network is used for all 41 ingredients. Separate networks would repeat the same weekly pattern 41 times. The embedding lets the shared network keep a small ingredient-specific adjustment. Sequences are never built by placing two ingredients one after another.

## 2. Scaling

Eggs average about 50 pieces. Cumin averages about 0.1 kg. The loss is computed on z-scores so eggs do not dominate the gradient.

For each ingredient, the mean and the standard deviation are computed only from daily quantities in 2022 and 2023. Validation and test days are not included. At prediction time the network output is multiplied by that standard deviation and shifted by that mean, which returns kilograms, liters, or pieces. Negative outputs are then clipped to zero.

## 3. Splits and leakage

A window is kept only when all seven target days fall inside one period.

| Split | Target dates | Forecast origins | Windows |
| --- | --- | --- | --- |
| Train | 2022-01-01 to 2023-12-31 | 2022-01-29 to 2023-12-25 | 28,536 |
| Validation | 2024-01-01 to 2024-12-31 | 2024-01-01 to 2024-12-25 | 14,760 |
| Test | 2025-01-01 to 2025-12-31 | 2025-01-01 to 2025-12-25 | 14,719 |

The 28 input days may come from the previous period, because a manager would already know them. Windows that would cross from one year into the next are dropped. Training windows are shuffled after they are built. The time order is not shuffled before that.

The model does not receive future customer counts, future consumption, prices, or quality-limit dates.

Metrics use every forecast origin and all seven horizons. Nearby origins overlap, so the same calendar day can appear in more than one window. The line charts use only the first horizon, so each origin contributes one point. Baselines are scored on the same windows.

Kilograms, liters, and pieces are never added into one total. The comparison across ingredients uses R² and WAPE, which do not depend on the unit. WAPE is the sum of absolute errors divided by the sum of actual quantities.

## 4. Closure days

In this simulated file, every Tuesday has zero consumption. That fact is not written into the LSTM equations, because another restaurant may close on a different day.

Two uses of the same network were compared on 2024 only:

- Approach A: scaled forecast, inverse scaling, clip at zero.
- Approach B: the same steps, then set the forecast to zero on configured closure weekdays. For this dataset the configured day is Tuesday (weekday index 1, Monday = 0).

| 2024 validation | Median R² | Mean WAPE |
| --- | --- | --- |
| LSTM A | 0.541 | 0.322 |
| LSTM B | 0.542 | 0.318 |
| Weekday mean from 2022–2023 | 0.485 | 0.340 |
| Mean of the last four same weekdays | 0.386 | 0.363 |
| Previous-week same day | 0.083 | 0.451 |

Approach B was selected. The gain over A is small: the network already predicts values close to zero on Tuesdays, and B makes those days exact zeros. The saved default schedule is Tuesday. `predict_demand(..., closed_weekdays=...)` can replace that schedule. An empty list turns the rule off.

The best validation baseline had median R² 0.485. The LSTM was ahead of it by about 0.06, so no extra calendar input was added to the network. The approved architecture stayed in place.

## 5. Training

- Loss: Huber loss with delta 1.0, on the scaled targets.
- Optimizer: Adam, learning rate 0.001.
- Batch size: 256.
- Maximum epochs: 50. Patience: 7.
- Seed: 42.
- Device: NVIDIA GeForce RTX 4060 Laptop GPU, PyTorch 2.5.1+cu121.
- A CUDA smoke test completed a forward pass, a backward pass, and an optimizer step before full training.
- Best validation loss: 0.2253 at epoch 41.
- Early stopping ended training at epoch 48.
- Wall time for the full script: 46.6 seconds.

The training loss keeps falling after epoch 41 while the validation loss does not. The checkpoint from epoch 41 is the one that was saved. The loss curve is `results/figures/training_validation_loss.png`.

## 6. Test results (2025, used once)

Selected model: consumption-only LSTM, approach B.

| Model | Median R² | Mean R² | Mean WAPE | Ingredients with R² ≥ 0.70 |
| --- | --- | --- | --- | --- |
| LSTM | 0.500 | 0.498 | 0.328 | 1 of 41 |
| Weekday mean (2022–2023) | 0.434 | 0.427 | 0.369 | 0 |
| Last four same weekdays | 0.398 | 0.388 | 0.371 | 1 |
| Previous week | -0.003 | -0.004 | 0.463 | 0 |

The LSTM is better than all three baselines on the held-out year. It does not reach a median R² of 0.70. Only sugar does (R² 0.748). Copying last week is no better than predicting the test-period average, because week-to-week demand moves too much.

Median daily error by unit, on the overlapping 2025 windows. The seven-day total MAE is smaller than seven times the daily MAE because some daily errors cancel inside the week.

| Unit | Ingredients | Median MAE | Median RMSE | Median R² | Median 7-day total MAE |
| --- | --- | --- | --- | --- | --- |
| kg | 36 | 0.776 kg | 1.180 kg | 0.500 | 3.101 kg |
| L | 4 | 0.441 L | 0.627 L | 0.603 | 1.682 L |
| pieces | eggs | 13.3 pieces | 20.0 pieces | 0.594 | 46.3 pieces |

Examples:

| Ingredient | Unit | MAE | RMSE | R² | WAPE | 7-day total MAE |
| --- | --- | --- | --- | --- | --- | --- |
| Sugar | kg | 0.227 | 0.320 | 0.748 | 0.188 | 0.942 |
| Tomato | kg | 1.838 | 2.739 | 0.625 | 0.232 | 7.134 |
| Eggs | pieces | 13.312 | 20.025 | 0.594 | 0.244 | 46.309 |
| Milk | L | 1.760 | 2.632 | 0.562 | 0.259 | 7.529 |
| Bread | kg | 3.395 | 5.176 | 0.500 | 0.301 | 14.468 |
| Shrimp | kg | 0.671 | 0.862 | 0.162 | 0.693 | 2.012 |
| Lamb | kg | 0.974 | 1.291 | 0.175 | 0.620 | 3.046 |
| White fish fillet | kg | 1.382 | 1.896 | 0.261 | 0.572 | 3.634 |

Shrimp, lamb, and white fish are the weak cases. Their consumption is irregular, and the same-day customer count, which tracks demand in this file, is not available when the forecast is made. The four one-off Wednesday closures are also unpredictable from a weekly schedule. One of them falls in 2025.

The full ingredient table is `results/metrics/per_ingredient_test.csv`.

## 7. How to read the figures

- `results/figures/training_validation_loss.png` — scaled Huber loss.
- `results/figures/lstm_vs_baselines.png` — median R² on 2025.
- `results/figures/r2_by_ingredient.png` — one bar per ingredient. Blue is kg, orange is L, green is pieces.
- `results/figures/actual_vs_predicted_tomato.png` — first-day forecast through 2025. The weekly zeros are Tuesdays.
- `results/figures/actual_vs_predicted_eggs.png` — same view, in pieces.
- `results/figures/actual_vs_predicted_lowest_r2.png` and `actual_vs_predicted_second_lowest_r2.png` — shrimp and lamb.
- `results/figures/seven_day_example_tomato.png` — the week of 10 February 2025. 11 February is a Tuesday and is predicted as 0 kg. The network follows the week but underestimates the spike on 14 February.
- `results/figures/seven_day_example_low_performing.png` — one week of the weakest ingredient.

## 8. Saved artifacts and inference

- `models/lstm_model.pth` — weights, layer sizes, and the epoch-41 checkpoint.
- `models/lstm_preprocessing.pkl` — product ids, names, units, training mean and standard deviation, and the Tuesday closure schedule.

`predict_demand(product_id, history, forecast_start_date, closed_weekdays=None)` loads those files, checks the id and the 28 history values, scales them, runs the network, reverses the scaling, clips at zero, and applies the closure schedule. The weekly total equals the sum of the seven returned days. The CSV is not required.

A check against the batch test prediction for tomato, starting 2025-04-11, matched within 0.001. The history must already be in the ingredient's unit and must be the 28 days immediately before the forecast start.

## 9. Limits

- These scores are for simulated data.
- Median test R² is 0.50, not 0.70. Reaching 0.70 would require a signal that is not known at forecast time, mainly future customer counts.
- Errors are large relative to the level for shrimp, lamb, and white fish. A purchasing rule that treats every forecast as exact will over-order or stock out on those items.
- Overlapping windows make the error table larger than a table of unique calendar days. Both the LSTM and the baselines use that same definition.
- The last six days of each year are not used as forecast start dates, because a seven-day window would leave the split. They still appear as later days inside earlier windows.

## 10. Integration recommendation

The LSTM is ready to supply seven daily consumption forecasts to the StockWise purchasing optimizer.

It is the best of the methods compared here, it keeps each ingredient in its own unit, and the closure day is a configuration rather than a hard-coded Tuesday. The optimizer should treat the forecast as an estimate. A safety buffer matters most for seafood and lamb, where WAPE is about 0.57 to 0.69. The forecast is not a purchase order and it is not a shelf-life prediction.

## Tracked follow-ups

These items are recorded for later work. They are not part of the saved LSTM.

- Purchasing-oriented forecast bias: how often the seven-day forecast is high or low, because over-forecasting drives extra purchases.
- Batch inference when the optimizer requests many ingredients at once.
- A check that the 28 history values are tied to the 28 dates before `forecast_start_date`.
- A path for a second restaurant to use its own closure schedule and, later, its own trained weights.

## Reproduce

```text
C:\Users\Gigabyte\anaconda3\envs\pytorch-ids\python.exe src\train_lstm.py
```

That command repeats training and overwrites the saved checkpoint. No extra packages were installed. The `pytorch-ids` environment was not modified.
