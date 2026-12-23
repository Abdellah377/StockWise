import React, { useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Badge, Banner, Bars, Button, Card, Field, Page, Select, Table, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { ingredientsApi, predictionsApi, qty } from "../services/stockwise.js";

export default function ForecastPage() {
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const catalog = useApi(() => predictionsApi.catalog(), []);
  const saved = useApi(() => predictionsApi.list(), []);
  const [ingredientId, setIngredientId] = useState("");
  const [resolution, setResolution] = useState(null);
  const [resolving, setResolving] = useState(false);
  const [startDate, setStartDate] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);

  const ingredient = (ingredients.data || []).find((item) => String(item.id) === ingredientId);
  const identityReady = Boolean(resolution?.supported && resolution.ai_product_id);
  const simulationSource = catalog.data?.forecast_data_source === "simulation";
  const simulation = catalog.data?.simulation;
  const syntheticResult = Boolean(result?.demo_data);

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

  function changeStartDate(value) {
    setStartDate(value);
    setResult(null);
    setError("");
  }

  async function generate(event) {
    event.preventDefault();
    if (!ingredient || !identityReady) return;
    if (simulationSource && startDate &&
        (startDate < simulation?.first_forecast_start_date ||
         startDate > simulation?.last_forecast_start_date)) {
      setError("Choose a forecast start within the supported V6 date range.");
      return;
    }
    setRunning(true);
    setError("");
    setResult(null);
    const body = {
      ingredient_id: ingredient.id,
      ai_product_id: resolution.ai_product_id,
      save: false,
    };
    if (startDate) body.forecast_start_date = startDate;
    try {
      setResult(await predictionsApi.generate(body));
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
      description="Estimate seven days of ingredient demand with the V6 LSTM model. The application selects the data source internally."
    >
      {loadError && <ErrorMessage message={loadError} onRetry={() => { ingredients.reload(); catalog.reload(); }} />}
      {catalog.data && !catalog.data.lstm_available && <Banner tone="error">{(catalog.data.errors || []).join(" ")}</Banner>}
      {simulationSource && simulation && (
        <Banner tone="demo" title="V6 simulation environment">
          Forecasts use the synthetic SIM001 dataset from {simulation.first_date} to {simulation.last_date}.
          They are not operational demand and cannot be saved or used for purchasing.
        </Banner>
      )}
      {!simulationSource && catalog.data && (
        <Banner tone="info">
          Operational V6 forecasts require complete real customer and consumption history in this environment.
        </Banner>
      )}
      {!simulationSource && catalog.data?.operational && !catalog.data.operational.configured && (
        <Banner tone="warning">
          No operational V6 store identity is configured for this environment. Forecasting will refuse to guess a store.
        </Banner>
      )}
      <Card emoji="🧠" title="Generate an estimate" tone="purple">
        <form onSubmit={generate} className="space-y-4">
          <Field label="Ingredient">
            <Select required disabled={running || saving || resolving} value={ingredientId} onChange={(event) => chooseIngredient(event.target.value)}>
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
          <Field label={simulationSource ? "Forecast start (optional)" : "Forecast start"}>
            <TextInput
              type="date"
              disabled={running || saving}
              required={!simulationSource}
              min={simulationSource ? simulation?.first_forecast_start_date : undefined}
              max={simulationSource ? simulation?.last_forecast_start_date : undefined}
              value={startDate}
              onChange={(event) => changeStartDate(event.target.value)}
            />
            {simulationSource && simulation && (
              <p className="mt-1 text-xs text-slate-500">
                Choose {simulation.first_forecast_start_date} to {simulation.last_forecast_start_date}, or leave blank to use {simulation.last_forecast_start_date}.
              </p>
            )}
          </Field>
          <Button variant="ai" disabled={!identityReady || resolving || running || saving} type="submit">{running ? "Running the model..." : "Generate estimate"}</Button>
        </form>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      {result && (
        <Card emoji="📈" title="Seven-day estimate" tone="purple">
          <div className="rounded-2xl bg-gradient-to-br from-violet-600 via-fuchsia-600 to-emerald-600 px-5 py-4 text-white shadow-lg shadow-violet-600/20">
            <div className="text-xs font-semibold uppercase tracking-wide text-violet-100">Weekly total</div>
            <div className="mt-1 font-mono text-3xl font-bold tracking-tight">
              {qty(result.forecast.weekly_total)} <span className="text-lg font-semibold">{result.forecast.unit}</span>
            </div>
            <p className="mt-1 text-xs text-violet-100">
              {result.forecast.model_version} · start {result.forecast.forecast_start_date}
            </p>
          </div>
          <div className="my-4">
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
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" disabled={result.demo_data || saving} onClick={saveWeeklyTotal}>
              {result.demo_data ? "Synthetic results are not saved" : saving ? "Saving..." : "Save weekly total"}
            </Button>
            <Badge tone={syntheticResult ? "warning" : "ai"}>
              {syntheticResult ? "Simulation data" : "Operational data"}
            </Badge>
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
            { key: "model", label: "Model", render: (row) => row.model_version || "—" },
            { key: "status", label: "Status", render: (row) => <Badge tone="ai">{row.status}</Badge> },
          ]}
        />
      </Card>
    </Page>
  );
}
