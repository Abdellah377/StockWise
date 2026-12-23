"""Deterministic workflows for common StockWise requests.

These bypass free-form tool planning for reliability: the backend retrieves the
data, runs the models/optimizer and builds the reply and components. The LLM is
used only for requests outside these workflows.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta

from app.ai.assistant import simulation, tools
from app.ai.errors import IntegrationError
from app.core.configuration import settings
from app.models.plat import Plat
from app.repositories.ingredient_repository import IngredientRepository

PLAN_PATTERNS = (
    "what should i buy", "what do i need to buy", "what to buy", "buy this week",
    "purchasing plan", "purchase plan", "complete plan", "plan my purchases",
    "shopping list", "dois je acheter", "dois-je acheter", "quels ingredients dois je acheter",
    "plan d achat", "liste d achat", "acheter cette semaine",
)
SHORTAGE_PATTERNS = ("run out", "running out", "stock out", "out of stock", "shortage", "may run out", "risk of running", "rupture", "vont manquer", "manquer", "stock faible")
EXPIRY_PATTERNS = ("expire", "expiring", "expiration", "perime", "perimes", "date limite", "bientot expirer")
POPULAR_PATTERNS = ("popular", "best selling", "best-selling", "top dish", "most sold", "plats populaires", "meilleures ventes", "plat le plus vendu")
SALES_PATTERNS = ("sales", "revenue", "turnover", "ventes", "chiffre d affaires", "combien ai je vendu")
RECIPE_PATTERNS = ("recipe", "recipes", "ingredients of", "recette", "recettes", "composition")
INVENTORY_PATTERNS = ("inventory", "inventaire", "stock level", "current stock", "what do i have", "check my stock", "mon stock")
DASHBOARD_PATTERNS = ("dashboard", "overview", "tableau de bord", "resume", "summarize")
FORECAST_PATTERNS = ("forecast", "demand", "prevision", "demande", "how much will i need", "how much do i need", "besoin", "combien")
RECOMMEND_PATTERNS = ("recommend", "recommendation", "how much should i buy", "how much to buy", "purchase quantity", "quantity to buy", "combien acheter", "quantite a acheter", "commander", "acheter combien")
COMPARE_PATTERNS = ("compare", "comparer", "versus", " vs ", "difference between")
FOLLOWUP_PATTERNS = ("ingredient we just discussed", "ingredient we discussed", "that ingredient", "this ingredient", "same ingredient", "the one we discussed", "cet ingredient", "cette ingredient", "celui dont on a parle")
WHY_PATTERNS = ("why", "pourquoi", "explain", "expliquer")
FRENCH_WORDS = {"je", "tu", "nous", "vous", "les", "des", "quel", "quels", "quelle", "quelles", "combien", "acheter", "cette", "semaine", "besoin", "prevision", "previsions", "pourquoi", "perime", "perimes", "vont", "manquer", "ventes", "recette", "recettes", "svp", "merci", "dans", "sont", "avec", "pour", "mes", "mon", "notre", "aujourd", "hui", "prochain", "prochaine", "jours", "dois", "doit", "puis", "achete"}
SAFETY_PATTERN = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|l|litres?|units?|pieces?|unites?)?\s*(?:of\s+)?(?:extra|additional|more|safety stock|en plus|supplementaire|de securite)")
SAFETY_PATTERN_2 = re.compile(r"(?:extra|additional|more|safety stock|en plus|supplementaire)\s*(?:of|de)?\s*(\d+(?:[.,]\d+)?)\s*(kg|l|litres?|units?|pieces?|unites?)?")
DELIVERY_DAYS_PATTERN = re.compile(r"(?:in|dans)\s+(one|two|three|four|five|six|seven|\d{1,2})\s+(?:days?|jours?)")
DAY_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
DATE_PATTERN = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")

FRENCH_ALIASES = {
    "tomate": "Tomato", "tomates": "Tomato", "oignon": "Onion", "oignons": "Onion",
    "pomme de terre": "Potato", "pommes de terre": "Potato", "carotte": "Carrot",
    "carottes": "Carrot", "courgette": "Zucchini", "concombre": "Cucumber",
    "laitue": "Lettuce", "ail": "Garlic", "citron": "Lemon", "persil": "Parsley",
    "coriandre": "Cilantro", "poulet": "Chicken breast", "boeuf": "Beef chuck",
    "agneau": "Lamb", "poisson": "White fish fillet", "crevette": "Shrimp",
    "crevettes": "Shrimp", "oeuf": "Eggs", "oeufs": "Eggs", "lait": "Milk",
    "beurre": "Butter", "yaourt": "Plain yogurt", "creme": "Cooking cream",
    "fromage": "Cheddar cheese", "riz": "Rice", "pates": "Pasta", "farine": "Wheat flour",
    "lentilles": "Lentils", "pois chiches": "Chickpeas", "pain": "Bread",
    "huile d olive": "Olive oil", "huile": "Sunflower oil", "sucre": "Sugar",
    "sel": "Salt", "paprika": "Paprika", "cumin": "Cumin", "harissa": "Harissa paste",
}


def normalize(text: str) -> str:
    value = unicodedata.normalize("NFD", str(text or "").lower())
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def language_of(text: str) -> str:
    return "fr" if set(normalize(text).split()) & FRENCH_WORDS else "en"


def _tr(language: str, english: str, french: str) -> str:
    return french if language == "fr" else english


def _named_ingredient_names(db, text: str) -> list[str]:
    normalized = normalize(text)
    found = []
    alias_text = normalized
    for alias, canonical in FRENCH_ALIASES.items():
        if re.search(rf"\b{re.escape(normalize(alias))}\b", alias_text):
            found.append(canonical)
    candidate_names = [ingredient.name for ingredient in IngredientRepository(db).get_all()]
    try:
        from app.ai.runtime import forecast_catalog

        candidate_names.extend(product["name"] for product in forecast_catalog().get("products", []))
    except Exception:
        pass
    spans = []
    for name in candidate_names:
        normalized_name = normalize(name)
        for match in re.finditer(rf"(?<![a-z0-9]){re.escape(normalized_name)}(?:e?s)?(?![a-z0-9])", normalized):
            spans.append((match.start(), match.end(), name))
    spans.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    accepted = []
    for start, end, name in spans:
        if any(start < taken_end and end > taken_start for taken_start, taken_end in accepted):
            continue
        accepted.append((start, end))
        found.append(name)
    unique = []
    for name in found:
        if name not in unique:
            unique.append(name)
    return unique


def _parse_date(text: str) -> str | None:
    match = DATE_PATTERN.search(str(text or ""))
    return match.group(1) if match else None


def _safety_amount(text: str) -> float | None:
    for pattern in (SAFETY_PATTERN, SAFETY_PATTERN_2):
        match = pattern.search(normalize(text))
        if match:
            return float(match.group(1).replace(",", "."))
    return None


def _has(text: str, patterns) -> bool:
    return any(pattern in text for pattern in patterns)


def _days_value(match) -> int:
    token = match.group(1)
    return DAY_WORDS.get(token, int(token) if token.isdigit() else 0)


def _public_items(batch):
    source = "simulation" if batch.get("demo_data") else "operational"
    items = []
    for item in batch["products"]:
        row = dict(item)
        row["ingredient_name"] = item.get("database_name") or item.get("product_name")
        row["display_unit"] = item.get("backend_unit") or ("unit" if item.get("unit") == "pieces" else item.get("unit"))
        row["provenance"] = source
        items.append(row)
    return items


def _forecast_reply(items, language):
    first = items[0]
    start = first["forecast_start_date"]
    end = (date.fromisoformat(start) + timedelta(days=6)).isoformat()
    if len(items) == 1:
        highest = max(first["daily_predictions"], key=lambda row: float(row["quantity"]))
        return _tr(
            language,
            f"{first['ingredient_name']} demand is {first['weekly_total']} {first['display_unit']} "
            f"for {start} to {end}. Highest day: {highest['date']} ({highest['quantity']} {first['display_unit']}). "
            f"Model: {first.get('model_version') or 'lstm-demand-v6-multi-core'} ({first['provenance']}).",
            f"La demande de {first['ingredient_name']} est de {first['weekly_total']} {first['display_unit']} "
            f"du {start} au {end}. Jour le plus élevé : {highest['date']} ({highest['quantity']} {first['display_unit']}). "
            f"Modèle : {first.get('model_version') or 'lstm-demand-v6-multi-core'} ({first['provenance']}).",
        )
    parts = ", ".join(f"{item['ingredient_name']} {item['weekly_total']} {item['display_unit']}" for item in items)
    return _tr(
        language,
        f"Seven-day demand from {start}: {parts}.",
        f"Demande sur sept jours à partir du {start} : {parts}.",
    )


def _inventory_reply(rows, language):
    low = [row for row in rows if row["status"] in {"low", "out"}]
    if len(rows) == 1:
        row = rows[0]
        if row["stock"] is None:
            return _tr(language, f"No stock record exists for {row['ingredient_name']}.", f"Aucun enregistrement de stock pour {row['ingredient_name']}.")
        return _tr(
            language,
            f"{row['ingredient_name']}: {row['stock']} {row['unit']} in stock; minimum {row['minimum']} {row['unit']} ({row['status']}).",
            f"{row['ingredient_name']} : {row['stock']} {row['unit']} en stock ; minimum {row['minimum']} {row['unit']} ({row['status']}).",
        )
    return _tr(
        language,
        f"{len(rows)} ingredients have recorded stock. {len(low)} are at or below the minimum threshold.",
        f"{len(rows)} ingrédients ont un stock enregistré. {len(low)} sont au niveau ou sous le seuil minimum.",
    )


def _plan_reply(result, language):
    data = result["components"][0]["data"]
    summary = data["summary"]
    if language == "fr":
        reply = (
            f"Plan d'achat simulé du {data['forecast_start_date']} au "
            f"{(date.fromisoformat(data['forecast_start_date']) + timedelta(days=6)).isoformat()} : "
            f"{summary['ingredients_calculated']} ingrédients calculés, "
            f"{summary['purchase_needed_count']} nécessitent un achat."
        )
        if summary.get("estimated_total_cost") is not None:
            reply += f" Coût estimé : {summary['estimated_total_cost']:.2f} {summary['currency']}."
        reply += " Données de simulation ; rien n'a été enregistré ni commandé."
        return reply
    return result["reply"]


def _workflow_result(reply, component_list, tools_used, language, simulation_mode, context_patch=None, warnings=None, suggestions=None):
    return {
        "reply": reply,
        "components": component_list,
        "recommendations": [],
        "warnings": warnings or [],
        "tools_used": tools_used,
        "simulation": bool(simulation_mode),
        "language": language,
        "context_patch": context_patch or {},
        "suggestions": suggestions or [],
    }


def run(db, message: str, context: dict | None = None):
    """Return a deterministic workflow result, or None to use the LLM."""
    context = context or {}
    normalized = normalize(message)
    language = language_of(message)
    names = _named_ingredient_names(db, message)
    simulation_mode = settings.forecast_data_source == "simulation"

    # Follow-up: "why do I need to buy that amount?"
    if _has(normalized, WHY_PATTERNS) and (context.get("last_purchase") or context.get("last_plan")):
        last = context.get("last_purchase")
        if last:
            explanation = last.get("explanation") or (
                f"The optimizer compared {last.get('predicted_demand')} {last.get('unit')} predicted demand with "
                f"{last.get('usable_stock')} {last.get('unit')} usable stock and {last.get('safety_stock', 0)} {last.get('unit')} safety stock."
            )
            reply = _tr(
                language,
                f"For {last['ingredient_name']}, the recommendation is {last['recommended_quantity']} {last['unit']}. {explanation}",
                f"Pour {last['ingredient_name']}, la recommandation est {last['recommended_quantity']} {last['unit']}. {explanation}",
            )
        else:
            plan = context["last_plan"]
            top = plan.get("top_purchases") or []
            top_text = ", ".join(f"{row['ingredient_name']} {row['quantity']} {row['unit']}" for row in top)
            reply = _tr(
                language,
                f"The optimizer compared seven-day demand with usable stock. "
                f"{plan.get('purchase_needed_count', 0)} ingredients need a purchase. "
                + (f"Largest quantities: {top_text}." if top_text else "")
                + (" This was the simulated scenario." if plan.get("simulation") else ""),
                f"L'optimiseur a comparé la demande sur sept jours au stock utilisable. "
                f"{plan.get('purchase_needed_count', 0)} ingrédients nécessitent un achat. "
                + (f"Principales quantités : {top_text}." if top_text else "")
                + (" Il s'agissait du scénario simulé." if plan.get("simulation") else ""),
            )
        return _workflow_result(reply, [], ["generate_purchase_recommendation"], language, simulation_mode)

    # Follow-up: safety stock or delivery timing.
    safety = _safety_amount(message)
    delivery_days = DELIVERY_DAYS_PATTERN.search(normalized)
    if (safety is not None or delivery_days) and (context.get("active_ingredient_name") or context.get("last_plan") or names):
        active = context.get("active_ingredient_name") or (names[0] if names else None)
        if safety is None:
            safety = float((context.get("last_purchase") or {}).get("safety_stock") or 0.0)
        if settings.forecast_data_source == "simulation":
            if active:
                result = simulation.build_simulation_recommendation(db, active, safety)
                if result is None:
                    return _workflow_result(
                        _tr(language, f"{active} is not supported by V6.", f"{active} n'est pas pris en charge par V6."),
                        [], ["generate_purchase_recommendation"], language, True,
                    )
                reply = result["reply"] if language == "en" else _tr(
                    language, result["reply"],
                    f"Recommandation simulée pour {active} avec {safety} de stock supplémentaire : "
                    f"{result['recommendations'][0]['recommended_quantity']} {result['recommendations'][0]['unit']}. "
                    "Rien n'a été enregistré ni commandé.",
                )
                if delivery_days:
                    reply += _tr(
                        language,
                        f" A {_days_value(delivery_days)}-day delivery request does not shift the seven-day forecast start.",
                        f" Une livraison demandée dans {_days_value(delivery_days)} jours ne décale pas le début de la prévision de sept jours.",
                    )
                result["reply"] = reply
                result["language"] = language
                return result
            result = simulation.build_simulation_plan(db, safety)
            result["reply"] = _plan_reply(result, language)
            result["language"] = language
            return result
        if active and safety:
            tool_result = tools.generate_purchase_recommendation(
                db, {"ingredient_name": active, "safety_stock": safety}
            )
            reply = tool_result.get("reply") or tool_result.get("message") or "No recommendation was calculated."
            if delivery_days:
                reply += _tr(
                    language,
                    f" A {_days_value(delivery_days)}-day delivery request does not shift the seven-day forecast start.",
                    f" Une livraison demandée dans {_days_value(delivery_days)} jours ne décale pas le début de la prévision de sept jours.",
                )
            return _workflow_result(reply, tool_result.get("components") or [], ["generate_purchase_recommendation"], language, False)
        if safety:
            tool_result = tools.get_purchasing_plan(db, {"safety_stock": safety})
            if not tool_result.get("ok"):
                return _workflow_result(tool_result.get("message") or "The plan could not be calculated.", [], ["get_purchasing_plan"], language, False)
            return _workflow_result(_plan_reply(tool_result, language), tool_result.get("components") or [], ["get_purchasing_plan"], language, False)

    # Follow-up referencing the active ingredient from memory.
    if _has(normalized, FOLLOWUP_PATTERNS):
        active = context.get("active_ingredient_name")
        if not active:
            return _workflow_result(
                _tr(language, "Which ingredient should I use? Please name it.", "Quel ingrédient dois-je utiliser ? Pouvez-vous le nommer."),
                [], [], language, simulation_mode,
            )
        if context.get("last_intent") == "recommendation" or (
            context.get("last_intent") is None and context.get("last_purchase")
        ):
            result = tools.generate_purchase_recommendation(db, {"ingredient_name": active})
            if not result.get("ok"):
                return _workflow_result(result.get("message") or "No recommendation.", [], ["generate_purchase_recommendation"], language, simulation_mode)
            return _workflow_result(
                result.get("reply") or result.get("message") or "Recommendation calculated.",
                result.get("components") or [], ["generate_purchase_recommendation"], language, simulation_mode,
            )
        result = tools.get_demand_forecast(db, {"ingredient_name": active})
        if not result.get("ok"):
            return _workflow_result(result.get("message") or "The forecast is unavailable.", [], ["get_demand_forecast"], language, simulation_mode)
        return _workflow_result(
            result.get("reply") or _forecast_reply(result.get("forecasts") or [], language),
            result.get("components") or [], ["get_demand_forecast"], language, simulation_mode,
        )

    # Complete purchasing plan.
    if _has(normalized, PLAN_PATTERNS) or normalized in {"what should i buy", "what do i buy"}:
        if settings.forecast_data_source == "simulation":
            result = simulation.build_simulation_plan(db, 0.0)
            result["reply"] = _plan_reply(result, language)
            result["language"] = language
            return result
        result = tools.get_purchasing_plan(db, {})
        if not result.get("ok"):
            return _workflow_result(
                _tr(language, result.get("message") or "The operational purchasing plan could not be calculated.", result.get("message") or "Le plan d'achat opérationnel n'a pas pu être calculé."),
                [], ["get_purchasing_plan"], language, False,
            )
        return _workflow_result(
            _plan_reply(result, language),
            result.get("components") or [],
            ["get_purchasing_plan"],
            language,
            False,
            context_patch=result.get("context_patch") or {},
        )

    # One or more specific purchasing recommendations.
    if names and _has(normalized, RECOMMEND_PATTERNS):
        results = [tools.generate_purchase_recommendation(db, {"ingredient_name": name}) for name in names]
        components_list = []
        replies = []
        for result in results:
            if result.get("ok"):
                components_list.extend(result.get("components") or [])
                replies.append(result.get("reply") or result.get("message") or "")
            else:
                replies.append(result.get("message") or "No recommendation was calculated.")
        return _workflow_result(
            " ".join(text for text in replies if text) or "No recommendation was calculated.",
            components_list,
            ["generate_purchase_recommendation"],
            language,
            simulation_mode,
            context_patch=results[0].get("context_patch") if results and results[0].get("ok") else {},
        )

    # Shortage risk.
    if _has(normalized, SHORTAGE_PATTERNS):
        result = tools.get_shortage_analysis(db, {})
        if not result.get("ok"):
            return _workflow_result(
                _tr(language, result.get("message") or "Shortage analysis is unavailable.", result.get("message") or "L'analyse de rupture est indisponible."),
                [], ["get_shortage_analysis"], language, simulation_mode,
            )
        reply = result.get("reply") or _tr(
            language,
            f"{len(result.get('items') or [])} ingredients may not cover the next seven days.",
            f"{len(result.get('items') or [])} ingrédients pourraient ne pas couvrir les sept prochains jours.",
        )
        return _workflow_result(reply, result.get("components") or [], ["get_shortage_analysis"], language, simulation_mode)

    # Expiring lots.
    if _has(normalized, EXPIRY_PATTERNS):
        window_match = re.search(r"(\d{1,2})\s*(?:days?|jours?)", normalized)
        within = int(window_match.group(1)) if window_match else 7
        result = tools.get_expiring_lots(db, {"within_days": within})
        if not result.get("ok"):
            return _workflow_result(result.get("message") or "No expiry data.", [], ["get_expiring_lots"], language, simulation_mode)
        lots = result.get("lots") or []
        reply = _tr(
            language,
            f"{len(lots)} lots are expired or expire within {within} days."
            + (" This is the simulated scenario." if result.get("simulation") else ""),
            f"{len(lots)} lots sont périmés ou expirent dans les {within} prochains jours."
            + (" Ceci est le scénario simulé." if result.get("simulation") else ""),
        )
        return _workflow_result(reply, result.get("components") or [], ["get_expiring_lots"], language, simulation_mode)

    # Popular dishes before generic sales.
    if _has(normalized, POPULAR_PATTERNS):
        result = tools.get_popular_dishes(db, {"limit": 10})
        dishes = result.get("dishes") or []
        reply = _tr(
            language,
            "No recorded sale lines are available." if not dishes else
            f"Top dish: {dishes[0]['dish_name']} with {dishes[0]['quantity_sold']} sold and {dishes[0]['revenue']} MAD revenue.",
            "Aucune ligne de vente enregistrée." if not dishes else
            f"Plat le plus vendu : {dishes[0]['dish_name']} avec {dishes[0]['quantity_sold']} vendus et {dishes[0]['revenue']} MAD de chiffre d'affaires.",
        )
        return _workflow_result(reply, result.get("components") or [], ["get_popular_dishes"], language, simulation_mode)

    # Sales period.
    if _has(normalized, SALES_PATTERNS):
        start = _parse_date(message)
        end = None
        dates = DATE_PATTERN.findall(str(message or ""))
        if len(dates) >= 2:
            start, end = dates[0], dates[1]
        result = tools.get_sales_summary(db, {"start_date": start, "end_date": end} if start or end else {})
        reply = _tr(
            language,
            f"Recorded sales total {result['total']} MAD across {len(result['points'])} day(s).",
            f"Les ventes enregistrées totalisent {result['total']} MAD sur {len(result['points'])} jour(s).",
        )
        return _workflow_result(reply, result.get("components") or [], ["get_sales_summary"], language, simulation_mode)

    # Recipes.
    if _has(normalized, RECIPE_PATTERNS):
        dish_name = None
        for plat in db.query(Plat).all():
            if normalize(plat.name) in normalized:
                dish_name = plat.name
                break
        result = tools.get_recipes(db, {"dish_name": dish_name} if dish_name else {})
        if not result.get("ok"):
            return _workflow_result(result.get("message") or "No recipe matched.", [], ["get_recipes"], language, simulation_mode)
        rows = result.get("recipes") or []
        reply = _tr(
            language,
            f"{len(rows)} recipes are recorded. {rows[0]['dish_name']} has {len(rows[0]['ingredients'])} ingredients." if rows else "No recipes are recorded.",
            f"{len(rows)} recettes sont enregistrées. {rows[0]['dish_name']} contient {len(rows[0]['ingredients'])} ingrédients." if rows else "Aucune recette n'est enregistrée.",
        )
        return _workflow_result(reply, result.get("components") or [], ["get_recipes"], language, simulation_mode)

    # Forecast or comparison.
    forecast_intent = _has(normalized, FORECAST_PATTERNS) or _has(normalized, COMPARE_PATTERNS)
    if forecast_intent and not names:
        return _workflow_result(
            _tr(language, "Which ingredient should I forecast? I can also compare several.", "Quel ingrédient dois-je prévoir ? Je peux aussi en comparer plusieurs."),
            [], [], language, simulation_mode,
        )
    if names and (forecast_intent or len(names) >= 2) and not _has(normalized, INVENTORY_PATTERNS):
        start = _parse_date(message)
        try:
            result = tools.get_demand_forecast(
                db,
                {"ingredient_names": names, "forecast_start_date": start} if len(names) > 1 else {"ingredient_name": names[0], "forecast_start_date": start},
            )
        except IntegrationError as exc:
            return _workflow_result(str(exc.detail), [], ["get_demand_forecast"], language, simulation_mode)
        if not result.get("ok"):
            return _workflow_result(result.get("message") or "The forecast is unavailable.", [], ["get_demand_forecast"], language, simulation_mode)
        items = result.get("forecasts") or []
        return _workflow_result(
            _forecast_reply(items, language),
            result.get("components") or [],
            ["get_demand_forecast"],
            language,
            simulation_mode,
            context_patch={
                "active_ingredient_name": items[0]["ingredient_name"],
                "active_unit": items[0]["display_unit"],
                "last_forecast": {"start": items[0]["forecast_start_date"], "ingredients": [item["ingredient_name"] for item in items]},
                "last_intent": "forecast",
            },
            suggestions=["Which ingredients may run out?", "What should I buy this week?"],
        )

    # Inventory.
    if _has(normalized, INVENTORY_PATTERNS):
        result = tools.get_inventory(db, {"ingredient_name": names[0]} if names else {})
        if not result.get("ok"):
            return _workflow_result(result.get("message") or "Inventory is unavailable.", [], ["get_inventory"], language, simulation_mode)
        rows = result.get("ingredients") or []
        return _workflow_result(
            _inventory_reply(rows, language),
            result.get("components") or [],
            ["get_inventory"],
            language,
            simulation_mode,
            suggestions=["Which ingredients may run out?", "Which ingredients expire soon?"],
        )

    # Operations dashboard.
    if _has(normalized, DASHBOARD_PATTERNS):
        result = tools.get_operations_dashboard(db, {})
        return _workflow_result(
            _tr(language, "Here is the current operations summary.", "Voici le résumé actuel des opérations."),
            result.get("components") or [], ["get_operations_dashboard"], language, simulation_mode,
        )

    return None
