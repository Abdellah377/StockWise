# Phase 3 — XGBoost remaining quality life

The model estimates how many days a batch should remain at acceptable quality after it is assessed. It does not forecast demand, choose a purchase quantity, or replace an official expiration date. A later optimizer may use the estimate together with the LSTM forecast. It must not use the estimate to extend a known use-by date.

The records are simulated. There is no batch id, so the model does not learn the history of a physical batch. Scores describe this file, not a live kitchen.

Training used the base Anaconda interpreter, `C:\Users\Gigabyte\anaconda3\python.exe`, because XGBoost 3.0.2 is installed there and is not installed in `pytorch-ids`. Nothing was installed or upgraded. The LSTM weights and the 2025 demand results were not changed.

## 1. Target and split

`OBSERVED_QUALITY_LIFE_DAYS` is the remaining life on `STUDY_DATE`. On every row it equals the observed quality-limit date minus the study date. It is not the total life from production.

| Split | Year | Rows | Role |
| --- | --- | --- | --- |
| Train | 2019 | 3,937 | Fit the encoder, the ingredient means, and the trees |
| Validation | 2020 | 3,913 | Early stopping and model choice |
| Test | 2021 | 3,835 | Scored once, after the choice was locked |

The `DATA_SPLIT` column in the CSV was ignored. It marks 2019–2020 as train and 2021 as validation, which would leave no untouched test year.

## 2. Features

The encoder is a one-hot encoder fit on 2019 only. A category that appears later becomes a row of zeros instead of a crash.

Selected inputs:

- `PRODUCT_ID`
- `CATEGORY`
- `PACKAGING_TYPE`
- `SUPPLIER_REPORTED_AGE_DAYS`
- `FRESHNESS_SCORE_1_TO_5`
- `INTAKE_TEMPERATURE_C`

Training rows are also weighted by the inverse of that ingredient's 2019 mean life, then rescaled so the average weight is 1. A herb with a short life therefore moves the loss more than salt. That weight is the reason the model was selected. It is also the reason long-life errors became large.

Tried on 2020 and not kept:

- `RELATIVE_HUMIDITY_PCT`
- `RECEIPT_MONTH`

Humidity's strong overall correlation is a category pattern. It was not needed once product and category were available, and it is not treated as a cause of longer life.

Excluded:

- `OBSERVED_QUALITY_LIFE_DAYS` — the target
- `OBSERVED_QUALITY_LIMIT_DATE` — the target rewritten as a date
- `DATA_SPLIT`
- `STUDY_DATE` as a predictor (it is only the split key and the assessment date at inference)
- `INGREDIENT_NAME` — the same identity as `PRODUCT_ID`
- `PLANNED_STORAGE_TEMP_C` — constant inside each ingredient, so it repeats the product id

## 3. Model

One `XGBRegressor` for all 41 ingredients. CPU only.

| Parameter | Value |
| --- | --- |
| `n_estimators` | 500 |
| `max_depth` | 4 |
| `learning_rate` | 0.05 |
| `subsample` | 0.8 |
| `colsample_bytree` | 0.8 |
| `objective` | `reg:absoluteerror` on the selected model |
| `early_stopping_rounds` | 40, watching 2020 |
| `random_state` | 42 |
| `device` | `cpu` |

The saved model stopped at 498 trees, so the cap was nearly reached. Early stopping did not cut the fit short.

Unweighted models used squared error. They were compared on 2020 and not selected. The choice rule was the mean of the six perishable category MAEs (vegetables, meat, seafood, herbs, dairy and eggs, bakery). Overall R² was not the rule. Overall MAE was only the tie-break.

## 4. Validation choice (2020)

| Model | Overall MAE (days) | Macro perishable MAE | Overall R² |
| --- | --- | --- | --- |
| Global training mean | 101.98 | 79.68 | 0.000 |
| Per-ingredient training mean | 9.48 | 1.34 | 0.974 |
| XGBoost, core features | 7.66 | 2.19 | 0.984 |
| Core + humidity | 7.09 | 2.00 | 0.987 |
| Core + receipt month | 7.49 | 2.28 | 0.985 |
| Core + category | 6.64 | 1.52 | 0.988 |
| Core + humidity + month + category | 6.60 | 1.86 | 0.988 |
| Core + category, short-life weights | 25.60 | **1.05** | 0.690 |

The unweighted trees beat the ingredient mean on overall MAE and still lose on the perishable average. The weighted model is the first one that improves the perishable average (1.05 versus 1.34 days). It was selected for that reason. The same validation table already shows the cost: overall MAE rises from 9.5 days to 25.6 days.

An overall R² of 0.98 on the unweighted models is mostly product identity. It is not evidence that the batch measurements are well modeled.

## 5. Test results (2021, once)

| Model | Overall MAE | Overall RMSE | Overall R² | Within ±1 day | Macro perishable MAE | Median ingredient MAE |
| --- | --- | --- | --- | --- | --- | --- |
| Global mean | 102.62 | 114.42 | 0.000 | 0.0% | 79.7 | — |
| Ingredient mean | **9.50** | **18.24** | **0.975** | 32.2% | 1.36 | 2.43 |
| Selected XGBoost | 24.98 | 60.04 | 0.725 | 40.3% | **1.06** | **2.19** |

The ingredient mean remains the stronger overall predictor: MAE 9.50 days and R² 0.975. The selected XGBoost does not beat that overall MAE. Its gain is on the perishable average.

Perishable rows (2,519 test assessments):

| | MAE | RMSE | R² | Within ±1 day | Mean signed error | Share overestimated by more than 1 day |
| --- | --- | --- | --- | --- | --- | --- |
| XGBoost | 1.57 | 2.90 | 0.887 | 60.2% | −0.65 days | 14.8% |
| Ingredient mean | 1.96 | 3.14 | 0.868 | 47.2% | +0.03 days | 26.5% |

Long-life rows (dry goods, oils and condiments, spices; 1,316 assessments):

| | MAE | R² | Mean signed error |
| --- | --- | --- | --- |
| XGBoost | 69.8 days | −1.94 | −56.6 days |
| Ingredient mean | 23.9 days | 0.73 | −0.4 days |

Category MAE on 2021:

| Category | XGBoost MAE | Ingredient-mean MAE | XGBoost signed error |
| --- | --- | --- | --- |
| Bakery | 0.15 | 0.32 | −0.02 |
| Herbs | 0.51 | 0.82 | +0.05 |
| Seafood | 0.50 | 0.66 | +0.08 |
| Meat | 0.59 | 0.82 | −0.05 |
| Vegetables | 1.86 | 2.37 | −0.87 |
| Dairy & Eggs | 2.76 | 3.18 | −1.32 |
| Dry goods | 64.6 | 24.7 | −46.8 |
| Spices | 68.8 | 22.7 | −55.3 |
| Oils & Condiments | 75.8 | 23.6 | −67.6 |

Among perishable ingredients, bread is the closest (MAE 0.15 days, every test row within ±1 day). Cilantro, ground beef, and shrimp are also within about 0.5 days. The weak perishable cases are the longer ones: garlic (MAE 6.3 days around a 33-day life), cheddar (5.1), butter (4.0), and eggs (3.7). Those errors are still smaller than the ingredient-mean errors on the short categories, but they are not negligible.

Signed error is predicted minus actual. A positive value means the model says the batch lasts longer than it did. On perishable rows the average error is −0.65 days, so the model more often underestimates remaining life. Overestimation by more than one day happens on 14.8% of perishable test rows, compared with 26.5% for the ingredient mean. Underestimation is the safer direction if the fear is keeping food too long. It is the expensive direction if the optimizer throws away usable stock.

On dry goods, oils, and spices the underestimation is large and systematic. The weighted loss taught the trees to protect short-life rows and allowed errors of many weeks on products that last hundreds of days.

Feature gain, with one-hot columns added back together:

| Feature | Total gain |
| --- | --- |
| `PRODUCT_ID` | 420 |
| `CATEGORY` | 281 |
| `PACKAGING_TYPE` | 29 |
| `SUPPLIER_REPORTED_AGE_DAYS` | 28 |
| `INTAKE_TEMPERATURE_C` | 16 |
| `FRESHNESS_SCORE_1_TO_5` | 12 |

Most of the model is ingredient identity. Packaging, age, intake temperature, and freshness are real assessment measurements, and they contribute less than the identity columns. `CATEGORY` repeats information already in `PRODUCT_ID`. It stayed because the 2020 perishable score improved when it was added to the unweighted model, and the weighted model was then fit on that same feature set.

## 6. Figures

- `results/figures/shelf_life_mae_vs_baseline.png` — category MAE. The scale is dominated by dry goods, oils, and spices.
- `results/figures/shelf_life_perishable_mae.png` — ingredient MAE for the short-life list.
- `results/figures/shelf_life_actual_vs_predicted.png` — separate panels for perishable and long-life rows.
- `results/figures/shelf_life_error_by_category.png` — signed error. Positive means overestimated life.
- `results/figures/shelf_life_feature_importance.png` — gain by original column.
- `results/figures/shelf_life_good_and_poor.png` — best and worst perishable ingredients on the test year.

Tables: `results/metrics/shelf_life_metrics.json`, `per_ingredient_shelf_life.csv`, `per_category_shelf_life.csv`.

## 7. Inference

`predict_remaining_shelf_life(batch_features)` loads `models/xgboost_shelf_life.pkl`. It checks the product id and the assessment fields, applies the saved encoder, clips the prediction at 0, and rounds the reported days to one decimal (half up). The estimated quality-limit date is the assessment date plus that rounded value as a whole number of days.

Evaluation metrics use the clipped value before rounding.

A check on the first 2021 row, tomato `ING001` assessed on 2021-11-20, returned 5.7 days and an estimated limit of 2021-11-26. That matched the batch prediction. The response includes `prediction_type: estimated_quality_life` and a disclaimer. No batch id is created.

Required fields are `PRODUCT_ID`, `assessment_date`, `SUPPLIER_REPORTED_AGE_DAYS`, `FRESHNESS_SCORE_1_TO_5`, `INTAKE_TEMPERATURE_C`, and `PACKAGING_TYPE`. This model also expects `CATEGORY` only if the caller sends it; otherwise the saved ingredient map supplies it. Humidity and receipt month are not required.

## 8. Integration recommendation

Use this XGBoost model for perishable ingredients: vegetables, meat, seafood, herbs, dairy, and bread. On the 2021 test it is more accurate than the ingredient mean for every one of those categories, and it overestimates life less often.

Do not use it as the only estimator for dry goods, oils, or spices. For those, the 2019 per-ingredient mean is much closer (about 24 days of MAE versus about 70). The optimizer should keep that mean as the long-life estimate until a later model beats it without giving up the short-life gain.

The estimated quality-limit date is not an official expiration date. If the inventory system already has a use-by date, the usable date is the earlier of the two, never the later.

## 9. Limits

- Simulated assessments, with no batch identifier.
- The published overall R² of 0.72 hides a failed long-life fit. The ingredient mean still has overall R² 0.975 and overall MAE 9.5 days.
- Short-life weights caused a large, systematic underestimation for products that last hundreds of days.
- Garlic, cheddar, butter, and eggs still have multi-day errors.
- Product id and category dominate the gain. The sensor-like features are secondary.
- Negative outputs are clipped to 0. The training labels start at 1 day.
- 2021 was not used to choose features, weights, or tree depth.

## Reproduce

```text
C:\Users\Gigabyte\anaconda3\python.exe src\train_shelf_life.py
```
