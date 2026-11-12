import React, { useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Banner, Button, Card, Field, Page, Select, Stat, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { day, ingredientsApi, lotsApi, predictionsApi, qty } from "../services/stockwise.js";

export default function QualityPage() {
  const lots = useApi(() => lotsApi.list(), []);
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const catalog = useApi(() => predictionsApi.catalog(), []);
  const [lotId, setLotId] = useState("");
  const [resolution, setResolution] = useState(null);
  const [resolving, setResolving] = useState(false);
  const [form, setForm] = useState({
    assessment_date: "",
    supplier_reported_age_days: "",
    freshness_score_1_to_5: "3",
    intake_temperature_c: "",
    packaging_type: "",
    save_on_lot: true,
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);

  const lot = (lots.data || []).find((item) => String(item.id) === lotId);
  const identityReady = Boolean(resolution?.supported && resolution.ai_product_id);

  async function chooseLot(value) {
    setLotId(value);
    setResolution(null);
    setResult(null);
    setError("");
    if (!value) return;
    setResolving(true);
    try {
      setResolution(await lotsApi.modelProduct(value));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setResolving(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    setRunning(true);
    setError("");
    setResult(null);
    try {
      const response = await lotsApi.estimate(lot.id, {
        ai_product_id: resolution.ai_product_id,
        assessment_date: form.assessment_date,
        supplier_reported_age_days: Number(form.supplier_reported_age_days),
        freshness_score_1_to_5: Number(form.freshness_score_1_to_5),
        intake_temperature_c: Number(form.intake_temperature_c),
        packaging_type: form.packaging_type,
        save_on_lot: form.save_on_lot,
      });
      setResult(response);
      await lots.reload();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <Page
      emoji="🧠"
      title="Quality life"
      description="The XGBoost model estimates remaining acceptable quality from an assessment. It is not an official expiration date and it is not a food-safety decision."
    >
      {(lots.error || catalog.error) && <ErrorMessage message={lots.error || catalog.error} onRetry={() => { lots.reload(); catalog.reload(); }} />}
      {catalog.data && catalog.data.historical_mean_baseline_saved === false && (
        <Banner tone="info">No per-product historical-mean baseline was saved with the model, so long-life categories do not receive a fallback estimate.</Banner>
      )}
      <Card emoji="🧪" title="Assessment" tone="purple">
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-2">
          <div className="md:col-span-2">
            <Field label="Lot">
              <Select required value={lotId} onChange={(event) => chooseLot(event.target.value)}>
                <option value="">Select</option>
                {(lots.data || []).map((item) => (
                  <option key={item.id} value={item.id}>#{item.id} · {(ingredients.data || []).find((ingredientItem) => ingredientItem.id === item.ingredient_id)?.name || item.ingredient_id}</option>
                ))}
              </Select>
            </Field>
          </div>
          {resolving && <p className="text-sm text-slate-500 md:col-span-2">Checking the quality-life model...</p>}
          {resolution && !resolution.supported && (
            <div className="md:col-span-2"><Banner tone="warning">{resolution.message}</Banner></div>
          )}
          {lot && (
            <div className="md:col-span-2">
              <Banner tone="info">Official expiration for this lot: {day(lot.expiration_date)}. That date is not replaced by the estimate.</Banner>
            </div>
          )}
          <Field label="Assessment date"><TextInput required type="date" value={form.assessment_date} onChange={(event) => setForm({ ...form, assessment_date: event.target.value })} /></Field>
          <Field label="Supplier-reported age (days)"><TextInput required type="number" min="0" step="0.1" value={form.supplier_reported_age_days} onChange={(event) => setForm({ ...form, supplier_reported_age_days: event.target.value })} /></Field>
          <Field label="Freshness score (1–5)">
            <Select value={form.freshness_score_1_to_5} onChange={(event) => setForm({ ...form, freshness_score_1_to_5: event.target.value })}>
              {[1, 2, 3, 4, 5].map((score) => <option key={score} value={score}>{score}</option>)}
            </Select>
          </Field>
          <Field label="Intake temperature (°C)"><TextInput required type="number" step="0.1" value={form.intake_temperature_c} onChange={(event) => setForm({ ...form, intake_temperature_c: event.target.value })} /></Field>
          <Field label="Packaging">
            <Select required value={form.packaging_type} onChange={(event) => setForm({ ...form, packaging_type: event.target.value })}>
              <option value="">Select</option>
              {(catalog.data?.packaging_types || []).map((item) => <option key={item} value={item}>{item}</option>)}
            </Select>
          </Field>
          <label className="flex items-center gap-2 text-sm text-slate-600 md:col-span-2">
            <input type="checkbox" checked={form.save_on_lot} onChange={(event) => setForm({ ...form, save_on_lot: event.target.checked })} />
            Store the estimated date on the lot. The official expiration date stays unchanged.
          </label>
          <div><Button variant="ai" disabled={!identityReady || resolving || running} type="submit">{running ? "Estimating..." : "Estimate quality life"}</Button></div>
        </form>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      {result && (
        <Card emoji="🧠" title="Estimated quality life" tone="purple">
          <Banner tone="warning">{result.estimate.disclaimer}</Banner>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <Stat emoji="⏳" tone="purple" label="Remaining days" value={qty(result.estimate.predicted_remaining_days)} />
            <Stat emoji="📅" tone="orange" label="Estimated quality limit" value={result.estimate.estimated_quality_limit_date} />
            <Stat emoji="🏷️" tone="blue" label="Official expiration" value={day(result.official_expiration_date)} />
          </div>
          <p className="mt-3 text-sm text-slate-500">{result.baseline_note}</p>
        </Card>
      )}
    </Page>
  );
}
