"""V6 causal feature engineering and leakage-safe window builder.

Contract
--------
* Inputs are exactly the original 14 columns:
  DATE, RESTAURANT_ID, PRODUCT_ID, PRODUCT_NAME, CATEGORY, UNIT, DAY_OF_WEEK,
  MONTH, YEAR, IS_WEEKEND, CUSTOMER_COUNT, PREDICTED_NEXT_QUALITY_LIMIT_DATE,
  QUOTED_SUPPLIER_UNIT_PRICE_MAD, DAILY_QUANTITY_USED.
* No advance-planning table is ever read, merged or accepted.  In particular
  known_7_days_ahead.csv is never opened by V6.
* For a forecast made at origin t (first target day), every history input is at
  a date <= t-1; future covariates at t..t+6 are calendar facts plus a
  store-level closure weekday learned from the training years only.
* Supplier prices and quality-limit dates are neither future inputs nor model
  features.  Future realised customers/quantities are never model inputs.
* All scalers, closure weekdays, optional linear trend factors and optional
  cross-ingredient PCA loadings are fitted on the declared training range only.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_ORIG = ROOT / "data" / "StockWise_LSTM_14_Columns_2022_2025.csv"
DATA_NEW = ROOT / "StockWise_LSTM_Training_Dataset" / "data"
DATA_MULTI = DATA_NEW / "stockwise_synthetic_multi_restaurant_2021_2025.csv"
DATA_SINGLE = DATA_NEW / "stockwise_synthetic_single_restaurant_2022_2025.csv"

TARGET = "DAILY_QUANTITY_USED"
HORIZON = 7
EXPECTED_COLUMNS = [
    "DATE", "RESTAURANT_ID", "PRODUCT_ID", "PRODUCT_NAME", "CATEGORY", "UNIT",
    "DAY_OF_WEEK", "MONTH", "YEAR", "IS_WEEKEND", "CUSTOMER_COUNT",
    "PREDICTED_NEXT_QUALITY_LIMIT_DATE", "QUOTED_SUPPLIER_UNIT_PRICE_MAD",
    "DAILY_QUANTITY_USED",
]
PLAN_COLUMNS = [
    "KNOWN_FROM_DATE", "RESERVATIONS_KNOWN_7D", "PLANNED_OPEN", "PLANNED_EVENT",
]

DATASETS = {
    "multi": {
        "path": DATA_MULTI, "synthetic": True,
        "train": ("2021-01-01", "2023-12-31"),
        "val": ("2024-01-01", "2024-12-31"),
        "test": ("2025-01-01", "2025-12-31"),
    },
    "single": {
        "path": DATA_SINGLE, "synthetic": True,
        "train": ("2022-01-01", "2023-12-31"),
        "val": ("2024-01-01", "2024-12-31"),
        "test": ("2025-01-01", "2025-12-31"),
    },
    "original": {
        "path": DATA_ORIG, "synthetic": False,
        "train": ("2022-01-01", "2023-12-31"),
        "val": ("2024-01-01", "2024-12-31"),
        "test": ("2025-01-01", "2025-12-31"),
    },
}

# ---------------------------------------------------------------------------
# Feature registry.  Every channel is causal at the day it describes.
# ---------------------------------------------------------------------------
CH_BASE = [
    "own_z", "own_zero", "own_lag1_z", "own_lag7_z", "own_lag14_z",
    "own_roll7_mean_z", "own_roll14_mean_z", "own_roll28_mean_z",
    "own_roll28_std_z", "own_share_z", "store_total_z", "store_customer_z",
    "weekday_sin", "weekday_cos", "doy_sin", "doy_cos",
    "own_per_customer_z", "own_roll7_per_customer_z",
]
CH_CAL_HIST = [
    "month_sin", "month_cos", "year_lin", "is_weekend", "closed_fixed_hist",
]
CH_LONG = [
    "own_lag28_z", "own_roll56_mean_z", "own_roll56_std_z",
    "own_ema7_z", "own_ema28_z", "own_surprise_weekday_z", "own_roll7_std_z",
]
CH_CUST = [
    "customer_lag1_z", "customer_roll7_mean_z", "customer_roll28_mean_z",
    "customer_ema7_z", "customer_surprise_weekday_z",
]
CH_STORE = [
    "store_total_roll7_mean_z", "store_total_roll28_mean_z",
]
CH_SHARE = [
    "own_share_roll7_mean_z", "own_share_roll28_mean_z",
    "own_per_customer_roll28_mean_z",
]
CH_RICH_EXTRA = CH_CAL_HIST + CH_LONG + CH_CUST + CH_STORE + CH_SHARE
CH_PCA = ["pca_f1", "pca_f2", "pca_f3", "pca_recon_z", "pca_recon_roll7_z"]
CH_PROF = ["own_weekday_profile_z", "own_month_profile_z"]

FUT_V5 = [f"dow_{i}" for i in range(7)] + ["doy_sin", "doy_cos"]
FUT_RICH = ([f"dow_{i}" for i in range(7)] +
            [f"month_{m}" for m in range(1, 13)] +
            ["year_lin", "doy_sin", "doy_cos", "fixed_closed"])
FUT_PROF = FUT_RICH + ["wk_profile_z", "mo_profile_z"]

FEATURE_SETS = {
    "v5core": {"channels": list(CH_BASE), "future": list(FUT_V5)},
    "v5cal": {"channels": list(CH_BASE), "future": list(FUT_RICH)},
    "prof": {"channels": list(CH_BASE) + list(CH_PROF), "future": list(FUT_PROF)},
    "rich": {"channels": list(CH_BASE) + list(CH_RICH_EXTRA),
             "future": list(FUT_RICH)},
    "rich_prof": {"channels": list(CH_BASE) + list(CH_RICH_EXTRA) + list(CH_PROF),
                  "future": list(FUT_PROF)},
    "rich_pca": {"channels": list(CH_BASE) + list(CH_RICH_EXTRA) + list(CH_PCA),
                 "future": list(FUT_RICH)},
    "rich_pca_prof": {"channels": list(CH_BASE) + list(CH_RICH_EXTRA) + list(CH_PCA) + list(CH_PROF),
                      "future": list(FUT_PROF)},
}

LEVEL_NAMES = [
    "own_z_28d_mean", "own_z_7d_mean", "own_trend_7_28", "own_z_last",
    "cust_z_28d_mean", "cust_z_7d_mean", "cust_z_last",
    "own_share_z_28d_mean", "own_share_z_last",
    "store_total_z_28d_mean", "own_per_customer_z_28d_mean",
    "own_z_ema28", "cust_z_ema28",
]
MIN_ORIGIN_EXTRA = 55  # guarantees full 56-day rolling windows from real history


def validate_contract(frame: pd.DataFrame, columns: list[str] | None = None) -> None:
    cols = list(frame.columns) if columns is None else list(columns)
    if cols != EXPECTED_COLUMNS:
        missing = [c for c in EXPECTED_COLUMNS if c not in cols]
        extra = [c for c in cols if c not in EXPECTED_COLUMNS]
        raise ValueError(f"14-column contract violated: missing={missing} extra={extra}")


def load_panel(dataset: str) -> pd.DataFrame:
    """Load a dataset using only its original 14 columns (no plan join)."""
    spec = DATASETS[dataset]
    frame = pd.read_csv(spec["path"], parse_dates=["DATE"])
    validate_contract(frame)
    required = ["DATE", "RESTAURANT_ID", "PRODUCT_ID", "CUSTOMER_COUNT", TARGET]
    if frame[required].isna().any().any():
        raise ValueError("missing values in required columns")
    frame = frame.sort_values(["RESTAURANT_ID", "DATE", "PRODUCT_ID"]).reset_index(drop=True)
    return frame


def _series_key(store: str, pid: str) -> str:
    return f"{store}|{pid}"


def _trend_factor(growth: float, years, ref_year: float = 2022.0, enabled: bool = True):
    years = np.asarray(years, dtype=np.float64)
    if not enabled:
        return np.ones_like(years, dtype=np.float64)
    return 1.0 + float(growth) * (years - float(ref_year))


def trend_factor(scalers: dict, dates) -> np.ndarray:
    tr = scalers.get("trend", {"enabled": False, "growth": 0.0, "ref_year": 2022.0})
    years = pd.DatetimeIndex(pd.to_datetime(dates)).year.to_numpy(dtype=np.float64)
    return _trend_factor(float(tr.get("growth", 0.0)), years,
                         float(tr.get("ref_year", 2022.0)), bool(tr.get("enabled", False)))


def _estimate_linear_growth(sub: pd.DataFrame) -> float:
    daily = sub.groupby("DATE", sort=True)[TARGET].sum()
    years = pd.DatetimeIndex(daily.index).year.to_numpy(dtype=np.float64)
    unique = np.unique(years)
    if len(unique) < 2:
        return 0.0
    yearly_mean = np.array([daily.to_numpy()[years == y].mean() for y in unique], dtype=np.float64)
    if yearly_mean.mean() <= 0:
        return 0.0
    slope, intercept = np.polyfit(unique - 2022.0, yearly_mean, 1)
    # Relative growth of the linear trend level at the reference year.
    level_at_ref = intercept
    if level_at_ref <= 0:
        level_at_ref = float(yearly_mean.mean())
    g = float(slope / level_at_ref)
    return float(np.clip(g, -0.25, 0.25))


def _fit_cross_pca(frame: pd.DataFrame, scalers: dict, fit_start: str, fit_end: str,
                   k: int = 3) -> dict:
    """Per-store PCA loadings fit on training-range standardised quantities only."""
    sub = frame[(frame["DATE"] >= pd.Timestamp(fit_start)) &
                (frame["DATE"] <= pd.Timestamp(fit_end))]
    out = {"k": int(k), "components": {}, "explained_var_ratio": {}}
    for store in sorted(frame["RESTAURANT_ID"].unique()):
        g = sub[sub["RESTAURANT_ID"] == store]
        pids = sorted(g["PRODUCT_ID"].unique())
        piv = g.pivot(index="DATE", columns="PRODUCT_ID", values=TARGET).sort_index()[pids]
        dates = pd.DatetimeIndex(piv.index)
        tf = trend_factor(scalers, dates)
        Z = piv.to_numpy(dtype=np.float64).T / tf[None, :]      # (nP, T)
        means = np.array([scalers["series"][_series_key(store, p)]["mean"] for p in pids])
        stds = np.array([scalers["series"][_series_key(store, p)]["std"] for p in pids])
        Z = (Z - means[:, None]) / stds[:, None]
        Z = Z - Z.mean(axis=1, keepdims=True)
        cov = (Z @ Z.T) / max(Z.shape[1] - 1, 1)
        vals, vecs = np.linalg.eigh(cov)
        order = np.argsort(vals)[::-1]
        vals, vecs = vals[order], vecs[:, order]
        kk = min(int(k), len(pids))
        comps = vecs[:, :kk].T.copy()                           # (k, nP)
        for j in range(kk):
            if comps[j, np.argmax(np.abs(comps[j]))] < 0:
                comps[j] *= -1.0
        # map component columns back to the global product order used elsewhere
        global_pids = scalers["product_ids"]
        comp_global = np.zeros((kk, len(global_pids)), dtype=np.float64)
        pos = {p: i for i, p in enumerate(global_pids)}
        for loc, p in enumerate(pids):
            comp_global[:, pos[p]] = comps[:, loc]
        total_var = float(vals.sum()) or 1.0
        out["components"][store] = comp_global.tolist()
        out["explained_var_ratio"][store] = (vals[:kk] / total_var).tolist()
    return out


def fit_scalers(frame: pd.DataFrame, dataset: str, feature_set: str = "rich",
                fit_start: str | None = None, fit_end: str | None = None,
                detrend: bool = False, pca_k: int = 3) -> dict:
    """Fit scalers/closure weekdays/optional trend/PCA on the training range only."""
    validate_contract(frame)
    if feature_set not in FEATURE_SETS:
        raise ValueError(f"unknown feature_set {feature_set}")
    spec = DATASETS[dataset]
    t0s, t1s = spec["train"]
    if fit_start is None:
        fit_start = t0s
    if fit_end is None:
        fit_end = t1s
    t0, t1 = pd.Timestamp(fit_start), pd.Timestamp(fit_end)
    sub = frame[(frame["DATE"] >= t0) & (frame["DATE"] <= t1)]
    if sub.empty:
        raise ValueError("empty scaler fit range")
    fs = FEATURE_SETS[feature_set]
    channels = list(fs["channels"])
    future_names = list(fs["future"])

    growth = _estimate_linear_growth(sub) if detrend else 0.0
    trend = {"enabled": bool(detrend), "growth": float(growth), "ref_year": 2022.0}

    products = sorted(frame["PRODUCT_ID"].unique())
    stores = sorted(frame["RESTAURANT_ID"].unique())
    series, store_sc = {}, {}
    for store in stores:
        gs = sub[sub["RESTAURANT_ID"] == store]
        for pid in sorted(gs["PRODUCT_ID"].unique()):
            g = gs[gs["PRODUCT_ID"] == pid].sort_values("DATE")
            q = g[TARGET].to_numpy(dtype=np.float64)
            tf = trend_factor({"trend": trend}, g["DATE"])
            qa = q / tf
            mean, std = float(qa.mean()), float(qa.std())
            if std < 1e-6:
                std = 1.0
            series[_series_key(store, pid)] = {"mean": mean, "std": std}
    # store-level daily aggregates
    for store in stores:
        gs = sub[sub["RESTAURANT_ID"] == store]
        day = gs.groupby("DATE", sort=True).agg(
            total=(TARGET, "sum"), customers=("CUSTOMER_COUNT", "first")
        ).reset_index()
        tf = trend_factor({"trend": trend}, day["DATE"])
        total = day["total"].to_numpy(dtype=np.float64) / tf
        cust = day["customers"].to_numpy(dtype=np.float64) / tf
        dows = pd.DatetimeIndex(day["DATE"]).dayofweek.to_numpy()
        zero = day["customers"].to_numpy(dtype=np.float64) == 0.0
        frac = pd.Series(zero.astype(float)).groupby(dows).mean()
        closure_dow = int(frac.idxmax())
        store_sc[store] = {
            "customer_mean": float(cust.mean()),
            "customer_std": float(cust.std()) or 1.0,
            "total_mean": float(total.mean()),
            "total_std": float(total.std()) or 1.0,
            "closure_dow": closure_dow,
            "closure_zero_frac": float(frac.max()),
            "zero_cust_frac": float(zero.mean()),
        }
    # per-series share and per-customer scalers (trend cancels in both ratios)
    tmp = sub[["DATE", "RESTAURANT_ID", "PRODUCT_ID", TARGET, "CUSTOMER_COUNT"]].copy()
    totals = tmp.groupby(["RESTAURANT_ID", "DATE"])[TARGET].transform("sum").to_numpy()
    tmp["share"] = np.divide(tmp[TARGET].to_numpy(), totals,
                             out=np.zeros(len(tmp)), where=totals > 0)
    tmp["qpc"] = tmp[TARGET].to_numpy() / np.maximum(tmp["CUSTOMER_COUNT"].to_numpy(), 1.0)
    for (store, pid), g in tmp.groupby(["RESTAURANT_ID", "PRODUCT_ID"], sort=True):
        rec = series[_series_key(store, pid)]
        for col in ("share", "qpc"):
            a = g[col].to_numpy(dtype=np.float64)
            rec[f"{col}_mean"] = float(a.mean())
            rec[f"{col}_std"] = float(a.std()) or 1.0
    scalers = {
        "dataset": dataset,
        "feature_set": feature_set,
        "mode": "core",
        "fit_start": str(pd.Timestamp(fit_start).date()),
        "fit_end": str(pd.Timestamp(fit_end).date()),
        "series": series,
        "series_keys": list(series.keys()),
        "stores": store_sc,
        "channels": channels,
        "future_cov_names": future_names,
        "target": TARGET,
        "synthetic": bool(spec["synthetic"]),
        "product_ids": products,
        "store_ids": stores,
        "level_names": list(LEVEL_NAMES),
        "trend": trend,
        "detrend": bool(detrend),
        "postprocess_zero_closure": True,
        "min_origin_extra": int(MIN_ORIGIN_EXTRA),
        "horizon": int(HORIZON),
    }
    if any(c in CH_PCA for c in channels):
        scalers["cross_pca"] = _fit_cross_pca(frame, scalers, fit_start, fit_end, pca_k)
    return scalers


def with_channels(scalers: dict, channels: list[str] | None = None,
                  future: list[str] | None = None) -> dict:
    """Return a shallow scaler copy with a different channel/future selection."""
    out = dict(scalers)
    out["channels"] = list(scalers["channels"] if channels is None else channels)
    out["future_cov_names"] = list(scalers["future_cov_names"] if future is None else future)
    return out


# ---------------------------------------------------------------------------
# Causal features per store
# ---------------------------------------------------------------------------
def _lag(a: np.ndarray, lag: int) -> np.ndarray:
    if lag <= 0:
        return a.copy()
    out = np.zeros_like(a)
    if lag < len(a):
        out[lag:] = a[:-lag]
    return out


def _roll_mean(a: np.ndarray, w: int) -> np.ndarray:
    return pd.Series(a).rolling(w, min_periods=w).mean().fillna(0.0).to_numpy()


def _roll_std(a: np.ndarray, w: int) -> np.ndarray:
    return pd.Series(a).rolling(w, min_periods=w).std(ddof=0).fillna(0.0).to_numpy()


def _ema(a: np.ndarray, span: int) -> np.ndarray:
    return pd.Series(a).ewm(span=span, adjust=False).mean().to_numpy()


def _weekday_surprise(a: np.ndarray) -> np.ndarray:
    return a - np.mean([_lag(a, 7), _lag(a, 14), _lag(a, 21), _lag(a, 28)], axis=0)


def _store_features(frame: pd.DataFrame, store: str, scalers: dict,
                    need_pca: bool | None = None) -> dict:
    """Build all causal feature arrays for one store.

    Feature value at index t uses observations at indices <= t only.
    """
    g = frame[frame["RESTAURANT_ID"] == store]
    if g.empty:
        raise ValueError(f"store {store} absent")
    pids = sorted(g["PRODUCT_ID"].unique())
    global_pids = scalers["product_ids"]
    nP = len(pids)
    pivot = g.pivot(index="DATE", columns="PRODUCT_ID", values=TARGET).sort_index()
    pivot = pivot.reindex(columns=pids)
    dates = pivot.index.to_numpy(dtype="datetime64[D]")
    T = len(dates)
    Q = pivot.to_numpy(dtype=np.float64).T                      # raw (nP,T)
    day = g.groupby("DATE", sort=True).agg(
        customers=("CUSTOMER_COUNT", "first")
    ).reindex(pivot.index)
    cust_raw = day["customers"].to_numpy(dtype=np.float64)
    tf = trend_factor(scalers, dates)
    Q_adj = Q / tf[None, :]
    cust_adj = cust_raw / tf
    tot_adj = Q_adj.sum(axis=0)
    s_sc = scalers["stores"][store]
    total_z = (tot_adj - s_sc["total_mean"]) / s_sc["total_std"]
    cust_z = (cust_adj - s_sc["customer_mean"]) / s_sc["customer_std"]
    closure_dow = int(s_sc["closure_dow"])

    # global channel dictionary (store-level or product-level arrays)
    dow = pd.DatetimeIndex(dates).dayofweek.to_numpy(dtype=np.float64)
    doy = pd.DatetimeIndex(dates).dayofyear.to_numpy(dtype=np.float64)
    month = pd.DatetimeIndex(dates).month.to_numpy(dtype=np.float64)
    year = pd.DatetimeIndex(dates).year.to_numpy(dtype=np.float64)
    store_channels = {
        "store_total_z": total_z,
        "store_customer_z": cust_z,
        "weekday_sin": np.sin(2.0 * np.pi * dow / 7.0),
        "weekday_cos": np.cos(2.0 * np.pi * dow / 7.0),
        "doy_sin": np.sin(2.0 * np.pi * doy / 365.25),
        "doy_cos": np.cos(2.0 * np.pi * doy / 365.25),
        "month_sin": np.sin(2.0 * np.pi * month / 12.0),
        "month_cos": np.cos(2.0 * np.pi * month / 12.0),
        "year_lin": (year - 2022.0) / 2.0,
        "is_weekend": (dow >= 5).astype(np.float64),
        "closed_fixed_hist": (dow == closure_dow).astype(np.float64),
        "customer_lag1_z": _lag(cust_z, 1),
        "customer_roll7_mean_z": _roll_mean(cust_z, 7),
        "customer_roll28_mean_z": _roll_mean(cust_z, 28),
        "customer_ema7_z": _ema(cust_z, 7),
        "customer_surprise_weekday_z": _weekday_surprise(cust_z),
        "store_total_roll7_mean_z": _roll_mean(total_z, 7),
        "store_total_roll28_mean_z": _roll_mean(total_z, 28),
    }
    # per-product arrays (nP,T)
    qz_all = np.zeros((nP, T), dtype=np.float64)
    prod_vals: dict[str, np.ndarray] = {name: np.zeros((nP, T), dtype=np.float64)
                                        for name in [
        "own_z", "own_zero", "own_lag1_z", "own_lag7_z", "own_lag14_z",
        "own_lag28_z", "own_roll7_mean_z", "own_roll14_mean_z",
        "own_roll28_mean_z", "own_roll56_mean_z", "own_roll28_std_z",
        "own_roll56_std_z", "own_roll7_std_z", "own_ema7_z", "own_ema28_z",
        "own_surprise_weekday_z", "own_share_z", "own_share_roll7_mean_z",
        "own_share_roll28_mean_z", "own_per_customer_z",
        "own_roll7_per_customer_z", "own_per_customer_roll28_mean_z",
        "own_weekday_profile_z", "own_month_profile_z",
    ]}
    share_all = np.zeros((nP, T), dtype=np.float64)
    qpc_all = np.zeros((nP, T), dtype=np.float64)
    for j, pid in enumerate(pids):
        sc = scalers["series"].get(_series_key(store, pid))
        if sc is None:
            raise KeyError(f"missing scaler for {store}|{pid}")
        q_adj = Q_adj[j]
        qz = (q_adj - sc["mean"]) / sc["std"]
        qz_all[j] = qz
        share = np.divide(Q[j], Q.sum(axis=0), out=np.zeros(T), where=Q.sum(axis=0) > 0)
        share_all[j] = share
        share_z = (share - sc["share_mean"]) / sc["share_std"]
        qpc = Q[j] / np.maximum(cust_raw, 1.0)
        qpc_all[j] = qpc
        qpc_z = (qpc - sc["qpc_mean"]) / sc["qpc_std"]
        prod_vals["own_z"][j] = qz
        prod_vals["own_zero"][j] = (Q[j] == 0).astype(np.float64)
        prod_vals["own_lag1_z"][j] = _lag(qz, 1)
        prod_vals["own_lag7_z"][j] = _lag(qz, 7)
        prod_vals["own_lag14_z"][j] = _lag(qz, 14)
        prod_vals["own_lag28_z"][j] = _lag(qz, 28)
        prod_vals["own_roll7_mean_z"][j] = _roll_mean(qz, 7)
        prod_vals["own_roll14_mean_z"][j] = _roll_mean(qz, 14)
        prod_vals["own_roll28_mean_z"][j] = _roll_mean(qz, 28)
        prod_vals["own_roll56_mean_z"][j] = _roll_mean(qz, 56)
        prod_vals["own_roll7_std_z"][j] = _roll_std(qz, 7)
        prod_vals["own_roll28_std_z"][j] = _roll_std(qz, 28)
        prod_vals["own_roll56_std_z"][j] = _roll_std(qz, 56)
        prod_vals["own_ema7_z"][j] = _ema(qz, 7)
        prod_vals["own_ema28_z"][j] = _ema(qz, 28)
        prod_vals["own_surprise_weekday_z"][j] = _weekday_surprise(qz)
        prod_vals["own_share_z"][j] = share_z
        prod_vals["own_share_roll7_mean_z"][j] = _roll_mean(share_z, 7)
        prod_vals["own_share_roll28_mean_z"][j] = _roll_mean(share_z, 28)
        prod_vals["own_per_customer_z"][j] = qpc_z
        prod_vals["own_roll7_per_customer_z"][j] = _roll_mean(qpc_z, 7)
        prod_vals["own_per_customer_roll28_mean_z"][j] = _roll_mean(qpc_z, 28)

    pca_scores = None
    pca_recon = None
    pca_roll7 = None
    if (need_pca is None and "cross_pca" in scalers) or need_pca:
        cp = scalers.get("cross_pca")
        if cp is not None:
            comps = np.asarray(cp["components"][store], dtype=np.float64)  # (k, nP_all)
            pos = {p: i for i, p in enumerate(global_pids)}
            comps_local = comps[:, [pos[p] for p in pids]]                 # (k, nP)
            pca_scores = comps_local @ qz_all                                # (k,T)
            pca_recon = comps_local.T @ pca_scores                          # (nP,T)
            pca_roll7 = np.vstack([_roll_mean(pca_recon[j], 7) for j in range(nP)])

    # assemble requested channels
    channels = scalers["channels"]
    C = len(channels)
    F = np.zeros((nP, T, C), dtype=np.float32)
    for c, name in enumerate(channels):
        if name in prod_vals:
            F[:, :, c] = prod_vals[name].astype(np.float32)
        elif name in store_channels:
            F[:, :, c] = store_channels[name][None, :].astype(np.float32)
        elif name == "pca_f1":
            F[:, :, c] = pca_scores[0][None, :].astype(np.float32)
        elif name == "pca_f2":
            F[:, :, c] = pca_scores[1][None, :].astype(np.float32)
        elif name == "pca_f3":
            F[:, :, c] = pca_scores[min(2, pca_scores.shape[0] - 1)][None, :].astype(np.float32)
        elif name == "pca_recon_z":
            F[:, :, c] = pca_recon.astype(np.float32)
        elif name == "pca_recon_roll7_z":
            F[:, :, c] = pca_roll7.astype(np.float32)
        else:
            raise KeyError(f"unimplemented feature channel {name}")

    # ---------- causal seasonal decomposition profiles (strictly past-only) ----------
    Wprof = np.zeros((nP, T, 7), dtype=np.float32)
    Mprof = np.zeros((nP, T, 12), dtype=np.float32)
    for d in range(7):
        mask = (dow == d).astype(np.float64)[None, :]
        S = np.cumsum(qz_all * mask, axis=1)
        C = np.cumsum(mask, axis=1)
        Sp = np.zeros_like(S); Sp[:, 1:] = S[:, :-1]
        Cp = np.zeros_like(C); Cp[:, 1:] = C[:, :-1]
        Wprof[:, :, d] = np.divide(Sp, Cp, out=np.zeros_like(Sp), where=Cp > 0).astype(np.float32)
    for m in range(12):
        mask = (month == (m + 1)).astype(np.float64)[None, :]
        S = np.cumsum(qz_all * mask, axis=1)
        C = np.cumsum(mask, axis=1)
        Sp = np.zeros_like(S); Sp[:, 1:] = S[:, :-1]
        Cp = np.zeros_like(C); Cp[:, 1:] = C[:, :-1]
        Mprof[:, :, m] = np.divide(Sp, Cp, out=np.zeros_like(Sp), where=Cp > 0).astype(np.float32)
    dow_idx = pd.DatetimeIndex(dates).dayofweek.to_numpy(dtype=np.int64)
    mon_idx = pd.DatetimeIndex(dates).month.to_numpy(dtype=np.int64) - 1
    prod_vals["own_weekday_profile_z"] = np.take_along_axis(Wprof, dow_idx[None, :, None], axis=2)[:, :, 0].astype(np.float64)
    prod_vals["own_month_profile_z"] = np.take_along_axis(Mprof, mon_idx[None, :, None], axis=2)[:, :, 0].astype(np.float64)

    # ---- causal per-day level features (as of end of each day) ----
    Ld = len(LEVEL_NAMES)
    LEV = np.zeros((nP, T, Ld), dtype=np.float32)
    own_roll28 = prod_vals["own_roll28_mean_z"]
    own_roll7 = prod_vals["own_roll7_mean_z"]
    own_ema28 = prod_vals["own_ema28_z"]
    share_roll28 = prod_vals["own_share_roll28_mean_z"]
    qpc_roll28 = prod_vals["own_per_customer_roll28_mean_z"]
    cust_roll28 = store_channels["customer_roll28_mean_z"]
    cust_roll7 = store_channels["customer_roll7_mean_z"]
    cust_ema28 = store_channels["customer_ema28_z"] if "customer_ema28_z" in store_channels else _ema(cust_z, 28)
    for j in range(nP):
        LEV[j, :, 0] = own_roll28[j]
        LEV[j, :, 1] = own_roll7[j]
        LEV[j, :, 2] = own_roll7[j] - own_roll28[j]
        LEV[j, :, 3] = prod_vals["own_z"][j]
        LEV[j, :, 4] = cust_roll28
        LEV[j, :, 5] = cust_roll7
        LEV[j, :, 6] = cust_z
        LEV[j, :, 7] = share_roll28[j]
        LEV[j, :, 8] = prod_vals["own_share_z"][j]
        LEV[j, :, 9] = store_channels["store_total_roll28_mean_z"]
        LEV[j, :, 10] = qpc_roll28[j]
        LEV[j, :, 11] = own_ema28[j]
        LEV[j, :, 12] = cust_ema28

    return {
        "pids": pids, "dates": dates, "Q": Q, "Q_adj": Q_adj,
        "qz_all": qz_all, "F": F, "LEV": LEV,
        "cust_raw": cust_raw, "cust_adj": cust_adj,
        "open": cust_raw > 0, "tot_raw": Q.sum(axis=0), "tot_adj": tot_adj,
        "closure_dow": closure_dow, "trend_fac": tf, "tf": tf,
        "Wprof": Wprof, "Mprof": Mprof,
    }


def _future_dict(dates: np.ndarray, scalers: dict, store: str) -> dict[str, np.ndarray]:
    """Calendar + learned fixed-closure covariates for target dates (nO,H)."""
    dt = pd.DatetimeIndex(pd.to_datetime(dates))
    dow = dt.dayofweek.to_numpy(dtype=np.int64)
    month = dt.month.to_numpy(dtype=np.int64)
    year = dt.year.to_numpy(dtype=np.float64)
    doy = dt.dayofyear.to_numpy(dtype=np.float64)
    closure_dow = int(scalers["stores"][store]["closure_dow"])
    vals = {}
    eye7 = np.eye(7, dtype=np.float32)
    eye12 = np.eye(12, dtype=np.float32)
    for i in range(7):
        vals[f"dow_{i}"] = eye7[dow, i]
    for m in range(1, 13):
        vals[f"month_{m}"] = eye12[month - 1, m - 1]
    vals["year_lin"] = ((year - 2022.0) / 2.0).astype(np.float32)
    vals["doy_sin"] = np.sin(2.0 * np.pi * doy / 365.25).astype(np.float32)
    vals["doy_cos"] = np.cos(2.0 * np.pi * doy / 365.25).astype(np.float32)
    vals["fixed_closed"] = (dow == closure_dow).astype(np.float32)
    return vals


@dataclass
class SplitData:
    arrays: dict
    dataset: str
    split: str
    mode: str
    scalers: dict
    product_ids: list
    store_ids: list
    product_meta: pd.DataFrame

    def __len__(self):
        return len(self.arrays["idx"])

    def __getitem__(self, k):
        return self.arrays[k]

    def mean_std_by_sample(self):
        if "key_idx" in self.arrays:
            sk = self.scalers["series"]
            series_keys = self.scalers["series_keys"]
            keys_idx = self.arrays["key_idx"]
            means = np.fromiter((sk[series_keys[int(k)]]["mean"] for k in keys_idx),
                                dtype=np.float32, count=len(keys_idx))
            stds = np.fromiter((sk[series_keys[int(k)]]["std"] for k in keys_idx),
                               dtype=np.float32, count=len(keys_idx))
            return means, stds
        store_ids = self.store_ids
        pids = self.product_ids
        keys = [f"{store_ids[s]}|{pids[i]}" for i, s in zip(self.arrays["idx"], self.arrays["store"])]
        means = np.array([self.scalers["series"][k]["mean"] for k in keys], dtype=np.float32)
        stds = np.array([self.scalers["series"][k]["std"] for k in keys], dtype=np.float32)
        return means, stds

    def denormalize_raw(self, z_pred: np.ndarray) -> np.ndarray:
        means, stds = self.mean_std_by_sample()
        raw = z_pred * stds[:, None] + means[:, None]
        return raw * self.arrays["trend"]


def build_split(frame: pd.DataFrame, dataset: str, split: str, scalers: dict,
                lookback: int = 28, stride: int = 1,
                min_origin_extra: int | None = None) -> SplitData:
    """Build windows whose 7 target dates lie inside the split target range."""
    spec = DATASETS[dataset]
    if isinstance(split, str) and split in spec:
        start, end = spec[split]
        split_name = split
    else:
        start, end = split[0], split[1]
        split_name = f"{start}_{end}"
    if min_origin_extra is None:
        min_origin_extra = int(scalers.get("min_origin_extra", MIN_ORIGIN_EXTRA))
    t0, t1 = np.datetime64(pd.Timestamp(start)), np.datetime64(pd.Timestamp(end))
    stores = sorted(frame["RESTAURANT_ID"].unique())
    store_to_i = {s: i for i, s in enumerate(scalers["store_ids"])}
    pids_global = list(scalers["product_ids"])
    pid_to_i = {p: i for i, p in enumerate(pids_global)}
    meta_info = frame[["PRODUCT_ID", "PRODUCT_NAME", "UNIT", "CATEGORY"]].drop_duplicates(
        "PRODUCT_ID").set_index("PRODUCT_ID")
    channels = list(scalers["channels"])
    future_names = list(scalers["future_cov_names"])
    ch_idx = {c: k for k, c in enumerate(channels)}
    L = int(lookback)
    H = HORIZON
    min_origin = L + int(min_origin_extra)
    nFut = len(future_names)

    out_lists = {k: [] for k in (
        "x", "idx", "store", "dow", "fut", "level", "y_z", "y_raw",
        "origin", "open", "base_z", "trend", "closed_target", "key_idx")}
    key_to_idx = {k: i for i, k in enumerate(scalers["series_keys"])}

    for store in stores:
        m = _store_features(frame, store, scalers)
        dates, Q, Q_adj = m["dates"], m["Q"], m["Q_adj"]
        F, LEV = m["F"], m["LEV"]
        T = len(dates)
        lo = max(min_origin, int(np.searchsorted(dates, t0)))
        hi = min(T - H, int(np.searchsorted(dates, t1, side="right")) - H)
        if hi < lo:
            continue
        all_i = np.arange(lo, hi + 1)
        if stride > 1:
            all_i = all_i[::stride]
        nO = len(all_i)
        if nO == 0:
            continue
        nP_local = len(m["pids"])
        nS = nO * nP_local
        hist_idx = all_i[:, None] - L + np.arange(L)[None, :]       # (nO,L)
        tgt_idx = all_i[:, None] + np.arange(H)[None, :]            # (nO,H)
        x_store = np.ascontiguousarray(
            np.transpose(F[:, hist_idx, :], (1, 0, 2, 3)).reshape(nS, L, len(channels))
        )
        idx_store = np.tile(np.asarray([pid_to_i[p] for p in m["pids"]], dtype=np.int64), nO)
        store_arr = np.full(nS, store_to_i[store], dtype=np.int64)
        y_raw_store = np.transpose(Q[:, tgt_idx], (1, 0, 2)).reshape(nS, H)
        y_z_store = np.transpose(m["qz_all"][:, tgt_idx], (1, 0, 2)).reshape(nS, H)
        level_store = np.transpose(LEV[:, all_i - 1, :], (1, 0, 2)).reshape(nS, -1)
        origin_store = np.repeat(dates[all_i], nP_local)
        dt_tgt = pd.DatetimeIndex(dates[tgt_idx].reshape(-1))
        dow_dates = dt_tgt.dayofweek.to_numpy(dtype=np.int64).reshape(nO, H)
        month_dates = dt_tgt.month.to_numpy(dtype=np.int64).reshape(nO, H) - 1
        dow_store = np.repeat(dow_dates, nP_local, axis=0)
        open_store = np.repeat(m["open"][tgt_idx], nP_local, axis=0)
        closed_store = np.repeat((dow_dates == int(m["closure_dow"])), nP_local, axis=0)
        tf_dates = m["trend_fac"][tgt_idx]
        trend_store = np.repeat(tf_dates, nP_local, axis=0)
        fdict = {k: v.reshape(nO, H) for k, v in
                 _future_dict(dates[tgt_idx].reshape(-1), scalers, store).items()}
        fut_origin = np.zeros((nO, H, nFut), dtype=np.float32)
        profile_cols = []
        for k, name in enumerate(future_names):
            if name in ("wk_profile_z", "mo_profile_z"):
                profile_cols.append((k, name))
                continue
            if name not in fdict:
                raise KeyError(f"unknown future covariate {name}")
            fut_origin[:, :, k] = fdict[name]
        fut_store = np.repeat(fut_origin, nP_local, axis=0)
        if profile_cols:
            rows_base = np.arange(nO) * nP_local
            for j in range(nP_local):
                rows = rows_base + j
                for k, name in profile_cols:
                    if name == "wk_profile_z":
                        vals = np.take_along_axis(m["Wprof"][j][all_i - 1], dow_dates, axis=1)
                    else:
                        vals = np.take_along_axis(m["Mprof"][j][all_i - 1], month_dates, axis=1)
                    fut_store[rows, :, k] = vals.astype(np.float32)
        # same-weekday four-week causal baseline in detrended z-space
        base_adj = np.zeros((nP_local, nO, H), dtype=np.float64)
        for h in range(H):
            base_adj[:, :, h] = np.mean(
                [Q_adj[:, all_i - 28 + h], Q_adj[:, all_i - 21 + h],
                 Q_adj[:, all_i - 14 + h], Q_adj[:, all_i - 7 + h]], axis=0)
        means = np.array([scalers["series"][_series_key(store, p)]["mean"] for p in m["pids"]])
        stds = np.array([scalers["series"][_series_key(store, p)]["std"] for p in m["pids"]])
        base_z = (base_adj - means[:, None, None]) / stds[:, None, None]
        base_z_store = np.transpose(base_z, (1, 0, 2)).reshape(nS, H).astype(np.float32)

        out_lists["x"].append(x_store)
        out_lists["idx"].append(idx_store)
        out_lists["store"].append(store_arr)
        out_lists["dow"].append(dow_store.astype(np.int8))
        out_lists["fut"].append(fut_store)
        out_lists["level"].append(level_store.astype(np.float32))
        out_lists["y_z"].append(y_z_store.astype(np.float32))
        out_lists["y_raw"].append(y_raw_store.astype(np.float32))
        out_lists["origin"].append(origin_store)
        out_lists["open"].append(open_store.astype(bool))
        out_lists["base_z"].append(base_z_store)
        out_lists["trend"].append(trend_store.astype(np.float32))
        out_lists["closed_target"].append(closed_store.astype(bool))
        key_idx_store = np.tile(
            np.asarray([key_to_idx[_series_key(store, p)] for p in m["pids"]], dtype=np.int32), nO)
        out_lists["key_idx"].append(key_idx_store)

    if not out_lists["x"]:
        raise ValueError(f"split {split} produced no windows")
    arrays = {k: np.concatenate(v, axis=0) for k, v in out_lists.items()}
    return SplitData(arrays, dataset, split_name, "core", scalers,
                     pids_global, list(scalers["store_ids"]), meta_info)


def target_after_postprocess(raw_pred: np.ndarray, split: SplitData) -> np.ndarray:
    """Non-negative clip plus fixed closure weekdays learned from training only."""
    out = np.maximum(np.asarray(raw_pred, dtype=np.float64), 0.0)
    if split.scalers.get("postprocess_zero_closure", True):
        out = np.where(split.arrays["closed_target"], 0.0, out)
    return out


def feature_metadata(scalers: dict, lookback: int) -> dict:
    return {
        "dataset": scalers["dataset"],
        "feature_set": scalers["feature_set"],
        "mode": "core_no_advance_plan",
        "input_columns": list(EXPECTED_COLUMNS),
        "lookback": int(lookback),
        "horizon": int(HORIZON),
        "channels": list(scalers["channels"]),
        "future_covariates": list(scalers["future_cov_names"]),
        "level_features": list(scalers["level_names"]),
        "detrend": bool(scalers.get("detrend", False)),
        "trend": scalers.get("trend"),
        "availability": {
            "past_history": "strictly before first target day t (indices t-L .. t-1)",
            "future_covariates": "calendar facts + learned fixed closure weekday only",
            "future_realised_values": "never used",
            "advance_plan": "not used / never read",
            "supplier_prices_quality_dates": "not used as features",
        },
    }
