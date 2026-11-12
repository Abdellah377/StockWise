import React, { useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Badge, Banner, Button, Card, Field, Page, Select, Stat, Table, TextInput } from "../components/ui.jsx";
import { useApp } from "../context/AppContext.jsx";
import { useApi } from "../hooks/useApi.js";
import { day, ingredientsApi, qty, stockApi } from "../services/stockwise.js";

export default function InventoryPage() {
  const { searchQuery } = useApp();
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const stocks = useApi(() => stockApi.list(), []);
  const movements = useApi(() => stockApi.movements(), []);
  const low = useApi(() => stockApi.low(), []);
  const [form, setForm] = useState({ ingredient_id: "", quantity: "" });
  const [error, setError] = useState("");

  const nameFor = (id) => (ingredients.data || []).find((item) => item.id === id)?.name || id;
  const unitFor = (id) => (ingredients.data || []).find((item) => item.id === id)?.unit_of_measure || "";

  async function move(kind) {
    setError("");
    try {
      const payload = { ingredient_id: Number(form.ingredient_id), quantity: Number(form.quantity) };
      if (kind === "entry") await stockApi.entry(payload);
      else await stockApi.exit(payload);
      setForm({ ingredient_id: form.ingredient_id, quantity: "" });
      await Promise.all([stocks.reload(), movements.reload(), low.reload()]);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  const stockRows = (stocks.data || [])
    .map((stock) => ({ ...stock, name: nameFor(stock.ingredient_id), unit: unitFor(stock.ingredient_id) }))
    .filter((stock) => String(stock.name).toLowerCase().includes(searchQuery.toLowerCase()));

  const errorMessage = ingredients.error || stocks.error || movements.error || low.error;

  return (
    <Page
      emoji="📦"
      title="Inventory"
      description="This is the aggregate balance. Lot quantities are tracked separately and are not added to this balance."
    >
      {errorMessage && <ErrorMessage message={errorMessage} onRetry={() => { ingredients.reload(); stocks.reload(); movements.reload(); low.reload(); }} />}
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat emoji="📦" tone="blue" label="Balances" value={(stocks.data || []).length} hint="One row per ingredient" />
        <Stat emoji="⚠️" tone={(low.data || []).length ? "red" : "green"} label="Low stock" value={(low.data || []).length} hint="At or below the minimum" />
        <Stat emoji="🔁" tone="green" label="Movements" value={(movements.data || []).length} hint="Entries and exits" />
      </div>
      <Card emoji="➕" title="Stock movement" tone="green">
        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Ingredient">
            <Select value={form.ingredient_id} onChange={(event) => setForm({ ...form, ingredient_id: event.target.value })}>
              <option value="">Select</option>
              {(ingredients.data || []).map((ingredient) => (
                <option key={ingredient.id} value={ingredient.id}>{ingredient.name} ({ingredient.unit_of_measure})</option>
              ))}
            </Select>
          </Field>
          <Field label="Quantity">
            <TextInput type="number" min="0.001" step="0.001" value={form.quantity} onChange={(event) => setForm({ ...form, quantity: event.target.value })} />
          </Field>
          <div className="flex items-end gap-2 md:col-span-2">
            <Button onClick={() => move("entry")}>Add stock</Button>
            <Button variant="secondary" onClick={() => move("exit")}>Remove stock</Button>
          </div>
        </div>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      <Card emoji="📋" title="Current balances" tone="blue">
        <Table
          rows={stockRows}
          emptyEmoji="📦"
          emptyTitle="No stock balances"
          emptyMessage="Add stock for an ingredient. A missing row means no balance has been recorded."
          columns={[
            { key: "name", label: "Ingredient", render: (row) => row.name },
            { key: "status", label: "Status", render: (row) => (low.data || []).some((item) => item.ingredient_id === row.ingredient_id) ? <Badge tone="danger">Low</Badge> : <Badge tone="ok">Healthy</Badge> },
            { key: "quantity", label: "Quantity", render: (row) => `${qty(row.quantity)} ${row.unit}` },
            { key: "updated", label: "Updated", render: (row) => day(row.updated_at) },
          ]}
        />
      </Card>
      <Card emoji="🚨" title="Low-stock alerts" tone="red">
        <Table
          rows={low.data || []}
          rowKey={(row) => row.ingredient_id}
          emptyTitle="No alerts"
          columns={[
            { key: "name", label: "Ingredient", render: (row) => row.ingredient_name },
            { key: "quantity", label: "On hand", render: (row) => `${qty(row.quantity)} ${row.unit_of_measure || ""}` },
            { key: "min", label: "Minimum", render: (row) => qty(row.min_threshold) },
          ]}
        />
      </Card>
      <Card emoji="🧾" title="Movement history" tone="blue">
        <Table
          rows={movements.data || []}
          emptyTitle="No movements"
          columns={[
            { key: "date", label: "Date", render: (row) => day(row.movement_date) },
            { key: "ingredient", label: "Ingredient", render: (row) => row.ingredient?.name || nameFor(row.ingredient_id) },
            { key: "type", label: "Type", render: (row) => <Badge tone={row.movement_type === "entry" ? "ok" : "warning"}>{row.movement_type}</Badge> },
            { key: "quantity", label: "Quantity", render: (row) => qty(row.quantity) },
            { key: "reason", label: "Reason", render: (row) => row.reason || "—" },
          ]}
        />
      </Card>
    </Page>
  );
}
