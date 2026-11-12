import React, { useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Badge, Banner, Button, Card, Field, Page, Select, Table, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { consumptionApi, day, ingredientsApi, qty, salesApi } from "../services/stockwise.js";

function aggregate(lines) {
  const grouped = new Map();
  for (const line of lines || []) {
    for (const item of line.ingredients || []) {
      const key = `${item.ingredient_id}:${item.unit_of_measure}`;
      const current = grouped.get(key) || { ...item, theoretical_quantity: 0 };
      current.theoretical_quantity += Number(item.theoretical_quantity);
      grouped.set(key, current);
    }
  }
  return [...grouped.values()];
}

export default function ConsumptionPage() {
  const sales = useApi(() => salesApi.list(), []);
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const records = useApi(() => consumptionApi.records(), []);
  const [saleId, setSaleId] = useState("");
  const [theoretical, setTheoretical] = useState(null);
  const [actuals, setActuals] = useState({});
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function loadTheoretical(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      const result = await consumptionApi.theoreticalForSale(saleId);
      setTheoretical(result);
      const next = {};
      for (const item of aggregate(result.lines)) next[item.ingredient_id] = "";
      setActuals(next);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function saveActuals(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    const sale = (sales.data || []).find((item) => String(item.id) === String(saleId));
    const period = sale?.sale_date || new Date().toISOString();
    try {
      for (const item of aggregate(theoretical.lines)) {
        const real = actuals[item.ingredient_id];
        if (real === "" || real == null) throw new Error(`Enter the actual quantity for ${item.ingredient_name || "the ingredient"}.`);
        await consumptionApi.record({
          ingredient_id: item.ingredient_id,
          service_id: sale?.service_id,
          theoretical_quantity: item.theoretical_quantity,
          real_quantity: Number(real),
          unit_of_measure: item.unit_of_measure,
          period_start: period,
          period_end: period,
        });
      }
      setMessage("Actual consumption was stored. Stock was not changed.");
      await records.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  const ingredientName = (id) => (ingredients.data || []).find((item) => item.id === id)?.name || id;

  return (
    <Page
      emoji="📉"
      title="Consumption"
      description="Theoretical use is calculated from the sale and the recipe. Actual use is a separate record. The difference is actual minus theoretical. Neither action changes the stock balance."
    >
      {(sales.error || records.error) && <ErrorMessage message={sales.error || records.error} onRetry={() => { sales.reload(); records.reload(); }} />}
      <Card emoji="🧮" title="Calculate theoretical use" tone="blue">
        <form onSubmit={loadTheoretical} className="flex flex-wrap items-end gap-3">
          <Field label="Sale">
            <Select required value={saleId} onChange={(event) => setSaleId(event.target.value)}>
              <option value="">Select</option>
              {(sales.data || []).map((sale) => (
                <option key={sale.id} value={sale.id}>#{sale.id} · {day(sale.sale_date)} · {qty(sale.total_amount)}</option>
              ))}
            </Select>
          </Field>
          <Button type="submit">Calculate</Button>
        </form>
      </Card>
      {theoretical && (
        <Card emoji="📋" title={`Sale #${theoretical.sale_id}`} tone="green">
          <Banner tone={theoretical.cancelled ? "warning" : "info"}>{theoretical.warning || theoretical.note}</Banner>
          <form onSubmit={saveActuals} className="mt-4 space-y-3">
            {aggregate(theoretical.lines).map((item) => (
              <div key={item.ingredient_id} className="grid items-end gap-3 md:grid-cols-3">
                <div>
                  <div className="font-medium text-slate-800">{item.ingredient_name}</div>
                  <div className="text-xs text-slate-500">Theoretical {qty(item.theoretical_quantity)} {item.unit_of_measure}</div>
                </div>
                <Field label="Actual quantity">
                  <TextInput
                    required
                    type="number"
                    min="0"
                    step="0.001"
                    value={actuals[item.ingredient_id] ?? ""}
                    onChange={(event) => setActuals({ ...actuals, [item.ingredient_id]: event.target.value })}
                  />
                </Field>
                <div className="pb-2 text-sm text-slate-500">{item.unit_of_measure}</div>
              </div>
            ))}
            {(theoretical.lines || []).some((line) => line.warning) && (
              <Banner tone="warning">{theoretical.lines.find((line) => line.warning)?.warning}</Banner>
            )}
            <Button type="submit">Record actual consumption</Button>
          </form>
        </Card>
      )}
      {error && <Banner tone="error">{error}</Banner>}
      {message && <Banner tone="ok">{message}</Banner>}
      <Card emoji="📚" title="Stored consumption records" tone="blue">
        <Table
          rows={records.data || []}
          emptyEmoji="📉"
          emptyTitle="No consumption records"
          emptyMessage="Calculate a sale, then record the actual quantities used that day."
          columns={[
            { key: "ingredient", label: "Ingredient", render: (row) => ingredientName(row.ingredient_id) },
            { key: "theoretical", label: "Theoretical", render: (row) => `${qty(row.theoretical_quantity)} ${row.unit_of_measure}` },
            { key: "real", label: "Actual", render: (row) => `${qty(row.real_quantity)} ${row.unit_of_measure}` },
            { key: "deviation", label: "Deviation", render: (row) => <Badge tone={Number(row.deviation) > 0 ? "warning" : "ok"}>{qty(row.deviation)} {row.unit_of_measure}</Badge> },
            { key: "period", label: "Day", render: (row) => day(row.period_start) },
          ]}
        />
      </Card>
    </Page>
  );
}
