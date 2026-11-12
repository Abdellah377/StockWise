"""Explicit ingredient-to-model identity checks.

A backend ingredient id is an integer. A model product id is a string such as
ING001. They are never treated as the same value.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.ai.errors import IntegrationError

MAPPING_PATH = Path(__file__).resolve().parent / "product_mapping.json"

UNIT_ALIAS_NOTE = (
    "The backend stores countable items as 'unit'. The trained model stores the same "
    "counts as 'pieces'. The quantity is not converted."
)


def load_mapping_file() -> dict:
    if not MAPPING_PATH.is_file():
        return {"notes": [], "mappings": []}
    return json.loads(MAPPING_PATH.read_text(encoding="utf-8"))


def load_mappings() -> list[dict]:
    mappings = load_mapping_file().get("mappings", [])
    if not isinstance(mappings, list):
        raise IntegrationError(500, "product_mapping.json does not contain a mappings list.")
    return mappings


def write_mapping(entry: dict) -> dict:
    document = load_mapping_file()
    mappings = [
        item
        for item in document.get("mappings", [])
        if item.get("ingredient_id") != entry["ingredient_id"]
    ]
    mappings.append(entry)
    document["mappings"] = mappings
    MAPPING_PATH.write_text(json.dumps(document, indent=2), encoding="utf-8")
    return entry


def names_match(ingredient_name: str, model_name: str) -> bool:
    return ingredient_name.strip().casefold() == model_name.strip().casefold()


def units_compatible(backend_unit: str, model_unit: str) -> tuple[bool, str | None]:
    if backend_unit == model_unit:
        return True, None
    if backend_unit == "unit" and model_unit == "pieces":
        return True, UNIT_ALIAS_NOTE
    return False, None


UNSUPPORTED_FORECAST = "This ingredient is not yet supported by the forecasting model."
UNSUPPORTED_QUALITY = "This ingredient is not supported by the quality-life model."


def quality_identity_products(lstm_products: list[dict], shelf_products: list[dict]) -> list[dict]:
    """Products present in the quality model with the demand model's unit.

    A product is included only when both models use the same id and the same
    name. The unit comes from the demand catalog because the quality catalog
    does not store one. Products that exist in only one model are left out.
    """
    demand = {item.get("ai_product_id"): item for item in lstm_products}
    rows = []
    for shelf in shelf_products:
        left = demand.get(shelf.get("ai_product_id"))
        if left is None or not left.get("unit") or left.get("name") != shelf.get("name"):
            continue
        rows.append(
            {
                "ai_product_id": shelf["ai_product_id"],
                "name": shelf["name"],
                "unit": left["unit"],
                "category": shelf.get("category"),
            }
        )
    return rows


def resolve_product_for_ingredient(ingredient, products: list[dict], mappings: list[dict]) -> dict | None:
    """Find the one LSTM product already verified for this ingredient.

    A saved confirmed mapping is used when its names still match the current
    records. Otherwise the ingredient name must be exactly the same as one
    model product name, with a compatible unit. Partial names, list order,
    and id numbers are ignored. More than one exact match is left unresolved.
    """
    confirmed = []
    for item in mappings:
        if item.get("ingredient_id") != ingredient.id or item.get("confirmed") is not True:
            continue
        if item.get("ingredient_name") != ingredient.name:
            continue
        product = next((row for row in products if row.get("ai_product_id") == item.get("ai_product_id")), None)
        if product is None or item.get("model_name") != product.get("name"):
            continue
        compatible, _note = units_compatible(ingredient.unit_of_measure, product.get("unit") or "")
        if compatible:
            confirmed.append(product)
    if len(confirmed) == 1:
        return confirmed[0]
    if len(confirmed) > 1:
        return None

    exact = []
    for product in products:
        if not product.get("name") or not names_match(ingredient.name, product["name"]):
            continue
        compatible, _note = units_compatible(ingredient.unit_of_measure, product.get("unit") or "")
        if compatible:
            exact.append(product)
    if len(exact) == 1:
        return exact[0]
    return None


def resolve_identity(ingredient, ai_product_id: str, catalog_product: dict, mappings: list[dict]) -> dict:
    """Confirm that this ingredient is the named model product."""
    product_id = str(ai_product_id).strip()
    if catalog_product is None or catalog_product.get("ai_product_id") != product_id:
        raise IntegrationError(422, f"Unknown model product id {product_id!r}.")

    model_name = catalog_product["name"]
    model_unit = catalog_product.get("unit")
    if not model_unit:
        raise IntegrationError(
            503,
            f"The demand model did not report a unit for {product_id}, so the ingredient cannot be matched.",
        )

    compatible, alias_note = units_compatible(ingredient.unit_of_measure, model_unit)
    if not compatible:
        raise IntegrationError(
            422,
            (
                f"Unit mismatch. Ingredient '{ingredient.name}' uses "
                f"{ingredient.unit_of_measure!r}, while {product_id} ({model_name}) uses {model_unit!r}. "
                "No conversion was applied."
            ),
        )

    if names_match(ingredient.name, model_name):
        return _identity(ingredient, product_id, model_name, model_unit, alias_note, "name_and_unit")

    match = next(
        (
            item
            for item in mappings
            if item.get("ingredient_id") == ingredient.id
            and item.get("ai_product_id") == product_id
            and item.get("confirmed") is True
        ),
        None,
    )
    if match is None:
        raise IntegrationError(
            422,
            (
                f"Ingredient '{ingredient.name}' does not match model product '{model_name}' ({product_id}). "
                "Confirm an explicit mapping before generating a result. "
                "The link is not guessed from the id number or from the list position."
            ),
        )
    if match.get("ingredient_name") != ingredient.name or match.get("model_name") != model_name:
        raise IntegrationError(
            422,
            "The saved mapping no longer matches the current ingredient name or the model product name. Confirm it again.",
        )
    return _identity(ingredient, product_id, model_name, model_unit, alias_note, "confirmed_mapping")


def _identity(ingredient, product_id, model_name, model_unit, alias_note, matched_by) -> dict:
    return {
        "ingredient_id": ingredient.id,
        "ingredient_name": ingredient.name,
        "backend_unit": ingredient.unit_of_measure,
        "ai_product_id": product_id,
        "model_name": model_name,
        "model_unit": model_unit,
        "unit_alias_note": alias_note,
        "matched_by": matched_by,
    }
