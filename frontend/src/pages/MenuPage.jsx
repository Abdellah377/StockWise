import React, { useEffect, useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Badge, Banner, Button, Card, Field, Page, Select, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { dishesApi, ensureInternalService, ingredientsApi, qty, recipesApi } from "../services/stockwise.js";

const emptyLine = { ingredient_id: "", quantity_required: "", unit_of_measure: "kg" };

function dishEmoji(name) {
  const text = String(name || "").toLowerCase();
  if (text.includes("salad")) return "🥗";
  if (text.includes("chicken")) return "🍗";
  if (text.includes("fish")) return "🐟";
  if (text.includes("shrimp")) return "🦐";
  if (text.includes("lamb") || text.includes("beef") || text.includes("tagine")) return "🍖";
  if (text.includes("soup") || text.includes("lentil")) return "🍲";
  if (text.includes("rice") || text.includes("couscous") || text.includes("pilaf")) return "🍚";
  if (text.includes("pasta")) return "🍝";
  if (text.includes("omelette") || text.includes("egg")) return "🍳";
  if (text.includes("yogurt") || text.includes("bread")) return "🥖";
  return "🍽️";
}

export default function MenuPage() {
  const dishes = useApi(() => dishesApi.list(), []);
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const recipes = useApi(() => recipesApi.list(), []);
  const [linesByRecipe, setLinesByRecipe] = useState({});
  const [error, setError] = useState("");
  const [dishForm, setDishForm] = useState({ id: null, name: "", price: "", is_available: true });
  const [editor, setEditor] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function loadLines() {
      const entries = await Promise.all(
        (recipes.data || []).map(async (recipe) => [recipe.id, await recipesApi.ingredients(recipe.id)])
      );
      if (!cancelled) setLinesByRecipe(Object.fromEntries(entries));
    }
    if (recipes.data) {
      loadLines().catch((requestError) => {
        if (!cancelled) setError(requestError.message);
      });
    }
    return () => {
      cancelled = true;
    };
  }, [recipes.data]);

  const ingredientName = (id) => (ingredients.data || []).find((item) => item.id === Number(id))?.name || "Ingredient";
  const recipeFor = (dishId) => (recipes.data || []).find((recipe) => recipe.plat_id === dishId);

  async function saveDish(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const payload = {
        name: dishForm.name.trim(),
        price: Number(dishForm.price),
        is_available: dishForm.is_available,
      };
      if (dishForm.id) {
        await dishesApi.update(dishForm.id, payload);
      } else {
        const service = await ensureInternalService();
        await dishesApi.create({ ...payload, service_id: service.id, description: null });
      }
      setDishForm({ id: null, name: "", price: "", is_available: true });
      await dishes.reload();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  async function removeDish(dish) {
    if (!window.confirm(`Delete ${dish.name}?`)) return;
    setError("");
    try {
      const recipe = recipeFor(dish.id);
      if (recipe) await recipesApi.remove(recipe.id);
      await dishesApi.remove(dish.id);
      if (editor?.dishId === dish.id) setEditor(null);
      await Promise.all([dishes.reload(), recipes.reload()]);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  function editDish(dish) {
    setDishForm({ id: dish.id, name: dish.name, price: String(dish.price), is_available: dish.is_available });
  }

  function editRecipe(dish) {
    const recipe = recipeFor(dish.id);
    const lines = recipe ? linesByRecipe[recipe.id] || [] : [];
    setEditor({
      dishId: dish.id,
      lines: lines.length
        ? lines.map((line) => ({
            ingredient_id: String(line.ingredient_id),
            quantity_required: String(line.quantity_required),
            unit_of_measure: line.unit_of_measure,
          }))
        : [{ ...emptyLine }],
    });
  }

  function updateLine(index, patch) {
    setEditor((current) => {
      const lines = [...current.lines];
      lines[index] = { ...lines[index], ...patch };
      return { ...current, lines };
    });
  }

  async function saveRecipe(event) {
    event.preventDefault();
    const dish = (dishes.data || []).find((item) => item.id === editor.dishId);
    const details = editor.lines.map((line) => ({
      ingredient_id: Number(line.ingredient_id),
      quantity_required: Number(line.quantity_required),
      unit_of_measure: line.unit_of_measure,
    }));
    const existing = recipeFor(editor.dishId);
    const previous = existing ? linesByRecipe[existing.id] || [] : [];
    setSaving(true);
    setError("");
    try {
      if (existing) await recipesApi.remove(existing.id);
      try {
        await recipesApi.create({ plat_id: editor.dishId, name: `Recette ${dish?.name || "plat"}`, details });
      } catch (createError) {
        if (existing && previous.length) {
          await recipesApi.create({
            plat_id: editor.dishId,
            name: existing.name,
            details: previous.map((line) => ({
              ingredient_id: line.ingredient_id,
              quantity_required: line.quantity_required,
              unit_of_measure: line.unit_of_measure,
            })),
          });
        }
        throw createError;
      }
      setEditor(null);
      await recipes.reload();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  const loadingError = dishes.error || ingredients.error || recipes.error;

  return (
    <Page emoji="🍽️" title="Menu" description="A dish has a selling price. Its recipe lists how much of each ingredient one serving needs.">
      {loadingError && <ErrorMessage message={loadingError} onRetry={() => { dishes.reload(); ingredients.reload(); recipes.reload(); }} />}
      {error && <Banner tone="error">{error}</Banner>}
      <Card emoji={dishForm.id ? "✏️" : "➕"} title={dishForm.id ? "Edit dish" : "New dish"} tone="green">
        <form onSubmit={saveDish} className="grid gap-3 md:grid-cols-[1fr_10rem_auto] md:items-end">
          <Field label="Dish name">
            <TextInput required value={dishForm.name} onChange={(event) => setDishForm({ ...dishForm, name: event.target.value })} />
          </Field>
          <Field label="Selling price (MAD)">
            <TextInput required type="number" min="0" step="0.01" value={dishForm.price} onChange={(event) => setDishForm({ ...dishForm, price: event.target.value })} />
          </Field>
          <div className="flex gap-2">
            <Button disabled={saving} type="submit">{saving ? "Saving..." : dishForm.id ? "Update dish" : "Create dish"}</Button>
            {dishForm.id && (
              <Button type="button" variant="secondary" onClick={() => setDishForm({ id: null, name: "", price: "", is_available: true })}>Cancel</Button>
            )}
          </div>
        </form>
      </Card>
      {(dishes.data || []).length === 0 && !dishes.loading && (
        <Card emoji="🍽️" title="No dishes yet">Create a dish, then add the ingredients used in one serving.</Card>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {(dishes.data || []).map((dish) => {
          const recipe = recipeFor(dish.id);
          const lines = recipe ? linesByRecipe[recipe.id] || [] : [];
          return (
            <Card key={dish.id} emoji={dishEmoji(dish.name)} title={dish.name} tone="green">
              <div className="mb-3 flex items-center justify-between gap-3">
                <div className="font-mono text-2xl font-bold text-emerald-700">{qty(dish.price)} <span className="text-sm font-semibold text-slate-600">MAD</span></div>
                <Badge tone={dish.is_available ? "ok" : "neutral"}>{dish.is_available ? "Available" : "Hidden"}</Badge>
              </div>
              <div className="mb-3 text-sm text-slate-600">
                <div className="mb-1 font-semibold text-slate-800">Recipe</div>
                {!recipe && <p className="text-slate-500">No recipe yet. Add the ingredients for one serving.</p>}
                {recipe && lines.length === 0 && <p className="text-slate-500">This recipe has no ingredients.</p>}
                {lines.length > 0 && (
                  <ul className="space-y-1">
                    {lines.map((line) => (
                      <li key={line.id || `${line.ingredient_id}-${line.quantity_required}`}>
                        {ingredientName(line.ingredient_id)}: {qty(line.quantity_required)} {line.unit_of_measure}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="secondary" onClick={() => editDish(dish)}>Edit</Button>
                <Button type="button" variant="secondary" onClick={() => editRecipe(dish)}>{recipe ? "Edit recipe" : "Add recipe"}</Button>
                <Button type="button" variant="danger" onClick={() => removeDish(dish)}>Delete</Button>
              </div>
            </Card>
          );
        })}
      </div>
      {editor && (
        <Card emoji="📝" title={`Recipe for ${(dishes.data || []).find((dish) => dish.id === editor.dishId)?.name || "dish"}`} tone="orange">
          <form onSubmit={saveRecipe} className="space-y-3">
            {editor.lines.map((line, index) => (
              <div key={index} className="grid gap-3 md:grid-cols-[1fr_8rem_6rem_auto] md:items-end">
                <Field label="Ingredient">
                  <Select
                    required
                    value={line.ingredient_id}
                    onChange={(event) => {
                      const ingredient = (ingredients.data || []).find((item) => String(item.id) === event.target.value);
                      updateLine(index, {
                        ingredient_id: event.target.value,
                        unit_of_measure: ingredient?.unit_of_measure || line.unit_of_measure,
                      });
                    }}
                  >
                    <option value="">Select</option>
                    {(ingredients.data || []).map((ingredient) => (
                      <option key={ingredient.id} value={ingredient.id}>{ingredient.name}</option>
                    ))}
                  </Select>
                </Field>
                <Field label="Per serving">
                  <TextInput
                    required
                    type="number"
                    min="0.001"
                    step="0.001"
                    value={line.quantity_required}
                    onChange={(event) => updateLine(index, { quantity_required: event.target.value })}
                  />
                </Field>
                <Field label="Unit">
                  <TextInput value={line.unit_of_measure} readOnly />
                </Field>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setEditor((current) => ({ ...current, lines: current.lines.filter((_, lineIndex) => lineIndex !== index) }))}
                  disabled={editor.lines.length === 1}
                >
                  Remove
                </Button>
              </div>
            ))}
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" onClick={() => setEditor((current) => ({ ...current, lines: [...current.lines, { ...emptyLine }] }))}>
                Add ingredient
              </Button>
              <Button disabled={saving} type="submit">{saving ? "Saving..." : "Save recipe"}</Button>
              <Button type="button" variant="secondary" onClick={() => setEditor(null)}>Close</Button>
            </div>
          </form>
        </Card>
      )}
    </Page>
  );
}
