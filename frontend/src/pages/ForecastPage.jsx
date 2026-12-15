import React, { useMemo, useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Badge, Banner, Bars, Button, Card, Field, Page, Select, Table, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { ingredientsApi, predictionsApi, qty } from "../services/stockwise.js";

function isoDate(date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function shiftDate(iso, days) {
  const date = new Date(`${iso}T00:00:00`);
  date.setDate(date.getDate() + days);
  return isoDate(date);
}

export default function ForecastPage() {
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const catalog = useApi(() => predictionsApi.catalog(), []);
  const saved = useApi(() => predictionsApi.list(), []);
  const [ingredientId, setIngredientId] = useState("");
  const [resolution, setResolution] = useState(null);
  const [resolving, setResolving] = useState(false);
  const [historySource, setHistorySource] = useState("consumption");
  const [startDate, setStartDate] = useState("");
  const [quantities, setQuantities] = useState({});
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);

  const ingredient = (ingredients.data || []).find((item) => String(item.id) === ingredientId);
  const identityReady = Boolean(resolution?.supported && resolution.ai_product_id);
  const historyDates = useMemo(() => (startDate ? Array.from({ length: 28 }, (_, index) => shiftDate(startDate, index - 28)) : []), [startDate]);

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
      ingredient_id: ingredient.id,
      ai_product_id: resolution.ai_product_id,
      history_source: historySource,
      save: false,
    };
    if (historySource !== "demo" || startDate) body.forecast_start_date = startDate || null;
    if (historySource === "request") {
      body.history = historyDates.map((date) => ({
        date,
        quantity: Number(quantities[date]),
        unit: resolution.model_unit,
      }));
    }
    try {
      const response = await predictionsApi.generate(body);
      setResult(response);
      const forecast = response.forecast;
      sessionStorage.setItem(
        "stockwise_last_forecast",
        JSON.stringify({
          ingredient_id: ingredient.id,
          ai_product_id: resolution.ai_product_id,
          demo_data: response.demo_data,
          planning_start_date: forecast.forecast_start_date,
          daily_predictions: forecast.daily_predictions,
          unit: forecast.unit,
        })
      );
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setRunning(false);
    }
  }

  async function saveWeeklyTotal() {
    if (!result || result.demo_data) return;
    setSaving(true);
    setError("");
    try {
      const forecast = result.forecast;
      await predictionsApi.create({
        ingredient_id: ingredient.id,
        prediction_period: `${forecast.forecast_start_date}/${forecast.daily_predictions.at(-1).date}`,
        predicted_quantity: forecast.weekly_total,
        unit_of_measure: ingredient.unit_of_measure,
        model_version: forecast.model_version,
        status: "estimated",
      });
      await saved.reload();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  const loadError = ingredients.error || catalog.error;

  return (
    <Page
      emoji="📈"
      title="Demand forecast"
      description="The LSTM estimates the next seven daily quantities from the previous 28 days. The result is an estimate. It is not recorded consumption and it does not order anything."
    >
      {loadError && <ErrorMessage message={loadError} onRetry={() => { ingredients.reload(); catalog.reload(); }} />}
      {catalog.data && !catalog.data.lstm_available && <Banner tone="error">{(catalog.data.errors || []).join(" ")}</Banner>}
      <Card emoji="🧠" title="Generate an estimate" tone="purple">
        <form onSubmit={generate} className="space-y-4">
          <Field label="Ingredient">
            <Select required value={ingredientId} onChange={(event) => chooseIngredient(event.target.value)}>
              <option value="">Select</option>
              {(ingredients.data || []).map((item) => (
                <option key={item.id} value={item.id}>{item.name} ({item.unit_of_measure})</option>
              ))}
            </Select>
          </Field>
          {resolving && <p className="text-sm text-slate-500">Checking the forecasting model...</p>}
          {resolution && !resolution.supported && (
            <Banner tone="warning">{resolution.message}</Banner>
          )}
          {resolution?.unit_alias_note && <Banner tone="info">{resolution.unit_alias_note}</Banner>}
          <Field label="History source">
            <Select value={historySource} onChange={(event) => setHistorySource(event.target.value)}>
              <option value="consumption">Recorded daily consumption</option>
              <option value="request">Quantities I enter</option>
              <option value="demo">Demonstration dataset</option>
            </Select>
          </Field>
          {historySource === "demo" && (
            <Banner tone="demo" title="Demonstration data">
              These 28 days come from the saved training file
              {catalog.data?.demo_dataset ? ` (${catalog.data.demo_dataset.source}, ${catalog.data.demo_dataset.first_date} to ${catalog.data.demo_dataset.last_date})` : ""}.
              They are not this restaurant's operational history, and the result cannot be saved as an operational forecast.
            </Banner>
          )}
          <Field label={historySource === "demo" ? "Forecast start (optional)" : "Forecast start"}>
            <TextInput type="date" required={historySource !== "demo"} value={startDate} onChange={(event) => setStartDate(event.target.value)} />
          </Field>
          {historySource === "request" && historyDates.length > 0 && (
            <div className="grid gap-2 md:grid-cols-4">
              {historyDates.map((date) => (
                <Field key={date} label={date}>
                  <TextInput
                    required
                    type="number"
                    min="0"
                    step="0.001"
                    value={quantities[date] ?? ""}
                    onChange={(event) => setQuantities({ ...quantities, [date]: event.target.value })}
                  />
                </Field>
              ))}
            </div>
          )}
          <Button variant="ai" disabled={!identityReady || resolving || running} type="submit">{running ? "Running the model..." : "Generate estimate"}</Button>
        </form>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      {result && (
        <Card emoji="📈" title="Seven-day estimate" tone="purple">
          {result.demo_data && <Banner tone="demo" title="Demonstration result">This forecast was produced from the training dataset, not from operational records.</Banner>}
          <Banner tone="info">{result.note}</Banner>
          <div className="mt-4 rounded-2xl bg-gradient-to-br from-violet-600 via-fuchsia-600 to-emerald-600 px-5 py-4 text-white shadow-lg shadow-violet-600/20">
            <div className="text-xs font-semibold uppercase tracking-wide text-violet-100">Weekly total</div>
            <div className="mt-1 font-mono text-3xl font-bold tracking-tight">
              {qty(result.forecast.weekly_total)} <span className="text-lg font-semibold">{result.forecast.unit}</span>
            </div>
            <p className="mt-1 text-xs text-violet-100">{result.forecast.model_version} · history: {result.history_source}</p>
          </div>
          <div className="mb-4">
            <Bars
              tone="purple"
              label="Seven-day demand estimate"
              items={result.forecast.daily_predictions.map((row) => ({
                label: row.date.slice(5),
                value: row.quantity,
                display: `${qty(row.quantity)} ${result.forecast.unit}`,
              }))}
            />
          </div>
          <Table
            rows={result.forecast.daily_predictions}
            rowKey={(row) => row.date}
            columns={[
              { key: "date", label: "Date", render: (row) => row.date },
              { key: "quantity", label: "Estimated quantity", render: (row) => `${qty(row.quantity)} ${result.forecast.unit}` },
            ]}
          />
          <div className="mt-3">
            <Button variant="secondary" disabled={result.demo_data || saving} onClick={saveWeeklyTotal}>
              {result.demo_data ? "Demonstration results are not saved" : saving ? "Saving..." : "Save weekly total"}
            </Button>
          </div>
        </Card>
      )}
      <Card emoji="💾" title="Saved weekly totals" tone="blue">
        <Table
          rows={saved.data || []}
          emptyTitle="No saved predictions"
          columns={[
            { key: "ingredient", label: "Ingredient", render: (row) => (ingredients.data || []).find((item) => item.id === row.ingredient_id)?.name || row.ingredient_id },
            { key: "period", label: "Period", render: (row) => row.prediction_period },
            { key: "quantity", label: "Weekly total", render: (row) => `${qty(row.predicted_quantity)} ${row.unit_of_measure}` },
            { key: "status", label: "Status", render: (row) => <Badge tone="ai">{row.status}</Badge> },
          ]}
        />
      </Card>
    </Page>
  );
}
