> **Historical note:** this report describes the retired 28-day LSTM. V6 is now the only demand model. See `docs/v6_migration.md`.

# Phase 1 — Dataset assessment and modeling proposal

Status: inspection only. No model has been trained.

> **Environment correction (Phase 3).** LSTM training uses the conda environment `pytorch-ids`:
> `C:\Users\Gigabyte\anaconda3\envs\pytorch-ids\python.exe`
> (PyTorch 2.5.1+cu121, CUDA available, NVIDIA GeForce RTX 4060 Laptop GPU).
> The environment table below was taken from the default Anaconda interpreter during Phase 1. It is not the interpreter used to train the LSTM. XGBoost 3.0.2 is installed in that default interpreter and is not installed in `pytorch-ids`. Neither environment was modified.

The files on disk are:

- `data/StockWise_LSTM_14_Columns_2022_2025.csv`
- `data/StockWise_Shelf_Life_14_Columns_2019_2021.csv`

The brief named the same files with a `(1)` suffix. These two files match the expected row counts, column lists, and date spans. No other CSVs are in the project, and there is no provenance note, data dictionary, or generation script.

## Environment check

| Item | Result |
| --- | --- |
| Python | 3.13.5 (Anaconda) |
| pandas / numpy | 2.2.3 / 2.2.6 |
| scikit-learn | 1.6.1 |
| XGBoost | 3.0.2 |
| PyTorch | 2.10.0+cpu |
| CUDA in this interpreter | Not available |

The installed PyTorch wheel is the CPU build. An RTX 4060 does not change that until a CUDA build of PyTorch is installed. The demand dataset is small enough that the proposed LSTM can be trained on the CPU. GPU training should wait until `torch.cuda.is_available()` is true. That install is not part of Phase 1.

## Provenance

Nothing in the folder says whether these rows are real restaurant observations, a simulation, or a cleaned teaching extract. The panels are unusually regular: no missing days, exact row counts per ingredient, consumption recorded to three decimal places, and shelf-life labels that match a date difference with zero exceptions. Results must be described as performance on these files. They are not evidence that the models are validated on a live restaurant.

---

## Dataset A — daily demand

59,901 rows, 14 columns, 0 duplicate rows, 0 nulls in the target.

| Check | Finding |
| --- | --- |
| Dates | 2022-01-01 through 2025-12-31, 1,461 consecutive days |
| Restaurant | `RST001` only |
| Ingredients | 41 ids `ING001`–`ING041`, one name, one category, and one unit each |
| Panel | 1,461 rows per ingredient, no duplicate ingredient-date keys, no missing days |
| Years | 2022: 365 days, 2023: 365, 2024: 366, 2025: 365 |
| Calendar fields | `YEAR`, `MONTH`, and `IS_WEEKEND` match `DATE`. `DAY_OF_WEEK` uses Monday = 0, the same convention as pandas. 2022-01-01 is Saturday and is coded 5. |
| Units | kg (36 ingredients), L (milk, cooking cream, olive oil, sunflower oil), pieces (eggs only) |
| Target | `DAILY_QUANTITY_USED`: no nulls, no negatives, minimum 0, maximum 145 (eggs) |

### What the zeros mean

22.9% of rows are exact zeros. They are legitimate closure observations and must be kept.

- Every Tuesday (`DAY_OF_WEEK` = 1) has zero quantity for every ingredient and `CUSTOMER_COUNT` = 0. That is 209 Tuesdays.
- Four extra full-closure days, all Wednesdays, also have zero customers: 2022-03-16, 2023-11-08, 2024-05-15, and 2025-09-10.
- Other weekdays have about 8–13% zeros. Those are ingredient-level zeros, not restaurant closures.

Tuesday closure is knowable from the calendar at forecast time. The four Wednesday closures are not a weekly rule. One of them, 2025-09-10, falls in the final test year. The model must not be given that day's customer count in order to "know" the restaurant was closed.

### Scales

Means differ by orders of magnitude. Eggs average about 50 pieces. Cumin averages about 0.1 kg. A shared network trained on raw quantities would be dominated by eggs, bread, and potatoes. Per-ingredient scaling, fit on the training period only, is required. Metrics must be reported after converting predictions back to the original unit. Kilograms, liters, and pieces must not be added into one physical total.

Eggs are whole numbers. Other quantities use up to three decimal places.

### Signal that is actually available

Same-day `CUSTOMER_COUNT` correlates strongly with consumption (median correlation about 0.75). It is one series per date, shared by all ingredients, with 213 zero-customer days. Those future customer counts are not known when the forecast is made, so they are excluded.

Autocorrelation of consumption is moderate at lag 7 (median about 0.54) and weak at lag 1 (median about 0.25). A forecast that only copies last week is weak. A forecast that learns the weekday profile is much stronger.

Diagnostic baselines on 2025, using only information that would have been available before each day:

| Baseline | Median R² across 41 ingredients | Notes |
| --- | --- | --- |
| Previous-week same day | about 0.00 | Mean R² is slightly negative. Sugar is the best case, about 0.57. |
| 28-day moving average | about 0.01 | Almost no better than predicting the test-period mean. |
| Weekday mean fit on 2022–2023 | about 0.43 | Minimum about 0.16. This is the baseline the LSTM has to beat. |
| Mean of the last four same weekdays | about 0.40 | Uses a recent level. Best ingredient (sugar) about 0.72. |

These baselines were computed as diagnostics. They are not trained models and they were not used to tune anything.

### Columns that should not enter the LSTM

- `CUSTOMER_COUNT` on any future day.
- `QUOTED_SUPPLIER_UNIT_PRICE_MAD`. The price changes often inside each ingredient (no ingredient has a single price). Tomorrow's quote is not a known demand driver here, and the purchasing optimizer is a separate step.
- `PREDICTED_NEXT_QUALITY_LIMIT_DATE`. The name says it is already a prediction. 2,807 values (4.7%) are missing, 20 dates fall before the consumption date, and 497 fall on the consumption date. It is not a clean input.
- `RESTAURANT_ID`. Constant.
- `DATA` fields that restate the date (`YEAR`, `MONTH`, `IS_WEEKEND`, `DAY_OF_WEEK`) are optional calendar features, not extra measurements. If used, they must describe days whose calendar is already known.

### Leakage rules for the demand split

Proposed split, unchanged from the brief:

- Training targets lie entirely in 2022-01-01 through 2023-12-31.
- Validation targets lie entirely in 2024.
- Test targets lie entirely in 2025, evaluated once.

The first 28 days of 2022 can only be history, not a target. A validation or test window may use earlier days as history, because those quantities would already have been observed. A seven-day target must not cross a split boundary. Overlapping windows inside one split are acceptable. Sequences are built inside one ingredient only.

---

## Dataset B — quality life

11,685 rows, 14 columns, 0 full-row duplicates, 0 nulls in the inspected columns.

| Check | Finding |
| --- | --- |
| Ingredients | The same 41 ids and the same names as the demand file |
| Rows per ingredient | Exactly 285 |
| Study dates | 2019-01-01 through 2021-12-31 |
| Year counts | 2019: 3,937; 2020: 3,913; 2021: 3,835 |
| `DATA_SPLIT` | 2019 and 2020 are marked `train` (7,850 rows). 2021 is marked `validation` (3,835). This column is a file-management flag, not a feature. |
| `RECEIPT_MONTH` | Integer 1–12, and it always equals the month of `STUDY_DATE` |
| Target | `OBSERVED_QUALITY_LIFE_DAYS`, integers from 1 to 448 |
| Label identity | Target equals `OBSERVED_QUALITY_LIMIT_DATE - STUDY_DATE` on all 11,685 rows |

### What the target means

The label is remaining quality life on the study date, not total life from the day the batch was produced. Supplier-reported age is an integer from 0 to 21 days and does not make `life + age` a constant, so age is not a trivial rewrite of the label. The inference function must return remaining days at the assessment date. The estimated quality-limit date is assessment date plus that prediction.

This is not a supplier use-by date and it is not a food-safety certificate.

### There is no batch identifier

1,284 ingredient-date pairs contain more than one row (up to 5). On 1,126 of those pairs the target itself differs (median gap 3 days, maximum 157). Feature combinations of packaging, freshness, age, temperatures, and humidity are unique, so the rows look like separate assessments rather than duplicate copies. They cannot be grouped into a physical batch. The split has to be chronological. An unrestricted random split is not used, because study date is the time axis and `DATA_SPLIT` already shows the file was built by year.

### The overall R² is mostly the ingredient identity

A mean per ingredient, computed on 2019 only and applied to 2021, has about R² 0.975 and MAE 9.5 days. A single global mean has R² about 0. The in-sample category mean already explains about 0.90 of the variance. An overall R² of 0.70 is therefore a weak success criterion: a lookup table of ingredient averages passes it easily.

Shelf life differs sharply by category:

| Category | Ingredients | Median life (days) | Typical range |
| --- | --- | --- | --- |
| Bakery (bread) | 1 | 1 | 1–3, all rows at most 7 |
| Herbs, meat, seafood | 9 | about 4 | almost all at most 7 days |
| Vegetables | 11 | 8 | 2–63; garlic, onion, and potato last longer |
| Dairy & Eggs | 6 | 14 | about 5–45 depending on the ingredient |
| Dry goods, oils, spices | 14 | about 230–260 | often 150–400 |

Within one ingredient, a 2019 linear model on supplier age alone has a median R² of about 0.12 on 2021. Perishable ingredients have a life standard deviation of about 1 day. Long-life ingredients have a standard deviation of about 30–40 days. An overall MAE in days will be dominated by salt, sugar, oil, and rice. Evaluation has to be stratified. The useful questions are: MAE in days for vegetables, meat, seafood, herbs, and dairy, and the share of those predictions within ±1 day.

### Feature decisions

| Column | Decision | Reason |
| --- | --- | --- |
| `PRODUCT_ID` | Use | Stable identity. Each id has one name and one category. |
| `CATEGORY` | Optional | Constant given the product. A tree can use it, but it is not a new measurement. |
| `SUPPLIER_REPORTED_AGE_DAYS` | Use | Within an ingredient, older stock has shorter remaining life (median correlation about −0.41). |
| `FRESHNESS_SCORE_1_TO_5` | Use | Integers 1–5. Within-product correlation with life is positive (median about 0.38), stronger for dry goods and spices. |
| `INTAKE_TEMPERATURE_C` | Use | Ranges from −2.6°C to about 30°C. 138 negative values, concentrated in chilled categories. Within-product correlation about −0.32. |
| `PACKAGING_TYPE` | Use | `bag`, `cardboard`, `crate`, `sealed`, `vacuum`. Varies inside every ingredient. |
| `RELATIVE_HUMIDITY_PCT` | Use with caution | Values stay inside 0–100. Overall correlation with life is about −0.83, but the within-ingredient correlation is about 0. Dry goods sit near 42% humidity and meat near 78%. The overall correlation is a category effect, not a within-batch effect. |
| `RECEIPT_MONTH` | Use with caution | Always equal to the study month, so it is a season marker, not an independent receipt fact. Within-product correlation is near 0. |
| `PLANNED_STORAGE_TEMP_C` | Do not use as its own predictor | Constant for each ingredient (meat and seafood 2°C, dairy 4°C, most vegetables and herbs 7°C, garlic, onion, potato, and tomato 12°C, dry storage 20 or 21°C). It is a second copy of product identity. |
| `OBSERVED_QUALITY_LIFE_DAYS` | Target only | |
| `OBSERVED_QUALITY_LIMIT_DATE` | Exclude | Exact rewrite of the target plus the study date. |
| `DATA_SPLIT` | Exclude | Management flag. Also the wrong split for a held-out test year. |
| `STUDY_DATE` | Split and date checks only | Not a numeric feature. |
| `INGREDIENT_NAME` | Not a second feature | One-to-one with `PRODUCT_ID`. |

Mean life by ingredient is stable from 2019 to 2021 (median absolute shift about 0.24 days). Salt moves the most, about 10 days. A 2019 training year is large enough for a product-level model (about 96 rows per ingredient).

Proposed split, replacing `DATA_SPLIT`:

- 2019: train (3,937 rows)
- 2020: validation and early stopping (3,913)
- 2021: final test, once (3,835)

---

## Proposed Model A — shared LSTM

One shared network, not 41 copies.

Separate models would also be trainable (about two years of daily data each), but they duplicate the same weekly pattern and create 41 files to explain and maintain. A shared model is the simpler design if each series is scaled on its own.

### Inputs and outputs

For one ingredient, one forecast origin:

- Input: the previous 28 daily quantities, scaled with that ingredient's training mean and standard deviation.
- Output: 7 scaled quantities, for the next 7 days, in one shot. Not a recursive one-day loop.
- Inverse scaling returns kilograms, liters, or pieces.
- The seven-day total is the sum of the seven inverse-scaled predictions, in that ingredient's unit.

Shape of one batch element: `(28, 1)` at the start. A product embedding of size 8 is concatenated with the final LSTM hidden state, then a linear layer maps that vector to 7 outputs. The embedding is how the shared network knows which ingredient it is seeing without mixing raw sequences.

Starting architecture, unchanged unless validation shows a clear gain:

- 1 LSTM layer, hidden size 64
- embedding size 8
- linear head to 7 outputs
- loss: Huber on the scaled targets, so eggs do not dominate the gradient
- optimizer: Adam
- early stopping on validation loss
- fixed seed

Calendar features are the only planned addition, and only if validation improves. The day of week of the history and of the seven forecast dates is known when the forecast is created. That is the honest way to represent the Tuesday closure. Future customer counts stay out.

### Training loop

Standard PyTorch loop: train mode, forward, Huber loss, backward, Adam step, then eval mode on the 2024 windows. Restore the best validation checkpoint. After the choice is locked, run 2025 once.

### Metrics

Per ingredient, in original units: MAE, RMSE, WAPE, R², and MAE of the seven-day sum. The summary number is the median across ingredients, with a separate line for kg, L, and pieces. Graphs: actual versus predicted for a high-volume ingredient and a low-volume ingredient, plus a weekday profile that shows Tuesday at zero.

The weekday-mean baseline (median R² about 0.43 on 2025) is the number the LSTM must beat. An R² of 0.70 on every ingredient is not supported by these diagnostics. Same-day customers are the strong correlate, and they are not an allowed input. Phase 2 should report the real test median, including a result below 0.70 if that is what the untouched 2025 period shows.

## Proposed Model B — XGBoost

`XGBRegressor` with a small parameter set: `n_estimators`, `max_depth`, `learning_rate`, `subsample`, `colsample_bytree`, `random_state`. Early stopping on 2020. No large grid search. Categorical columns (`PRODUCT_ID`, `PACKAGING_TYPE`, and `CATEGORY` if retained) are one-hot encoded with the training columns only, so a later year cannot introduce a new column unseen in training.

Baseline: mean remaining life per `PRODUCT_ID`, fit on 2019. The global mean is reported only to show that it fails.

Predictions are clipped at 0. The training target never goes below 1, so a negative output is a model failure, not a legal shelf life.

### Metrics

Overall MAE, RMSE, and R² on 2021, plus the same three numbers inside each category. Also the percentage of predictions within ±1 day, overall and for the short-life groups (vegetables, herbs, meat, seafood, dairy, bread). Feature importance is reported with the redundancy warning: a high score for product id is expected, and a high score for humidity or storage temperature would mostly repeat that identity.

Overall R² above 0.70 is likely and is not, by itself, evidence of a useful batch model. The comparison that matters is MAE against the 2019 product-mean baseline, especially where the median life is under a week.

## Inference contracts, for later phases

Demand, after training:

`predict_demand(product_id, history, forecast_start_date)`

History is 28 observed quantities in the ingredient's unit. The function scales with the saved training statistics, runs the network, and returns the ingredient id, unit, seven dates, seven quantities, the seven-day total, and the model version.

Shelf life, after training:

`predict_remaining_shelf_life(batch_features)`

Features are those available at assessment time. The function returns the ingredient id, remaining quality-life days at that assessment, the estimated quality-limit date (assessment date plus the predicted days), and model metadata. It does not return a supplier expiry date.

Saved artifacts must include the network weights, the product embedding lookup, the per-ingredient scalers, and the XGBoost model with its encoder columns.

## Issues that would make results misleading

1. Treating this as field-validated performance. Provenance is not documented.
2. Pooling kg, L, and pieces into one demand total or one R² dominated by eggs.
3. Quoting a single shelf-life R². Product identity alone reaches about 0.975 on 2021.
4. Using future customer counts, the quality-limit date, or `DATA_SPLIT` as inputs.
5. Using planned storage temperature as if it were a batch measurement. It never varies within an ingredient.
6. Reading the humidity correlation of −0.83 as a within-batch effect. Inside an ingredient it is about zero.
7. Tuning on 2025 or on 2021 and then reporting that same period as the final test.
8. Assuming GPU training works with the current PyTorch install. It does not.

## What Phase 2 and Phase 3 will not change without a new measurement

- Shared, per-ingredient-scaled LSTM with a 28-day input and a direct 7-day output.
- Chronological splits above.
- XGBoost compared with the per-ingredient mean.
- Stratified shelf-life errors, and no negative predictions.
- No training until this assessment is accepted.
