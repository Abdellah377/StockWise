import React, { useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Banner, Bars, Button, Card, Field, Page, Select, Stat, Table, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { ingredientsApi, predictionsApi, purchasingApi, qty } from "../services/stockwise.js";

export default function PurchasingPage() {
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const saved = useApi(() => purchasingApi.list(), []);
  const [ingredientId, setIngredientId] = useState("");
  const [resolution, setResolution] = useState(null);
  const [resolving, setResolving] = useState(false);
  const [deliveryDate, setDeliveryDate] = useState("");
  const [extraStock, setExtraStock] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);

  const ingredient = (ingredients.data || []).find((item) => String(item.id) === ingredientId);
  const identityReady = Boolean(resolution?.supported && resolution.ai_product_id);

  async function chooseIngredient(value) {
    setIngredientId(value);
    setResolution(null);
    setResult(null);
    setError("");
    if (!value) return;
    setResolving(true);
    try {
      setResolution(await predictionsApi.modelProduct(value));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setResolving(false);
    }
  }

  async function generate(event) {
    event.preventDefault();
    setRunning(true);
    setError("");
    setResult(null);
    const body = {
      ingredient_id: Number(ingredientId),
      requested_delivery_date: deliveryDate,
    };
    if (extraStock !== "") body.safety_stock = Number(extraStock);
    try {
      setResult(await purchasingApi.recommend(body));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setRunning(false);
    }
  }

  async function saveRecommendation() {
    setError("");
    try {
      await purchasingApi.create({
        ingredient_id: Number(ingredientId),
        period: `${result.forecast_start_date}/${result.forecast_end_date}`,
        predicted_required_quantity: result.predicted_demand,
        available_quantity: result.usable_stock,
        recommended_order_quantity: result.recommended_quantity,
        recommended_use_quantity: 0,
        justification: (result.explanation || result.delivery_note || "").slice(0, 255),
      });
      await saved.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  return (
    <Page
      emoji="💡"
      title="Purchasing"
      description="Choose an ingredient and the day you want it delivered. The recommendation is a flexible quantity. It does not create a purchase order."
    >
      {ingredients.error && <ErrorMessage message={ingredients.error} onRetry={ingredients.reload} />}
      <Card emoji="🛒" title="What do you need?" tone="purple">
        <form onSubmit={generate} className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Ingredient">
              <Select required value={ingredientId} onChange={(event) => chooseIngredient(event.target.value)}>
                <option value="">Select</option>
                {(ingredients.data || []).map((item) => (
                  <option key={item.id} value={item.id}>{item.name} ({item.unit_of_measure})</option>
                ))}
              </Select>
            </Field>
            <Field label="Expected delivery date">
              <TextInput required type="date" value={deliveryDate} onChange={(event) => setDeliveryDate(event.target.value)} />
            </Field>
          </div>
          {resolving && <p className="text-sm text-slate-500">Checking the forecasting model...</p>}
          {resolution && !resolution.supported && <Banner tone="warning">{resolution.message}</Banner>}
          <details className="rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-600">
            <summary className="cursor-pointer font-semibold text-slate-700">Advanced settings</summary>
            <div className="mt-3 max-w-xs">
              <Field label="Optional extra stock">
                <TextInput
                  type="number"
                  min="0"
                  step="0.001"
                  placeholder="0"
                  value={extraStock}
                  onChange={(event) => setExtraStock(event.target.value)}
                />
              </Field>
              <p className="mt-1 text-xs text-slate-500">Leave this empty to keep extra stock at zero. No safety-stock setting is stored.</p>
            </div>
          </details>
          <Button variant="ai" disabled={!identityReady || resolving || running} type="submit">
            {running ? "Calculating..." : "Recommend quantity"}
          </Button>
        </form>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      {result && (
        <Card emoji="💡" title="Recommendation" tone="purple">
          <Banner tone="warning" title="Not an order">{result.note}</Banner>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <Stat emoji="🥕" tone="green" label="Ingredient" value={result.ingredient_name} unit={result.unit} />
            <Stat emoji="🛒" tone="purple" label="Recommended quantity" value={qty(result.recommended_quantity)} unit={result.unit} />
            <Stat emoji="📅" tone="orange" label="Requested delivery" value={result.requested_delivery_date} />
          </div>
          <div className="mt-3"><Banner tone="info">{result.delivery_note}</Banner></div>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <Stat emoji="📈" tone="blue" label="Predicted demand" value={qty(result.predicted_demand)} unit={result.unit} />
            <Stat emoji="📦" tone="green" label="Usable stock" value={qty(result.usable_stock)} unit={result.unit} />
            <Stat emoji="💰" tone="orange" label="Estimated cost" value={result.estimated_cost == null ? "—" : qty(result.estimated_cost)} />
          </div>
          <p className="mt-3 text-sm text-slate-600">{result.stock_note}</p>
          <p className="mt-1 text-sm text-slate-600">{result.cost_note}</p>
          {result.explanation && <p className="mt-3 text-sm text-slate-700">{result.explanation}</p>}
          {(result.warnings || []).map((warning) => <div key={warning} className="mt-2"><Banner tone="warning">{warning}</Banner></div>)}
          <div className="mt-4 space-y-4">
            <Bars
              tone="purple"
              label="Predicted demand this week"
              items={(result.daily_demand || []).map((row) => ({
                label: row.date.slice(5),
                value: row.quantity,
                display: `${qty(row.quantity)} ${result.unit}`,
              }))}
            />
            <Table
              rows={result.daily_demand || []}
              rowKey={(row) => row.date}
              columns={[
                { key: "date", label: "Date", render: (row) => row.date },
                { key: "quantity", label: "Predicted demand", render: (row) => `${qty(row.quantity)} ${result.unit}` },
                { key: "shortage", label: "Shortage", render: (row) => `${qty(row.shortage)} ${result.unit}` },
              ]}
            />
          </div>
          <div className="mt-3">
            <Button variant="secondary" onClick={saveRecommendation}>Save recommendation record</Button>
          </div>
        </Card>
      )}
      <Card emoji="💾" title="Saved recommendations" tone="blue">
        <Table
          rows={saved.data || []}
          emptyTitle="No saved recommendations"
          columns={[
            { key: "period", label: "Forecast period", render: (row) => row.period },
            { key: "order", label: "Recommended quantity", render: (row) => qty(row.recommended_order_quantity) },
            { key: "available", label: "Usable stock", render: (row) => qty(row.available_quantity) },
            { key: "why", label: "Note", render: (row) => row.justification || "—" },
          ]}
        />
      </Card>
    </Page>
  );
}
