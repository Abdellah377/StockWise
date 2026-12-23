"""V6 causal inference interface: 7-day forward ingredient demand forecast.

The interface accepts ONLY the original 14 columns and never accepts an advance
plan.  Forecast origin semantics: `origin` is the last observed history day and
the forecast covers origin+1 .. origin+7 (7 days).

Usage (from repository root):
  python -m V6.predict --bundle V6/models/multi_core --store SIM001 \
      --origin 2025-06-30 --history history.csv --out forecast.csv

`history` must contain the exact 14 columns:
  DATE, RESTAURANT_ID, PRODUCT_ID, PRODUCT_NAME, CATEGORY, UNIT, DAY_OF_WEEK,
  MONTH, YEAR, IS_WEEKEND, CUSTOMER_COUNT, PREDICTED_NEXT_QUALITY_LIMIT_DATE,
  QUOTED_SUPPLIER_UNIT_PRICE_MAD, DAILY_QUANTITY_USED
for one store, covering every calendar day from the bundle's training-start date
(`scalers.json: fit_start`, 2021-01-01 multi / 2022-01-01 single-original) through
`origin` inclusive and every product of the store.  Rows after origin are ignored;
realised values after origin never influence the forecast.

Causality inside the model:
  * sequence features at history day d use observations dated <= d only;
    causal weekday/month profiles are expanding means over history from fit_start;
  * target-day inputs are calendar facts + learned fixed-closure weekday, never
    realised customers/quantities/prices/quality dates;
  * untransformed output is clipped at zero and forced to zero on the store's learned
    fixed closure weekday (learned from the bundle's training range only).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from V6 import data
from V6.model import build_model

HORIZON = 7
BUNDLE_SCALERS = "scalers.json"


def _load_bundle(bundle_dir: Path, device=None):
    device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
    cfg = json.loads((bundle_dir / "config.json").read_text(encoding="utf-8"))
    scalers = json.loads((bundle_dir / BUNDLE_SCALERS).read_text(encoding="utf-8"))
    if cfg.get("mode", "core") != "core":
        raise ValueError("V6 bundles are core (no-plan) only")
    ckpts = cfg.get("ensemble_checkpoints") or ["checkpoint_best.pt"]
    models = []
    for ck in ckpts:
        m = build_model(cfg, int(cfg["n_ingredients"]), int(cfg["n_stores"]),
                        int(cfg["in_channels"]), int(cfg["fut_dim"]),
                        level_dim=int(cfg.get("level_dim", len(scalers["level_names"]))))
        state = torch.load(bundle_dir / ck, map_location=device, weights_only=False)["model"]
        m.load_state_dict(state)
        m.eval()
        models.append(m.to(device))
    return models, cfg, scalers, device


def _validate_history(history: pd.DataFrame, store: str, origin: pd.Timestamp,
                      products: list[str], min_days: int, fit_start: pd.Timestamp) -> pd.DataFrame:
    if list(history.columns) != data.EXPECTED_COLUMNS:
        extra = [c for c in history.columns if c not in data.EXPECTED_COLUMNS]
        missing = [c for c in data.EXPECTED_COLUMNS if c not in history.columns]
        raise ValueError(f"history must contain exactly the 14 contract columns; "
                         f"missing={missing} extra={extra}")
    if origin < fit_start:
        raise ValueError(f"origin {origin.date()} precedes bundle fit_start {fit_start.date()}")
    h = history.copy()
    h["DATE"] = pd.to_datetime(h["DATE"])
    h = h[h["RESTAURANT_ID"].astype(str) == str(store)]
    h = h[(h["DATE"] >= fit_start) & (h["DATE"] <= origin)]
    if h.empty:
        raise ValueError(f"no history rows for store {store} on/before {origin.date()}")
    needed = pd.date_range(fit_start, origin, freq="D")
    if len(needed) < min_days:
        raise ValueError(
            f"history from fit_start {fit_start.date()} to origin {origin.date()} has only "
            f"{len(needed)} days; need at least {min_days} contiguous days")
    got_dates = set(pd.DatetimeIndex(h["DATE"].unique()))
    missing_dates = sorted(set(needed) - got_dates)
    if missing_dates:
        raise ValueError(
            f"history incomplete for {store}: {len(missing_dates)} missing days between fit_start "
            f"{fit_start.date()} and origin (e.g. {[str(d.date()) for d in missing_dates[:3]]}); "
            f"need every calendar day from fit_start through origin inclusive")
    h = h[h["DATE"].isin(needed)]
    if h.duplicated(["DATE", "PRODUCT_ID"]).any():
        raise ValueError("duplicate (DATE, PRODUCT_ID) rows in history")
    got_products = set(h["PRODUCT_ID"].astype(str).unique())
    missing_products = sorted(set(products) - got_products)
    if missing_products:
        raise ValueError(f"history lacks products for {store}: {missing_products}")
    h["RESTAURANT_ID"] = h["RESTAURANT_ID"].astype(str)
    h["PRODUCT_ID"] = h["PRODUCT_ID"].astype(str)
    cnt = h.groupby("PRODUCT_ID")["DATE"].nunique()
    partial = sorted(cnt[cnt < len(needed)].index.tolist())
    if partial:
        raise ValueError(f"history has missing dates for products in {store}: {partial[:5]}")
    if h[["CUSTOMER_COUNT", "DAILY_QUANTITY_USED"]].isna().any().any():
        raise ValueError("history has missing CUSTOMER_COUNT or DAILY_QUANTITY_USED on required dates")
    return h.sort_values(["DATE", "PRODUCT_ID"]).reset_index(drop=True)


def _append_future_rows(hist: pd.DataFrame, store: str, origin: pd.Timestamp,
                        products: list[str]) -> pd.DataFrame:
    """Append future calendar-only rows with placeholder zeros (never used as features at origin)."""
    future_dates = pd.date_range(origin + pd.Timedelta(days=1), periods=HORIZON, freq="D")
    meta = hist[["PRODUCT_ID", "PRODUCT_NAME", "CATEGORY", "UNIT"]].drop_duplicates("PRODUCT_ID")
    meta = meta.set_index("PRODUCT_ID")
    rows = []
    for d in future_dates:
        for pid in products:
            m = meta.loc[pid] if pid in meta.index else {"PRODUCT_NAME": "", "CATEGORY": "", "UNIT": ""}
            rows.append({
                "DATE": d, "RESTAURANT_ID": str(store), "PRODUCT_ID": pid,
                "PRODUCT_NAME": str(m["PRODUCT_NAME"]), "CATEGORY": str(m["CATEGORY"]),
                "UNIT": str(m["UNIT"]),
                "DAY_OF_WEEK": int(d.dayofweek) + 1, "MONTH": int(d.month),
                "YEAR": int(d.year), "IS_WEEKEND": int(d.dayofweek >= 5),
                "CUSTOMER_COUNT": 0,
                "PREDICTED_NEXT_QUALITY_LIMIT_DATE": "",
                "QUOTED_SUPPLIER_UNIT_PRICE_MAD": 0.0, "DAILY_QUANTITY_USED": 0.0,
            })
    fut = pd.DataFrame(rows, columns=data.EXPECTED_COLUMNS)
    out = pd.concat([hist[data.EXPECTED_COLUMNS], fut], ignore_index=True)
    return out.sort_values(["DATE", "PRODUCT_ID"]).reset_index(drop=True)


@torch.no_grad()
def forecast_arrays(bundle_dir: str | Path, history: pd.DataFrame,
                    origin: str | pd.Timestamp, store: str, device=None):
    """Internal helper returning (pids, target_dates, raw_pred[nP,7], target_open_days, meta)."""
    bundle_dir = Path(bundle_dir)
    origin = pd.Timestamp(origin).normalize()
    store = str(store)
    model_list, cfg, scalers, device = _load_bundle(bundle_dir, device)
    if store not in scalers["stores"]:
        raise ValueError(f"store {store} was not in this bundle's training scalers: "
                         f"{sorted(scalers['stores'])}")
    store_products = sorted([k.split("|", 1)[1] for k in scalers["series"]
                             if k.startswith(store + "|")])
    lookback = int(scalers.get("lookback", cfg.get("lookback", 28)))
    extra = int(scalers.get("min_origin_extra", data.MIN_ORIGIN_EXTRA))
    min_days = lookback + extra
    fit_start = pd.Timestamp(scalers["fit_start"])
    hist = _validate_history(history, store, origin, store_products, min_days, fit_start)
    combined = _append_future_rows(hist, store, origin, store_products)
    meta = data._store_features(combined, store, scalers)
    dates = meta["dates"]
    origin_idx = int(np.where(dates == np.datetime64(origin))[0][0])
    if origin_idx + 1 + HORIZON > len(dates):
        raise ValueError("internal history layout error")
    tgt_idx = np.arange(origin_idx + 1, origin_idx + 1 + HORIZON)
    hist_idx = np.arange(origin_idx - lookback + 1, origin_idx + 1)
    if hist_idx[0] < 0:
        raise ValueError("not enough causal history for the bundle lookback")
    pids = list(meta["pids"])
    nP = len(pids)
    if pids != store_products:
        raise ValueError("product ordering mismatch in history")
    x = np.ascontiguousarray(np.transpose(meta["F"][:, hist_idx, :], (0, 1, 2)))  # (nP,L,C)
    pids_global = list(scalers["product_ids"])
    pid_to_i = {p: i for i, p in enumerate(pids_global)}
    store_i = sorted(scalers["store_ids"]).index(store)
    idx = np.array([pid_to_i[p] for p in pids], dtype=np.int64)
    store_arr = np.full(nP, store_i, dtype=np.int64)
    level = meta["LEV"][:, origin_idx, :].astype(np.float32)                     # (nP,Ld)

    # future covariates for the 7 target dates (calendar + learned fixed closure + causal profiles)
    dt_tgt = pd.DatetimeIndex(dates[tgt_idx])
    dow_tgt = dt_tgt.dayofweek.to_numpy(dtype=np.int64)
    month_tgt = dt_tgt.month.to_numpy(dtype=np.int64) - 1
    fdict = {k: v.reshape(HORIZON) for k, v in
             data._future_dict(dates[tgt_idx], scalers, store).items()}
    future_names = list(scalers["future_cov_names"])
    fut = np.zeros((nP, HORIZON, len(future_names)), dtype=np.float32)
    for k, name in enumerate(future_names):
        if name == "wk_profile_z":
            fut[:, :, k] = meta["Wprof"][:, origin_idx, :][:, dow_tgt]
        elif name == "mo_profile_z":
            fut[:, :, k] = meta["Mprof"][:, origin_idx, :][:, month_tgt]
        elif name in fdict:
            fut[:, :, k] = fdict[name][None, :]
        else:
            raise KeyError(f"unknown future covariate {name}")

    # causal same-weekday 4-week baseline in detrended z-space
    Q_adj = meta["Q_adj"]
    base_adj = np.zeros((nP, HORIZON), dtype=np.float64)
    for hstep in range(HORIZON):
        base_adj[:, hstep] = np.mean(
            [Q_adj[:, origin_idx + 1 - 28 + hstep], Q_adj[:, origin_idx + 1 - 21 + hstep],
             Q_adj[:, origin_idx + 1 - 14 + hstep], Q_adj[:, origin_idx + 1 - 7 + hstep]], axis=0)
    means = np.array([scalers["series"][f"{store}|{p}"]["mean"] for p in pids], dtype=np.float64)
    stds = np.array([scalers["series"][f"{store}|{p}"]["std"] for p in pids], dtype=np.float64)
    base_z = ((base_adj - means[:, None]) / stds[:, None]).astype(np.float32)

    with torch.no_grad():
        tx = torch.from_numpy(x).to(device)
        tidx = torch.from_numpy(idx).to(device)
        tst = torch.from_numpy(store_arr).to(device)
        tlev = torch.from_numpy(level).to(device)
        tfut = torch.from_numpy(fut).to(device)
        tb = torch.from_numpy(base_z).to(device)
        # deterministic ensemble: average z-space outputs across saved checkpoints
        pred_z = np.mean([m(tx, tidx, tst, tlev, tfut, tb).cpu().numpy() for m in model_list],
                         axis=0).astype(np.float64)
    tf = data.trend_factor(scalers, dt_tgt)
    raw = (pred_z * stds[:, None] + means[:, None]) * tf[None, :]
    raw = np.maximum(raw, 0.0)
    if scalers.get("postprocess_zero_closure", True):
        closed = dow_tgt == int(scalers["stores"][store]["closure_dow"])
        raw[:, closed] = 0.0
    open_mask = (meta["open"][tgt_idx].astype(bool))[None, :].repeat(nP, axis=0)
    return pids, pd.DatetimeIndex(dates[tgt_idx]), raw, open_mask, {
        "origin": origin, "lookback": lookback, "cfgs": cfg, "store": store,
    }


def forecast_7_days(bundle_dir: str | Path, history: pd.DataFrame,
                    origin: str | pd.Timestamp, store: str, device=None) -> pd.DataFrame:
    """Return causal 7-day forecasts for every product of `store` (raw units)."""
    pids, target_dates, raw, _, info = forecast_arrays(bundle_dir, history, origin, store, device)
    rows = []
    for j, pid in enumerate(pids):
        for hstep in range(HORIZON):
            rows.append({
                "DATE": pd.Timestamp(target_dates[hstep]).strftime("%Y-%m-%d"),
                "RESTAURANT_ID": str(store), "PRODUCT_ID": pid,
                "HORIZON_STEP": hstep + 1,
                "FORECAST_QUANTITY_USED": float(raw[j, hstep]),
                "FORECASTED_AT": info["origin"].strftime("%Y-%m-%d"),
            })
    return pd.DataFrame(rows).sort_values(["PRODUCT_ID", "DATE"]).reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="V6 causal 7-day ingredient demand forecast (14 columns only)")
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--origin", required=True, help="last observed history day (YYYY-MM-DD); forecast origin+1..+7")
    ap.add_argument("--history", required=True, help="CSV with exactly the original 14 columns")
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="")
    args = ap.parse_args()
    hist = pd.read_csv(args.history)
    device = torch.device(args.device) if args.device else None
    fc = forecast_7_days(args.bundle, hist, args.origin, args.store, device=device)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    fc.to_csv(args.out, index=False)
    print(f"wrote {len(fc)} forecast rows to {args.out}")


if __name__ == "__main__":
    main()
