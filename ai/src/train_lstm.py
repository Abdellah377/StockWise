"""Train, select, and evaluate the shared 7-day demand LSTM.

Run from the project root with the CUDA environment:

    C:\\Users\\Gigabyte\\anaconda3\\envs\\pytorch-ids\\python.exe src\\train_lstm.py

Metrics use every forecast origin and all 7 horizons. Nearby origins overlap,
so one calendar day can appear in several windows. The same rule is used for
the LSTM and every baseline. Kilograms, liters, and pieces are never added.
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
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lstm_model import (  # noqa: E402
    EMBED_SIZE,
    HIDDEN_SIZE,
    HORIZON,
    LOOKBACK,
    MODEL_VERSION,
    DemandLSTM,
    set_seed,
)
from predict_lstm import apply_nonnegative_and_closures, predict_demand  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "StockWise_LSTM_14_Columns_2022_2025.csv"
MODEL_PATH = ROOT / "models" / "lstm_model.pth"
PREPROCESS_PATH = ROOT / "models" / "lstm_preprocessing.pkl"
METRIC_DIR = ROOT / "results" / "metrics"
FIGURE_DIR = ROOT / "results" / "figures"

SEED = 42
BATCH_SIZE = 256
LEARNING_RATE = 0.001
MAX_EPOCHS = 50
PATIENCE = 7
# Dataset schedule used for the closure comparison. This is not written into
# the LSTM equations. Monday = 0, so Tuesday = 1.
CONFIGURED_CLOSED_WEEKDAYS = [1]

TRAIN_START = np.datetime64("2022-01-01")
TRAIN_END = np.datetime64("2023-12-31")
VAL_START = np.datetime64("2024-01-01")
VAL_END = np.datetime64("2024-12-31")
TEST_START = np.datetime64("2025-01-01")
TEST_END = np.datetime64("2025-12-31")


class WindowDataset(Dataset):
    """Already-scaled windows. Shuffling the training loader does not rebuild them."""

    def __init__(self, consumption, targets, ingredient_idx, horizon_dow):
        self.consumption = torch.from_numpy(consumption[:, :, None])  # (n, 28, 1)
        self.targets = torch.from_numpy(targets)  # (n, 7)
        self.ingredient_idx = torch.from_numpy(ingredient_idx.astype(np.int64))
        self.horizon_dow = torch.from_numpy(horizon_dow.astype(np.int64))

    def __len__(self):
        return self.consumption.shape[0]

    def __getitem__(self, index):
        return (
            self.consumption[index],
            self.ingredient_idx[index],
            self.targets[index],
            self.horizon_dow[index],
        )


def load_panel(path):
    frame = pd.read_csv(path, parse_dates=["DATE"])
    frame = frame.sort_values(["PRODUCT_ID", "DATE"]).reset_index(drop=True)
    if frame["DAILY_QUANTITY_USED"].isna().any() or (frame["DAILY_QUANTITY_USED"] < 0).any():
        raise ValueError("Target contains missing or negative values.")
    return frame


def build_windows(frame):
    """Create 28-day inputs and 7-day targets inside each ingredient."""
    product_ids = sorted(frame["PRODUCT_ID"].unique())
    products = {}
    splits = {
        "train": _empty_split(),
        "val": _empty_split(),
        "test": _empty_split(),
    }

    for index, product_id in enumerate(product_ids):
        group = frame[frame["PRODUCT_ID"] == product_id].sort_values("DATE")
        dates = group["DATE"].to_numpy(dtype="datetime64[D]")
        quantity = group["DAILY_QUANTITY_USED"].to_numpy(dtype=np.float32)
        gaps = np.diff(dates).astype("timedelta64[D]").astype(int)
        if len(dates) == 0 or np.any(gaps != 1):
            raise ValueError(f"{product_id} is not a continuous daily series.")

        train_mask = (dates >= TRAIN_START) & (dates <= TRAIN_END)
        mean = float(quantity[train_mask].mean())
        std = float(quantity[train_mask].std())
        if std < 1e-6:
            std = 1.0

        products[product_id] = {
            "index": index,
            "name": str(group["PRODUCT_NAME"].iloc[0]),
            "unit": str(group["UNIT"].iloc[0]),
            "category": str(group["CATEGORY"].iloc[0]),
            "mean": mean,
            "std": std,
        }

        last_origin = len(quantity) - HORIZON
        for origin in range(LOOKBACK, last_origin + 1):
            target_end = dates[origin + HORIZON - 1]
            target_start = dates[origin]
            if target_start >= TRAIN_START and target_end <= TRAIN_END:
                split_name = "train"
            elif target_start >= VAL_START and target_end <= VAL_END:
                split_name = "val"
            elif target_start >= TEST_START and target_end <= TEST_END:
                split_name = "test"
            else:
                # Window would cross a year boundary, so it is not used.
                continue

            history = quantity[origin - LOOKBACK : origin]
            target = quantity[origin : origin + HORIZON]
            expected_dates = dates[origin] + np.arange(HORIZON).astype("timedelta64[D]")
            if not np.array_equal(dates[origin : origin + HORIZON], expected_dates):
                raise ValueError(f"Broken daily grid for {product_id}.")

            dow = np.asarray(
                [(pd.Timestamp(target_start) + pd.Timedelta(days=step)).dayofweek for step in range(HORIZON)],
                dtype=np.int64,
            )
            bucket = splits[split_name]
            bucket["x_raw"].append(history)
            bucket["y_raw"].append(target)
            bucket["x_scaled"].append((history - mean) / std)
            bucket["y_scaled"].append((target - mean) / std)
            bucket["ingredient_idx"].append(index)
            bucket["origin"].append(target_start)
            bucket["horizon_dow"].append(dow)

    meta = {
        "model_version": MODEL_VERSION,
        "product_ids": product_ids,
        "products": products,
        "lookback": LOOKBACK,
        "horizon": HORIZON,
        "hidden_size": HIDDEN_SIZE,
        "embed_size": EMBED_SIZE,
        "seed": SEED,
        "closed_weekdays": [],
        "approach": None,
        "use_calendar": False,
        "scaling": "per-ingredient z-score fit on 2022-2023 daily quantities",
        "evaluation": (
            "Metrics are computed on every valid forecast origin and all 7 "
            "horizons. Overlapping windows reuse calendar days. Units are not pooled."
        ),
    }
    arrays = {name: _stack_split(bucket) for name, bucket in splits.items()}
    _check_split_dates(arrays)
    return meta, arrays


def _empty_split():
    return {
        "x_raw": [],
        "y_raw": [],
        "x_scaled": [],
        "y_scaled": [],
        "ingredient_idx": [],
        "origin": [],
        "horizon_dow": [],
    }


def _stack_split(bucket):
    return {
        "x_raw": np.asarray(bucket["x_raw"], dtype=np.float32),
        "y_raw": np.asarray(bucket["y_raw"], dtype=np.float32),
        "x_scaled": np.asarray(bucket["x_scaled"], dtype=np.float32),
        "y_scaled": np.asarray(bucket["y_scaled"], dtype=np.float32),
        "ingredient_idx": np.asarray(bucket["ingredient_idx"], dtype=np.int64),
        "origin": np.asarray(bucket["origin"], dtype="datetime64[D]"),
        "horizon_dow": np.asarray(bucket["horizon_dow"], dtype=np.int64),
    }


def _check_split_dates(arrays):
    bounds = {
        "train": (TRAIN_START, TRAIN_END),
        "val": (VAL_START, VAL_END),
        "test": (TEST_START, TEST_END),
    }
    for name, (start, end) in bounds.items():
        origins = arrays[name]["origin"]
        target_end = origins + np.timedelta64(HORIZON - 1, "D")
        if np.any(origins < start) or np.any(target_end > end):
            raise ValueError(f"{name} contains a target window outside its period.")
        if len(origins) == 0:
            raise ValueError(f"{name} split is empty.")


def make_loader(split, shuffle):
    dataset = WindowDataset(
        split["x_scaled"],
        split["y_scaled"],
        split["ingredient_idx"],
        split["horizon_dow"],
    )
    generator = torch.Generator()
    generator.manual_seed(SEED)
    return DataLoader(
        dataset,
        batch_size=BATCH_SIZE,
        shuffle=shuffle,
        generator=generator if shuffle else None,
        num_workers=0,
        pin_memory=torch.cuda.is_available(),
    )


def run_epoch(model, loader, optimizer, loss_fn, device, train):
    model.train(train)
    grad_context = torch.enable_grad() if train else torch.no_grad()
    with grad_context:
        return _run_epoch_batches(model, loader, optimizer, loss_fn, device, train)


def _run_epoch_batches(model, loader, optimizer, loss_fn, device, train):
    total = 0.0
    count = 0
    for consumption, ingredient_idx, target, horizon_dow in loader:
        consumption = consumption.to(device, non_blocking=True)
        ingredient_idx = ingredient_idx.to(device, non_blocking=True)
        target = target.to(device, non_blocking=True)
        horizon_dow = horizon_dow.to(device, non_blocking=True)
        if train:
            optimizer.zero_grad(set_to_none=True)
        forecast = model(
            consumption,
            ingredient_idx,
            horizon_dow if model.use_calendar else None,
        )
        loss = loss_fn(forecast, target)
        if train:
            loss.backward()
            optimizer.step()
        total += loss.item() * consumption.shape[0]
        count += consumption.shape[0]
    return total / count


def smoke_test(n_ingredients, device):
    """One forward, backward, and optimizer step on the selected device."""
    model = DemandLSTM(n_ingredients=n_ingredients, use_calendar=False).to(device)
    consumption = torch.randn(8, LOOKBACK, 1, device=device)
    ingredient_idx = torch.randint(0, n_ingredients, (8,), device=device)
    target = torch.randn(8, HORIZON, device=device)
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
    loss_fn = nn.HuberLoss()
    optimizer.zero_grad(set_to_none=True)
    forecast = model(consumption, ingredient_idx)
    loss = loss_fn(forecast, target)
    loss.backward()
    optimizer.step()
    if device.type == "cuda":
        torch.cuda.synchronize()
    print(
        f"CUDA smoke test passed on {device}: "
        f"output {tuple(forecast.shape)}, loss {loss.item():.4f}"
    )


def train_model(n_ingredients, train_loader, val_loader, device, use_calendar):
    set_seed(SEED)
    model = DemandLSTM(n_ingredients=n_ingredients, use_calendar=use_calendar).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
    loss_fn = nn.HuberLoss(delta=1.0)
    history = []
    best_state = None
    best_loss = float("inf")
    best_epoch = 0
    waits = 0

    for epoch in range(1, MAX_EPOCHS + 1):
        train_loss = run_epoch(model, train_loader, optimizer, loss_fn, device, train=True)
        val_loss = run_epoch(model, val_loader, optimizer, loss_fn, device, train=False)
        history.append({"epoch": epoch, "train_loss": train_loss, "val_loss": val_loss})
        print(
            f"calendar={use_calendar} epoch {epoch:02d}  "
            f"train {train_loss:.4f}  val {val_loss:.4f}"
        )
        if val_loss < best_loss - 1e-5:
            best_loss = val_loss
            best_epoch = epoch
            best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
            waits = 0
        else:
            waits += 1
            if waits >= PATIENCE:
                print(f"Early stopping at epoch {epoch}. Best validation epoch is {best_epoch}.")
                break

    model.load_state_dict(best_state)
    model.to(device)
    return model, history, best_epoch, best_loss


def predict_scaled(model, split, device):
    """Predict in dataset order. The loader must not shuffle."""
    loader = make_loader(split, shuffle=False)
    model.eval()
    batches = []
    with torch.no_grad():
        for consumption, ingredient_idx, _, horizon_dow in loader:
            consumption = consumption.to(device, non_blocking=True)
            ingredient_idx = ingredient_idx.to(device, non_blocking=True)
            horizon_dow = horizon_dow.to(device, non_blocking=True)
            forecast = model(
                consumption,
                ingredient_idx,
                horizon_dow if model.use_calendar else None,
            )
            batches.append(forecast.cpu().numpy())
    return np.concatenate(batches, axis=0)


def inverse_scale(scaled_pred, ingredient_idx, meta):
    means = np.asarray([meta["products"][pid]["mean"] for pid in meta["product_ids"]], dtype=np.float64)
    stds = np.asarray([meta["products"][pid]["std"] for pid in meta["product_ids"]], dtype=np.float64)
    return scaled_pred * stds[ingredient_idx, None] + means[ingredient_idx, None]


def score_predictions(y_raw, prediction, ingredient_idx, meta):
    """Per-ingredient scores in original units, plus dimensionless summaries."""
    rows = []
    for index, product_id in enumerate(meta["product_ids"]):
        mask = ingredient_idx == index
        actual = y_raw[mask]
        pred = prediction[mask]
        actual_flat = actual.reshape(-1)
        pred_flat = pred.reshape(-1)
        error = pred_flat - actual_flat
        abs_error = np.abs(error)
        mae = float(abs_error.mean())
        rmse = float(np.sqrt(np.mean(error ** 2)))
        ss_tot = float(np.sum((actual_flat - actual_flat.mean()) ** 2))
        r2 = float(1.0 - np.sum(error ** 2) / ss_tot) if ss_tot > 0 else np.nan
        actual_sum = float(np.sum(np.abs(actual_flat)))
        wape = float(abs_error.sum() / actual_sum) if actual_sum > 0 else np.nan
        weekly_mae = float(np.mean(np.abs(actual.sum(axis=1) - pred.sum(axis=1))))
        product = meta["products"][product_id]
        rows.append(
            {
                "product_id": product_id,
                "product_name": product["name"],
                "unit": product["unit"],
                "category": product["category"],
                "n_origins": int(mask.sum()),
                "n_daily_predictions": int(mask.sum() * HORIZON),
                "mae": mae,
                "rmse": rmse,
                "r2": r2,
                "wape": wape,
                "weekly_total_mae": weekly_mae,
            }
        )
    table = pd.DataFrame(rows)
    summary = {
        "median_r2": float(table["r2"].median()),
        "mean_r2": float(table["r2"].mean()),
        "mean_wape": float(table["wape"].mean()),
        "median_wape": float(table["wape"].median()),
        "median_weekly_total_mae_kg": float(table.loc[table["unit"] == "kg", "weekly_total_mae"].median()),
        "ingredients_r2_at_least_0_70": int((table["r2"] >= 0.70).sum()),
        "n_ingredients": int(len(table)),
    }
    return table, summary


def weekday_mean_baseline(frame, split, meta):
    """Mean consumption of that weekday during 2022-2023."""
    train = frame[frame["DATE"] <= pd.Timestamp(TRAIN_END)]
    means = (
        train.groupby(["PRODUCT_ID", train["DATE"].dt.dayofweek])["DAILY_QUANTITY_USED"]
        .mean()
        .to_dict()
    )
    prediction = np.zeros_like(split["y_raw"], dtype=np.float64)
    for row, (product_index, dows) in enumerate(zip(split["ingredient_idx"], split["horizon_dow"])):
        product_id = meta["product_ids"][int(product_index)]
        prediction[row] = [means[(product_id, int(dow))] for dow in dows]
    return prediction


def lag_baseline(split, lag_weeks):
    """Average the same weekdays from the supplied history. lag_weeks=1 is last week."""
    history = split["x_raw"]  # (n, 28), oldest at column 0
    prediction = np.zeros_like(split["y_raw"], dtype=np.float64)
    for horizon in range(HORIZON):
        # Position of the forecast day if it were appended after the 28-day history.
        # Same weekday k weeks earlier sits 7*k days before that position.
        columns = [LOOKBACK + horizon - 7 * week for week in lag_weeks]
        if any(column < 0 or column >= LOOKBACK for column in columns):
            raise ValueError("Baseline lag falls outside the 28-day history.")
        prediction[:, horizon] = history[:, columns].mean(axis=1)
    return prediction


def candidate_predictions(scaled_pred, split, meta, closed_weekdays):
    raw = inverse_scale(scaled_pred, split["ingredient_idx"], meta)
    plain = apply_nonnegative_and_closures(raw, split["origin"], closed_weekdays=[])
    calendar = apply_nonnegative_and_closures(raw, split["origin"], closed_weekdays=closed_weekdays)
    return {"A": plain, "B": calendar}


def choose_candidate(scored):
    """Highest validation median R² wins. Mean WAPE breaks a tie."""
    ranking = sorted(scored, key=lambda item: (item["summary"]["median_r2"], -item["summary"]["mean_wape"]))
    return ranking[-1]


def plot_loss(history, path):
    epochs = [row["epoch"] for row in history]
    plt.figure(figsize=(8, 4.5))
    plt.plot(epochs, [row["train_loss"] for row in history], label="Training loss")
    plt.plot(epochs, [row["val_loss"] for row in history], label="Validation loss")
    plt.xlabel("Epoch")
    plt.ylabel("Huber loss (scaled quantities)")
    plt.title("LSTM training and validation loss")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_series(dates, actual, predicted, title, ylabel, path):
    plt.figure(figsize=(10, 4.5))
    plt.plot(dates, actual, label="Actual", linewidth=1.2)
    plt.plot(dates, predicted, label="Predicted", linewidth=1.2)
    plt.xlabel("Date")
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_seven_day(origin, actual, predicted, title, ylabel, path):
    dates = pd.to_datetime(origin) + pd.to_timedelta(np.arange(HORIZON), unit="D")
    labels = [day.strftime("%m-%d") for day in dates]
    positions = np.arange(HORIZON)
    plt.figure(figsize=(8, 4.5))
    plt.bar(positions - 0.18, actual, width=0.36, label="Actual")
    plt.bar(positions + 0.18, predicted, width=0.36, label="Predicted")
    plt.xticks(positions, labels)
    plt.xlabel("Forecast date")
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_baseline_bars(summaries, path):
    names = list(summaries.keys())
    values = [summaries[name]["median_r2"] for name in names]
    plt.figure(figsize=(8, 4.5))
    positions = np.arange(len(names))
    plt.bar(positions, values)
    for position, value in zip(positions, values):
        plt.text(position, value + 0.03, f"{value:.3f}", ha="center", va="bottom")
    plt.xticks(positions, names, rotation=15, ha="right")
    plt.ylabel("Median R² across 41 ingredients")
    plt.title("2025 test: LSTM and baselines")
    plt.ylim(min(0, min(values) - 0.05), 1.0)
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def plot_r2_distribution(table, path):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    ordered = table.sort_values("r2")
    plt.figure(figsize=(10, 8))
    unit_color = {"kg": "C0", "L": "C1", "pieces": "C2"}
    colors = [unit_color[unit] for unit in ordered["unit"]]
    plt.barh(ordered["product_name"], ordered["r2"], color=colors)
    plt.axvline(0.70, color="black", linestyle="--", linewidth=1)
    plt.xlabel("R² on 2025 overlapping 7-day forecasts")
    plt.title("Test R² by ingredient")
    plt.legend(
        handles=[
            Patch(facecolor="C0", label="kg"),
            Patch(facecolor="C1", label="L"),
            Line2D([0], [0], color="C2", linewidth=8, label="pieces"),
            Line2D([0], [0], color="black", linestyle="--", label="R² = 0.70"),
        ]
    )
    plt.tight_layout()
    plt.savefig(path, dpi=140)
    plt.close()


def horizon_zero_series(split, prediction, product_index):
    """One value per forecast origin: the prediction for the first forecast day."""
    mask = split["ingredient_idx"] == product_index
    order = np.argsort(split["origin"][mask])
    return (
        split["origin"][mask][order],
        split["y_raw"][mask, 0][order],
        prediction[mask, 0][order],
    )


def main():
    started = time.perf_counter()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu"
    print(f"Device: {device} ({gpu_name})")
    if device.type != "cuda":
        raise RuntimeError("CUDA is not available in this interpreter. Training was not started.")

    for folder in (MODEL_PATH.parent, METRIC_DIR, FIGURE_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    frame = load_panel(DATA_PATH)
    meta, splits = build_windows(frame)
    n_ingredients = len(meta["product_ids"])
    print(
        "Windows:",
        {name: len(splits[name]["origin"]) for name in ("train", "val", "test")},
    )

    smoke_test(n_ingredients, device)
    train_loader = make_loader(splits["train"], shuffle=True)
    val_loader = make_loader(splits["val"], shuffle=False)

    model, history, best_epoch, best_loss = train_model(
        n_ingredients, train_loader, val_loader, device, use_calendar=False
    )
    val_scaled = predict_scaled(model, splits["val"], device)
    val_candidates = candidate_predictions(
        val_scaled, splits["val"], meta, CONFIGURED_CLOSED_WEEKDAYS
    )

    baselines_val = {
        "previous_week": lag_baseline(splits["val"], lag_weeks=[1]),
        "last_four_same_weekdays": lag_baseline(splits["val"], lag_weeks=[1, 2, 3, 4]),
        "weekday_mean_2022_2023": weekday_mean_baseline(frame, splits["val"], meta),
    }

    scored = []
    for approach, prediction in val_candidates.items():
        table, summary = score_predictions(
            splits["val"]["y_raw"], prediction, splits["val"]["ingredient_idx"], meta
        )
        scored.append(
            {
                "name": f"lstm_{approach}",
                "approach": approach,
                "use_calendar": False,
                "table": table,
                "summary": summary,
                "prediction": prediction,
            }
        )
        print(f"Validation lstm {approach}: median R2 {summary['median_r2']:.3f}  mean WAPE {summary['mean_wape']:.3f}")

    baseline_val_summaries = {}
    for name, prediction in baselines_val.items():
        _, summary = score_predictions(
            splits["val"]["y_raw"], prediction, splits["val"]["ingredient_idx"], meta
        )
        baseline_val_summaries[name] = summary
        print(f"Validation {name}: median R2 {summary['median_r2']:.3f}  mean WAPE {summary['mean_wape']:.3f}")

    selected = choose_candidate(scored)
    best_baseline_r2 = max(item["median_r2"] for item in baseline_val_summaries.values())
    # A calendar input is justified only when the consumption-only LSTM loses
    # to a simple weekday method on validation.
    if selected["summary"]["median_r2"] + 0.02 < best_baseline_r2:
        print("Validation LSTM is behind the baselines. Training one calendar-aware LSTM.")
        calendar_model, calendar_history, calendar_epoch, calendar_loss = train_model(
            n_ingredients, train_loader, val_loader, device, use_calendar=True
        )
        calendar_scaled = predict_scaled(calendar_model, splits["val"], device)
        calendar_candidates = candidate_predictions(
            calendar_scaled, splits["val"], meta, CONFIGURED_CLOSED_WEEKDAYS
        )
        for approach, prediction in calendar_candidates.items():
            table, summary = score_predictions(
                splits["val"]["y_raw"], prediction, splits["val"]["ingredient_idx"], meta
            )
            scored.append(
                {
                    "name": f"lstm_calendar_{approach}",
                    "approach": approach,
                    "use_calendar": True,
                    "table": table,
                    "summary": summary,
                    "prediction": prediction,
                }
            )
            print(
                f"Validation calendar {approach}: "
                f"median R2 {summary['median_r2']:.3f}  mean WAPE {summary['mean_wape']:.3f}"
            )
        selected = choose_candidate(scored)
        if selected["use_calendar"]:
            model = calendar_model
            history = calendar_history
            best_epoch = calendar_epoch
            best_loss = calendar_loss
    else:
        print("Keeping the consumption-only LSTM. It is not behind the validation baselines.")

    closed_weekdays = CONFIGURED_CLOSED_WEEKDAYS if selected["approach"] == "B" else []
    meta["closed_weekdays"] = closed_weekdays
    meta["approach"] = selected["approach"]
    meta["use_calendar"] = selected["use_calendar"]
    meta["selected_on"] = "2024 validation median R2, tie-break mean WAPE"
    meta["hyperparameters"] = {
        "batch_size": BATCH_SIZE,
        "learning_rate": LEARNING_RATE,
        "max_epochs": MAX_EPOCHS,
        "patience": PATIENCE,
        "loss": "Huber delta=1.0 on per-ingredient z-scores",
        "optimizer": "Adam",
        "best_epoch": best_epoch,
        "best_val_huber": best_loss,
    }

    test_scaled = predict_scaled(model, splits["test"], device)
    test_raw = inverse_scale(test_scaled, splits["test"]["ingredient_idx"], meta)
    test_pred = apply_nonnegative_and_closures(test_raw, splits["test"]["origin"], closed_weekdays)
    test_table, test_summary = score_predictions(
        splits["test"]["y_raw"], test_pred, splits["test"]["ingredient_idx"], meta
    )

    baselines_test = {
        "Previous week": lag_baseline(splits["test"], lag_weeks=[1]),
        "Last 4 weekdays": lag_baseline(splits["test"], lag_weeks=[1, 2, 3, 4]),
        "Weekday mean": weekday_mean_baseline(frame, splits["test"], meta),
    }
    test_baseline_summaries = {}
    for name, prediction in baselines_test.items():
        _, summary = score_predictions(
            splits["test"]["y_raw"], prediction, splits["test"]["ingredient_idx"], meta
        )
        test_baseline_summaries[name] = summary
        print(f"Test {name}: median R2 {summary['median_r2']:.3f}")
    print(
        f"Test selected LSTM: median R2 {test_summary['median_r2']:.3f}  "
        f"mean WAPE {test_summary['mean_wape']:.3f}"
    )

    checkpoint = {
        "state_dict": {key: value.detach().cpu() for key, value in model.state_dict().items()},
        "model_config": {
            "n_ingredients": n_ingredients,
            "hidden_size": HIDDEN_SIZE,
            "embed_size": EMBED_SIZE,
            "horizon": HORIZON,
            "lookback": LOOKBACK,
            "use_calendar": selected["use_calendar"],
        },
        "model_version": MODEL_VERSION,
        "best_epoch": best_epoch,
        "best_val_huber": best_loss,
    }
    torch.save(checkpoint, MODEL_PATH)
    with open(PREPROCESS_PATH, "wb") as handle:
        pickle.dump(meta, handle)

    # Inference check against one saved test window, after the files exist.
    check_index = int(np.where(splits["test"]["ingredient_idx"] == 0)[0][100])
    product_id = meta["product_ids"][0]
    result = predict_demand(
        product_id,
        splits["test"]["x_raw"][check_index].tolist(),
        str(splits["test"]["origin"][check_index]),
        closed_weekdays=closed_weekdays,
    )
    expected = test_pred[check_index]
    got = np.asarray([row["quantity"] for row in result["daily_predictions"]])
    if not np.allclose(got, expected, atol=0.0015):
        raise RuntimeError(f"Inference mismatch. expected {expected}, got {got}")
    weekly = sum(row["quantity"] for row in result["daily_predictions"])
    if abs(weekly - result["weekly_total"]) > 1e-9:
        raise RuntimeError("Weekly total does not equal the sum of the seven days.")
    print(f"Inference check passed for {product_id} starting {result['forecast_start_date']}.")

    duration = time.perf_counter() - started
    test_table.to_csv(METRIC_DIR / "per_ingredient_test.csv", index=False)
    selected["table"].to_csv(METRIC_DIR / "per_ingredient_validation.csv", index=False)
    pd.DataFrame(history).to_csv(METRIC_DIR / "training_loss.csv", index=False)

    payload = {
        "device": str(device),
        "gpu": gpu_name,
        "duration_seconds": round(duration, 1),
        "best_epoch": best_epoch,
        "best_val_huber": best_loss,
        "selected_model": selected["name"],
        "use_calendar": selected["use_calendar"],
        "closure_approach": selected["approach"],
        "closed_weekdays": closed_weekdays,
        "window_counts": {name: int(len(splits[name]["origin"])) for name in splits},
        "validation_lstm": {item["name"]: item["summary"] for item in scored},
        "validation_baselines": baseline_val_summaries,
        "test_lstm": test_summary,
        "test_baselines": test_baseline_summaries,
        "evaluation": meta["evaluation"],
    }
    with open(METRIC_DIR / "lstm_metrics.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    plot_loss(history, FIGURE_DIR / "training_validation_loss.png")
    plot_r2_distribution(test_table, FIGURE_DIR / "r2_by_ingredient.png")
    plot_baseline_bars(
        {"LSTM": test_summary, **test_baseline_summaries},
        FIGURE_DIR / "lstm_vs_baselines.png",
    )

    tomato_index = meta["products"]["ING001"]["index"]
    eggs_index = meta["products"]["ING021"]["index"]
    worst = test_table.sort_values("r2").iloc[0]
    worst_index = meta["products"][worst["product_id"]]["index"]
    second_worst = test_table.sort_values("r2").iloc[1]
    second_index = meta["products"][second_worst["product_id"]]["index"]

    for product_index, filename in (
        (tomato_index, "actual_vs_predicted_tomato.png"),
        (eggs_index, "actual_vs_predicted_eggs.png"),
        (worst_index, "actual_vs_predicted_lowest_r2.png"),
    ):
        dates, actual, predicted = horizon_zero_series(splits["test"], test_pred, product_index)
        product = meta["products"][meta["product_ids"][product_index]]
        plot_series(
            pd.to_datetime(dates),
            actual,
            predicted,
            f"{product['name']} — day-1 forecast, 2025 test",
            f"Quantity ({product['unit']})",
            FIGURE_DIR / filename,
        )

    example_index = int(np.where(splits["test"]["ingredient_idx"] == tomato_index)[0][40])
    tomato = meta["products"]["ING001"]
    plot_seven_day(
        splits["test"]["origin"][example_index],
        splits["test"]["y_raw"][example_index],
        test_pred[example_index],
        f"Tomato 7-day forecast from {pd.Timestamp(splits['test']['origin'][example_index]).date()}",
        f"Quantity ({tomato['unit']})",
        FIGURE_DIR / "seven_day_example_tomato.png",
    )
    low_index = int(np.where(splits["test"]["ingredient_idx"] == worst_index)[0][40])
    low_product = meta["products"][worst["product_id"]]
    plot_seven_day(
        splits["test"]["origin"][low_index],
        splits["test"]["y_raw"][low_index],
        test_pred[low_index],
        f"{low_product['name']} 7-day forecast from {pd.Timestamp(splits['test']['origin'][low_index]).date()}",
        f"Quantity ({low_product['unit']})",
        FIGURE_DIR / "seven_day_example_low_performing.png",
    )
    dates, actual, predicted = horizon_zero_series(splits["test"], test_pred, second_index)
    second_product = meta["products"][second_worst["product_id"]]
    plot_series(
        pd.to_datetime(dates),
        actual,
        predicted,
        f"{second_product['name']} — second-lowest test R², day-1 forecast",
        f"Quantity ({second_product['unit']})",
        FIGURE_DIR / "actual_vs_predicted_second_lowest_r2.png",
    )

    print(f"Saved model to {MODEL_PATH}")
    print(f"Finished in {duration:.1f} seconds.")


if __name__ == "__main__":
    main()
