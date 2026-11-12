"""Train and evaluate the remaining quality-life model.

Run with the base Anaconda interpreter. XGBoost is not installed in pytorch-ids,
and this script does not install it:

    C:\\Users\\Gigabyte\\anaconda3\\python.exe src\\train_shelf_life.py

2019 fits the encoder and the trees. 2020 chooses the feature set and stops
training. 2021 is scored once. The LSTM files are not read or written.
"""

import json
import pickle
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))

from predict_shelf_life import (  # noqa: E402
    MODEL_VERSION,
    clip_days,
    design_matrix,
    predict_remaining_shelf_life,
)


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "StockWise_Shelf_Life_14_Columns_2019_2021.csv"
MODEL_PATH = ROOT / "models" / "xgboost_shelf_life.pkl"
METRIC_DIR = ROOT / "results" / "metrics"
FIGURE_DIR = ROOT / "results" / "figures"

SEED = 42
TARGET = "OBSERVED_QUALITY_LIFE_DAYS"
CORE_NUMERIC = [
    "SUPPLIER_REPORTED_AGE_DAYS",
    "FRESHNESS_SCORE_1_TO_5",
    "INTAKE_TEMPERATURE_C",
]
CORE_CATEGORICAL = ["PRODUCT_ID", "PACKAGING_TYPE"]
# Tried only on 2020. Humidity and month are weak within an ingredient.
# Category repeats the product id, so it is optional rather than required.
OPTIONAL_SETS = [
    ("core", []),
    ("core+humidity", ["RELATIVE_HUMIDITY_PCT"]),
    ("core+month", ["RECEIPT_MONTH"]),
    ("core+category", ["CATEGORY"]),
    ("core+humidity+month+category", ["RELATIVE_HUMIDITY_PCT", "RECEIPT_MONTH", "CATEGORY"]),
]
PERISHABLE_CATEGORIES = [
    "Vegetables",
    "Meat",
    "Seafood",
    "Herbs",
    "Dairy & Eggs",
    "Bakery",
]
PARAMS = {
    "n_estimators": 500,
    "max_depth": 4,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "random_state": SEED,
    "early_stopping_rounds": 40,
    "objective": "reg:squarederror",
    "device": "cpu",
    "n_jobs": 4,
    "verbosity": 0,
}


def load_frame(path):
    frame = pd.read_csv(path, parse_dates=["STUDY_DATE"])
    frame["year"] = frame["STUDY_DATE"].dt.year
    splits = {
        "train": frame[frame["year"] == 2019].copy(),
        "val": frame[frame["year"] == 2020].copy(),
        "test": frame[frame["year"] == 2021].copy(),
    }
    expected = {"train": 3937, "val": 3913, "test": 3835}
    for name, count in expected.items():
        if len(splits[name]) != count:
            raise ValueError(f"{name} has {len(splits[name])} rows, expected {count}.")
    return frame, splits


def feature_lists(optional):
    numeric = list(CORE_NUMERIC)
    categorical = list(CORE_CATEGORICAL)
    for name in optional:
        if name in ("CATEGORY",):
            categorical.append(name)
        else:
            numeric.append(name)
    return numeric, categorical


def fit_encoder(train, categorical):
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    encoder.fit(train[categorical])
    return encoder


def stack_features(frame, encoder, numeric, categorical):
    artifact = {
        "encoder": encoder,
        "numeric_features": numeric,
        "categorical_features": categorical,
        "feature_names": list(numeric) + list(encoder.get_feature_names_out(categorical)),
    }
    return design_matrix(frame, artifact), artifact


def fit_xgboost(train_x, train_y, val_x, val_y, sample_weight=None):
    model = XGBRegressor(**PARAMS)
    fit_kwargs = {
        "eval_set": [(val_x, val_y)],
        "verbose": False,
    }
    if sample_weight is not None:
        fit_kwargs["sample_weight"] = sample_weight
    model.fit(train_x, train_y, **fit_kwargs)
    return model


def ingredient_weights(train):
    """Give short-life ingredients more influence. Weights are fit on 2019 only."""
    means = train.groupby("PRODUCT_ID")[TARGET].mean()
    weights = 1.0 / train["PRODUCT_ID"].map(means).to_numpy(dtype=np.float64)
    return weights / weights.mean()


def regression_scores(actual, predicted):
    actual = np.asarray(actual, dtype=np.float64)
    predicted = clip_days(predicted)
    error = predicted - actual
    absolute = np.abs(error)
    ss_tot = float(np.sum((actual - actual.mean()) ** 2))
    return {
        "n": int(len(actual)),
        "mae": float(absolute.mean()),
        "rmse": float(np.sqrt(np.mean(error ** 2))),
        "r2": float(1.0 - np.sum(error ** 2) / ss_tot) if ss_tot > 0 else np.nan,
        "within_1_day": float(np.mean(absolute <= 1.0)),
        "mean_signed_error": float(error.mean()),
        "overestimate_rate": float(np.mean(error > 0)),
        "overestimate_by_more_than_1_day": float(np.mean(error > 1.0)),
    }


def group_table(frame, prediction):
    work = frame.copy()
    work["prediction"] = clip_days(prediction)
    rows = []
    for product_id, group in work.groupby("PRODUCT_ID"):
        scores = regression_scores(group[TARGET], group["prediction"])
        scores.update(
            {
                "product_id": product_id,
                "product_name": group["INGREDIENT_NAME"].iloc[0],
                "category": group["CATEGORY"].iloc[0],
                "mean_actual_days": float(group[TARGET].mean()),
            }
        )
        rows.append(scores)
    table = pd.DataFrame(rows).sort_values(["category", "product_name"])
    return table


def category_table(frame, prediction):
    work = frame.copy()
    work["prediction"] = clip_days(prediction)
    rows = []
    for category, group in work.groupby("CATEGORY"):
        scores = regression_scores(group[TARGET], group["prediction"])
        scores["category"] = category
        scores["perishable"] = category in PERISHABLE_CATEGORIES
        rows.append(scores)
    return pd.DataFrame(rows).sort_values("category")


def macro_perishable_mae(categories):
    perishable = categories[categories["category"].isin(PERISHABLE_CATEGORIES)]
    return float(perishable["mae"].mean())


def summarize(frame, prediction, label):
    clipped = clip_days(prediction)
    overall = regression_scores(frame[TARGET], clipped)
    by_category = category_table(frame, clipped)
    by_ingredient = group_table(frame, clipped)
    perishable_mask = frame["CATEGORY"].isin(PERISHABLE_CATEGORIES).to_numpy()
    long_mask = ~perishable_mask
    summary = {
        "label": label,
        "overall": overall,
        "macro_perishable_mae": macro_perishable_mae(by_category),
        "perishable_rows": regression_scores(frame.loc[perishable_mask, TARGET], clipped[perishable_mask]),
        "long_life_rows": regression_scores(frame.loc[long_mask, TARGET], clipped[long_mask]),
        "median_ingredient_mae": float(by_ingredient["mae"].median()),
    }
    return summary, by_category, by_ingredient


def global_mean_prediction(train, frame):
    value = float(train[TARGET].mean())
    return np.full(len(frame), value)


def ingredient_mean_prediction(train, frame):
    means = train.groupby("PRODUCT_ID")[TARGET].mean()
    fallback = float(train[TARGET].mean())
    return frame["PRODUCT_ID"].map(means).fillna(fallback).to_numpy(dtype=np.float64)


def selection_key(summary):
    """Lower perishable error wins. Overall MAE breaks a tie. R² is not used."""
    return (summary["macro_perishable_mae"], summary["overall"]["mae"])


def aggregate_importance(model, feature_names, numeric, categorical):
    scores = model.get_booster().get_score(importance_type="gain")
    totals = {name: 0.0 for name in list(numeric) + list(categorical)}
    for name, gain in scores.items():
        matched = False
        for column in categorical:
            prefix = column + "_"
            if name.startswith(prefix):
                totals[column] += float(gain)
                matched = True
                break
        if not matched:
            totals[name] = totals.get(name, 0.0) + float(gain)
    return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))


def plot_mae_comparison(category_map, path):
    categories = sorted(set().union(*[table["category"] for table in category_map.values()]))
    plt.figure(figsize=(11, 5))
    positions = np.arange(len(categories))
    width = 0.25
    for offset, (label, table) in enumerate(category_map.items()):
        lookup = table.set_index("category")["mae"]
        values = [lookup[category] for category in categories]
        plt.bar(positions + (offset - 1) * width, values, width=width, label=label)
    plt.xticks(positions, categories, rotation=25, ha="right")
    plt.ylabel("MAE (days)")
    plt.title("2021 test MAE by category")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_actual_vs_predicted(frame, prediction, path):
    actual = frame[TARGET].to_numpy()
    predicted = clip_days(prediction)
    perishable = frame["CATEGORY"].isin(PERISHABLE_CATEGORIES).to_numpy()
    plt.figure(figsize=(10, 4.5))
    panels = [
        (perishable, "Perishable ingredients"),
        (~perishable, "Long-life ingredients"),
    ]
    for index, (mask, title) in enumerate(panels, start=1):
        plt.subplot(1, 2, index)
        plt.scatter(actual[mask], predicted[mask], s=8, alpha=0.35)
        high = max(actual[mask].max(), predicted[mask].max())
        plt.plot([0, high], [0, high], color="black", linewidth=1)
        plt.xlabel("Actual remaining days")
        plt.ylabel("Predicted remaining days")
        plt.title(title)
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_error_by_category(frame, prediction, path):
    work = frame.copy()
    work["signed_error"] = clip_days(prediction) - work[TARGET]
    categories = sorted(work["CATEGORY"].unique())
    data = [work.loc[work["CATEGORY"] == category, "signed_error"] for category in categories]
    plt.figure(figsize=(11, 5))
    plt.boxplot(data, showfliers=False)
    plt.xticks(np.arange(1, len(categories) + 1), categories, rotation=25, ha="right")
    plt.axhline(0, color="black", linewidth=1)
    plt.xticks(rotation=25, ha="right")
    plt.ylabel("Predicted minus actual (days)")
    plt.title("2021 signed error by category (positive = overestimated life)")
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_perishable_ingredients(ingredient_map, path):
    base = ingredient_map["Ingredient mean"]
    names = base.loc[base["category"].isin(PERISHABLE_CATEGORIES), "product_name"].tolist()
    plt.figure(figsize=(10, 8))
    positions = np.arange(len(names))
    for offset, (label, table) in enumerate(ingredient_map.items()):
        lookup = table.set_index("product_name")["mae"]
        values = [lookup[name] for name in names]
        plt.barh(positions + (offset - 0.5) * 0.35, values, height=0.35, label=label)
    plt.yticks(positions, names)
    plt.xlabel("MAE (days)")
    plt.title("2021 MAE for perishable ingredients")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_importance(importance, path):
    names = list(importance.keys())
    values = list(importance.values())
    plt.figure(figsize=(8, 4.5))
    plt.barh(names[::-1], values[::-1])
    plt.xlabel("Total gain")
    plt.title("Feature gain (one-hot columns summed)")
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_examples(frame, prediction, ingredient_table, path):
    perishable = ingredient_table[ingredient_table["category"].isin(PERISHABLE_CATEGORIES)]
    best = perishable.sort_values("mae").iloc[0]
    worst = perishable.sort_values("mae").iloc[-1]
    predicted = clip_days(prediction)
    plt.figure(figsize=(10, 4.5))
    for index, row in enumerate((best, worst), start=1):
        mask = frame["PRODUCT_ID"] == row["product_id"]
        plt.subplot(1, 2, index)
        actual = frame.loc[mask, TARGET]
        pred = predicted[mask.to_numpy()]
        plt.scatter(actual, pred, s=16, alpha=0.6)
        high = max(float(actual.max()), float(pred.max()), 1)
        plt.plot([0, high], [0, high], color="black", linewidth=1)
        plt.xlabel("Actual remaining days")
        plt.ylabel("Predicted remaining days")
        plt.title(f"{row['product_name']}  MAE {row['mae']:.2f} days")
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def print_summary(prefix, summary):
    overall = summary["overall"]
    perishable = summary["perishable_rows"]
    print(
        f"{prefix}: overall MAE {overall['mae']:.3f}  R2 {overall['r2']:.3f}  "
        f"macro perishable MAE {summary['macro_perishable_mae']:.3f}  "
        f"perishable bias {perishable['mean_signed_error']:.3f}"
    )


def main():
    started = time.perf_counter()
    for folder in (MODEL_PATH.parent, METRIC_DIR, FIGURE_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    _, splits = load_frame(DATA_PATH)
    train = splits["train"]
    val = splits["val"]
    test = splits["test"]

    baseline_val = {}
    for label, predictor in (
        ("Global mean", global_mean_prediction),
        ("Ingredient mean", ingredient_mean_prediction),
    ):
        summary, _, _ = summarize(val, predictor(train, val), label)
        baseline_val[label] = summary
        print_summary("2020 " + label, summary)

    candidates = []
    for name, optional in OPTIONAL_SETS:
        numeric, categorical = feature_lists(optional)
        encoder = fit_encoder(train, categorical)
        train_x, holder = stack_features(train, encoder, numeric, categorical)
        val_x, _ = stack_features(val, encoder, numeric, categorical)
        model = fit_xgboost(train_x, train[TARGET], val_x, val[TARGET])
        prediction = model.predict(val_x)
        summary, _, _ = summarize(val, prediction, name)
        candidates.append(
            {
                "name": name,
                "optional": optional,
                "weighted": False,
                "summary": summary,
                "best_iteration": int(model.best_iteration),
            }
        )
        print_summary(f"2020 {name} trees={model.best_iteration + 1}", summary)

    selected = min(candidates, key=lambda item: selection_key(item["summary"]))
    baseline_key = selection_key(baseline_val["Ingredient mean"])
    if selection_key(selected["summary"]) >= baseline_key:
        print("Core XGBoost does not beat the ingredient mean on perishable MAE. Fitting one weighted model.")
        numeric, categorical = feature_lists(selected["optional"])
        encoder = fit_encoder(train, categorical)
        train_x, _ = stack_features(train, encoder, numeric, categorical)
        val_x, _ = stack_features(val, encoder, numeric, categorical)
        weighted_params = dict(PARAMS)
        weighted_params["objective"] = "reg:absoluteerror"
        original = dict(PARAMS)
        PARAMS.update(weighted_params)
        model = fit_xgboost(
            train_x,
            train[TARGET],
            val_x,
            val[TARGET],
            sample_weight=ingredient_weights(train),
        )
        PARAMS.clear()
        PARAMS.update(original)
        prediction = model.predict(val_x)
        summary, _, _ = summarize(val, prediction, selected["name"] + "+weights")
        weighted = {
            "name": selected["name"] + "+weights",
            "optional": selected["optional"],
            "weighted": True,
            "summary": summary,
            "best_iteration": int(model.best_iteration),
        }
        candidates.append(weighted)
        print_summary(f"2020 weighted trees={model.best_iteration + 1}", summary)
        selected = min(candidates, key=lambda item: selection_key(item["summary"]))

    print(f"Selected on 2020: {selected['name']}")

    numeric, categorical = feature_lists(selected["optional"])
    encoder = fit_encoder(train, categorical)
    train_x, holder = stack_features(train, encoder, numeric, categorical)
    val_x, _ = stack_features(val, encoder, numeric, categorical)
    test_x, _ = stack_features(test, encoder, numeric, categorical)
    weight = ingredient_weights(train) if selected["weighted"] else None
    if selected["weighted"]:
        PARAMS["objective"] = "reg:absoluteerror"
    model = fit_xgboost(train_x, train[TARGET], val_x, val[TARGET], sample_weight=weight)

    val_prediction = model.predict(val_x)
    test_prediction = model.predict(test_x)
    val_summary, _, _ = summarize(val, val_prediction, selected["name"])
    test_summary, test_categories, test_ingredients = summarize(test, test_prediction, selected["name"])
    _, base_categories, base_ingredients = summarize(
        test, ingredient_mean_prediction(train, test), "Ingredient mean"
    )
    global_test, _, _ = summarize(test, global_mean_prediction(train, test), "Global mean")
    print_summary("2021 selected", test_summary)
    print_summary("2021 ingredient mean", {
        "overall": regression_scores(test[TARGET], ingredient_mean_prediction(train, test)),
        "macro_perishable_mae": macro_perishable_mae(base_categories),
        "perishable_rows": regression_scores(
            test.loc[test["CATEGORY"].isin(PERISHABLE_CATEGORIES), TARGET],
            clip_days(ingredient_mean_prediction(train, test))[test["CATEGORY"].isin(PERISHABLE_CATEGORIES).to_numpy()],
        ),
    })

    importance = aggregate_importance(model, holder["feature_names"], numeric, categorical)
    products = {}
    for product_id, group in train.groupby("PRODUCT_ID"):
        products[product_id] = {
            "name": str(group["INGREDIENT_NAME"].iloc[0]),
            "category": str(group["CATEGORY"].iloc[0]),
        }

    artifact = {
        "model_version": MODEL_VERSION,
        "model": model,
        "encoder": encoder,
        "numeric_features": numeric,
        "categorical_features": categorical,
        "feature_names": holder["feature_names"],
        "optional_features": selected["optional"],
        "weighted": selected["weighted"],
        "products": products,
        "product_ids": sorted(products),
        "hyperparameters": dict(PARAMS),
        "best_iteration": int(model.best_iteration),
        "rounding": (
            "Evaluation uses clipped, unrounded predictions. "
            "The API rounds remaining days to one decimal, half up. "
            "The estimated quality-limit date adds that rounded value as a whole number of days."
        ),
        "split": "2019 train, 2020 validation and early stopping, 2021 test once",
        "excluded_features": [
            "OBSERVED_QUALITY_LIMIT_DATE",
            "OBSERVED_QUALITY_LIFE_DAYS",
            "DATA_SPLIT",
            "STUDY_DATE",
            "INGREDIENT_NAME",
            "PLANNED_STORAGE_TEMP_C",
        ],
    }
    with open(MODEL_PATH, "wb") as handle:
        pickle.dump(artifact, handle)

    check = test.iloc[0]
    response = predict_remaining_shelf_life(
        {
            "PRODUCT_ID": check["PRODUCT_ID"],
            "assessment_date": str(check["STUDY_DATE"].date()),
            "SUPPLIER_REPORTED_AGE_DAYS": check["SUPPLIER_REPORTED_AGE_DAYS"],
            "FRESHNESS_SCORE_1_TO_5": check["FRESHNESS_SCORE_1_TO_5"],
            "INTAKE_TEMPERATURE_C": check["INTAKE_TEMPERATURE_C"],
            "PACKAGING_TYPE": check["PACKAGING_TYPE"],
            "RELATIVE_HUMIDITY_PCT": check["RELATIVE_HUMIDITY_PCT"],
            "RECEIPT_MONTH": int(check["RECEIPT_MONTH"]),
            "CATEGORY": check["CATEGORY"],
        }
    )
    expected = float(clip_days([test_prediction[0]])[0])
    if abs(response["predicted_remaining_days"] - round(expected, 1)) > 0.05:
        raise RuntimeError(
            f"Inference mismatch: api {response['predicted_remaining_days']} batch {expected}"
        )
    print(
        f"Inference check passed for {response['product_id']} "
        f"on {response['assessment_date']}: {response['predicted_remaining_days']} days, "
        f"limit {response['estimated_quality_limit_date']}."
    )

    test_ingredients.to_csv(METRIC_DIR / "per_ingredient_shelf_life.csv", index=False)
    test_categories.to_csv(METRIC_DIR / "per_category_shelf_life.csv", index=False)
    payload = {
        "model_version": MODEL_VERSION,
        "selected_features": selected["name"],
        "optional_features": selected["optional"],
        "weighted": selected["weighted"],
        "best_iteration": int(model.best_iteration),
        "hyperparameters": artifact["hyperparameters"],
        "validation_candidates": [
            {"name": item["name"], "weighted": item["weighted"], **item["summary"]}
            for item in candidates
        ],
        "validation_baselines": baseline_val,
        "validation_selected": val_summary,
        "test_selected": test_summary,
        "test_ingredient_mean": {
            "overall": regression_scores(test[TARGET], ingredient_mean_prediction(train, test)),
            "macro_perishable_mae": macro_perishable_mae(base_categories),
            "perishable_rows": regression_scores(
                test.loc[test["CATEGORY"].isin(PERISHABLE_CATEGORIES), TARGET],
                clip_days(ingredient_mean_prediction(train, test))[
                    test["CATEGORY"].isin(PERISHABLE_CATEGORIES).to_numpy()
                ],
            ),
            "long_life_rows": regression_scores(
                test.loc[~test["CATEGORY"].isin(PERISHABLE_CATEGORIES), TARGET],
                clip_days(ingredient_mean_prediction(train, test))[
                    ~test["CATEGORY"].isin(PERISHABLE_CATEGORIES).to_numpy()
                ],
            ),
            "median_ingredient_mae": float(base_ingredients["mae"].median()),
        },
        "test_global_mean": global_test,
        "test_mae_by_category": test_categories.to_dict(orient="records"),
        "baseline_mae_by_category": base_categories.to_dict(orient="records"),
        "feature_importance_gain": importance,
        "duration_seconds": round(time.perf_counter() - started, 1),
        "device": "cpu",
    }
    with open(METRIC_DIR / "shelf_life_metrics.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    plot_mae_comparison(
        {
            "XGBoost": test_categories,
            "Ingredient mean": base_categories,
        },
        FIGURE_DIR / "shelf_life_mae_vs_baseline.png",
    )
    plot_actual_vs_predicted(test, test_prediction, FIGURE_DIR / "shelf_life_actual_vs_predicted.png")
    plot_error_by_category(test, test_prediction, FIGURE_DIR / "shelf_life_error_by_category.png")
    plot_perishable_ingredients(
        {"XGBoost": test_ingredients, "Ingredient mean": base_ingredients},
        FIGURE_DIR / "shelf_life_perishable_mae.png",
    )
    plot_importance(importance, FIGURE_DIR / "shelf_life_feature_importance.png")
    plot_examples(test, test_prediction, test_ingredients, FIGURE_DIR / "shelf_life_good_and_poor.png")
    print(f"Saved {MODEL_PATH}")


if __name__ == "__main__":
    main()
