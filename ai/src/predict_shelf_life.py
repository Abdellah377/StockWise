"""Load the saved quality-life model and estimate remaining days for one assessment.

The result is an estimate of remaining acceptable quality. It is not an official
expiration date and it is not a statement that the food is safe to eat.
"""

import pickle
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "xgboost_shelf_life.pkl"
MODEL_VERSION = "xgboost-quality-v1"

DISCLAIMER = (
    "Estimated remaining quality life only. Not an official expiration date "
    "and not a food-safety decision. Do not use it to extend a known use-by date."
)

# Accepted input names. The CSV names are the ones stored with the model.
FIELD_ALIASES = {
    "product_id": "PRODUCT_ID",
    "supplier_reported_age_days": "SUPPLIER_REPORTED_AGE_DAYS",
    "freshness_score_1_to_5": "FRESHNESS_SCORE_1_TO_5",
    "intake_temperature_c": "INTAKE_TEMPERATURE_C",
    "packaging_type": "PACKAGING_TYPE",
    "relative_humidity_pct": "RELATIVE_HUMIDITY_PCT",
    "receipt_month": "RECEIPT_MONTH",
    "category": "CATEGORY",
    "assessment_date": "assessment_date",
}


def load_artifact(path=MODEL_PATH):
    with open(path, "rb") as handle:
        artifact = pickle.load(handle)
    return artifact


def clip_days(prediction):
    """Remaining life cannot be negative."""
    return np.maximum(np.asarray(prediction, dtype=np.float64), 0.0)


def round_half_up(value, decimals):
    """Round half away from zero. Metrics keep the unrounded clipped value."""
    scale = 10 ** decimals
    array = np.asarray(value, dtype=np.float64)
    rounded = np.sign(array) * np.floor(np.abs(array) * scale + 0.5) / scale
    if np.isscalar(value):
        return float(rounded)
    return rounded


def design_matrix(frame, artifact):
    """Apply the encoder that was fit on 2019. Unknown categories become zeros."""
    numeric = frame[artifact["numeric_features"]].to_numpy(dtype=np.float64)
    encoded = artifact["encoder"].transform(frame[artifact["categorical_features"]])
    if numeric.shape[1] == 0:
        matrix = encoded
    else:
        matrix = np.hstack([numeric, encoded])
    return pd.DataFrame(matrix, columns=artifact["feature_names"])


def _canonicalize(batch_features):
    if not isinstance(batch_features, dict):
        raise ValueError("batch_features must be a dictionary of assessment fields.")
    canonical = {}
    for key, value in batch_features.items():
        name = FIELD_ALIASES.get(key, key)
        canonical[name] = value
    return canonical


def _require_number(fields, name):
    if name not in fields or fields[name] is None:
        raise ValueError(f"Missing required field: {name}")
    value = float(fields[name])
    if not np.isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    return value


def predict_remaining_shelf_life(batch_features):
    """Estimate remaining quality-life days at one assessment.

    batch_features uses the assessment-time fields. There is no batch id in
    the training data, so this function does not accept or invent one. A future
    inventory service can attach its own batch id to the returned estimate.

    Required fields: PRODUCT_ID, assessment_date, SUPPLIER_REPORTED_AGE_DAYS,
    FRESHNESS_SCORE_1_TO_5, INTAKE_TEMPERATURE_C, PACKAGING_TYPE.
    Humidity, receipt month, or category are required only if that model used them.
    """
    artifact = load_artifact()
    fields = _canonicalize(batch_features)
    product_id = str(fields.get("PRODUCT_ID", "")).strip()
    products = artifact["products"]
    if product_id not in products:
        known = ", ".join(artifact["product_ids"])
        raise ValueError(f"Unknown product_id {product_id!r}. Known ids: {known}")

    if "assessment_date" not in fields:
        raise ValueError("Missing required field: assessment_date")
    assessment = pd.Timestamp(fields["assessment_date"])
    if pd.isna(assessment):
        raise ValueError(f"Could not parse assessment_date: {fields['assessment_date']!r}")
    assessment = assessment.normalize()

    age = _require_number(fields, "SUPPLIER_REPORTED_AGE_DAYS")
    if age < 0:
        raise ValueError("SUPPLIER_REPORTED_AGE_DAYS cannot be negative.")
    freshness = _require_number(fields, "FRESHNESS_SCORE_1_TO_5")
    if freshness not in {1, 2, 3, 4, 5}:
        raise ValueError("FRESHNESS_SCORE_1_TO_5 must be an integer from 1 to 5.")
    temperature = _require_number(fields, "INTAKE_TEMPERATURE_C")
    if "PACKAGING_TYPE" not in fields or fields["PACKAGING_TYPE"] in (None, ""):
        raise ValueError("Missing required field: PACKAGING_TYPE")
    packaging = str(fields["PACKAGING_TYPE"]).strip()

    row = {
        "PRODUCT_ID": product_id,
        "SUPPLIER_REPORTED_AGE_DAYS": age,
        "FRESHNESS_SCORE_1_TO_5": freshness,
        "INTAKE_TEMPERATURE_C": temperature,
        "PACKAGING_TYPE": packaging,
    }

    for optional in artifact["optional_features"]:
        if optional == "CATEGORY" and "CATEGORY" not in fields:
            row["CATEGORY"] = products[product_id]["category"]
            continue
        if optional not in fields or fields[optional] in (None, ""):
            raise ValueError(f"This model requires {optional}.")
        if optional == "CATEGORY":
            supplied = str(fields["CATEGORY"]).strip()
            known_category = products[product_id]["category"]
            if supplied != known_category:
                raise ValueError(
                    f"CATEGORY {supplied!r} does not match {product_id} ({known_category})."
                )
            row["CATEGORY"] = supplied
        elif optional == "RELATIVE_HUMIDITY_PCT":
            humidity = float(fields[optional])
            if not np.isfinite(humidity) or humidity < 0 or humidity > 100:
                raise ValueError("RELATIVE_HUMIDITY_PCT must be between 0 and 100.")
            row["RELATIVE_HUMIDITY_PCT"] = humidity
        elif optional == "RECEIPT_MONTH":
            month = int(fields[optional])
            if month < 1 or month > 12:
                raise ValueError("RECEIPT_MONTH must be from 1 to 12.")
            row["RECEIPT_MONTH"] = month
        else:
            row[optional] = fields[optional]

    matrix = design_matrix(pd.DataFrame([row]), artifact)
    raw = float(artifact["model"].predict(matrix)[0])
    clipped = float(clip_days(raw))
    reported = round_half_up(clipped, 1)
    calendar_days = int(round_half_up(reported, 0))
    limit = assessment + pd.Timedelta(days=calendar_days)

    return {
        "product_id": product_id,
        "assessment_date": assessment.strftime("%Y-%m-%d"),
        "predicted_remaining_days": reported,
        "estimated_quality_limit_date": limit.strftime("%Y-%m-%d"),
        "model_version": artifact["model_version"],
        "prediction_type": "estimated_quality_life",
        "disclaimer": DISCLAIMER,
    }
