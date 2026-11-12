import React, { useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Badge, Banner, Button, Card, Field, Page, Select, Table, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { day, ingredientsApi, lotsApi, qty } from "../services/stockwise.js";

const emptyForm = { ingredient_id: "", quantity: "", received_date: "", expiration_date: "", supplier: "", status: "active" };

export default function LotsPage() {
  const ingredients = useApi(() => ingredientsApi.list(), []);
  const lots = useApi(() => lotsApi.list(), []);
  const expiring = useApi(() => lotsApi.expiring(), []);
  const expired = useApi(() => lotsApi.expired(), []);
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState("");

  const nameFor = (id) => (ingredients.data || []).find((item) => item.id === id)?.name || id;

  async function submit(event) {
    event.preventDefault();
    setError("");
    try {
      const payload = {
        ingredient_id: Number(form.ingredient_id),
        quantity: Number(form.quantity),
        status: form.status || "active",
      };
      if (form.received_date) payload.received_date = `${form.received_date}T00:00:00`;
      if (form.expiration_date) payload.expiration_date = `${form.expiration_date}T00:00:00`;
      if (form.supplier) payload.supplier = form.supplier;
      await lotsApi.create(payload);
      setForm(emptyForm);
      await Promise.all([lots.reload(), expiring.reload(), expired.reload()]);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function remove(id) {
    setError("");
    try {
      await lotsApi.remove(id);
      await Promise.all([lots.reload(), expiring.reload(), expired.reload()]);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  const columns = [
    { key: "ingredient", label: "Ingredient", render: (row) => nameFor(row.ingredient_id) },
    { key: "quantity", label: "Quantity", render: (row) => qty(row.quantity) },
    { key: "received", label: "Received", render: (row) => day(row.received_date) },
    { key: "official", label: "Official expiration", render: (row) => {
      const text = String(row.expiration_date || "").slice(0, 10);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return day(row.expiration_date);
      const today = new Date();
      today.setHours(0, 0, 0, 0);
      const daysLeft = Math.round((new Date(`${text}T00:00:00`) - today) / 86400000);
      const tone = daysLeft < 0 ? "danger" : daysLeft <= 7 ? "warning" : "ok";
      const label = daysLeft < 0 ? "Expired" : daysLeft <= 7 ? "Soon" : "Fresh";
      return <span className="inline-flex items-center gap-2">{text} <Badge tone={tone}>{label}</Badge></span>;
    } },
    { key: "estimate", label: "Estimated quality limit", render: (row) => day(row.estimated_limit_date) },
    { key: "supplier", label: "Supplier", render: (row) => row.supplier || "—" },
  ];

  return (
    <Page
      emoji="🗓️"
      title="Lots"
      description="A lot records a received quantity and its official expiration date. Creating a lot does not change the aggregate stock balance. The estimated quality limit, when present, is separate from the official date."
    >
      {(ingredients.error || lots.error) && <ErrorMessage message={ingredients.error || lots.error} onRetry={() => { ingredients.reload(); lots.reload(); }} />}
      <Banner tone="info">Expiring soon means the official expiration date falls within the next 7 days. Already expired lots are listed separately.</Banner>
      <Card emoji="📥" title="New lot" tone="green">
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-3">
          <Field label="Ingredient">
            <Select required value={form.ingredient_id} onChange={(event) => setForm({ ...form, ingredient_id: event.target.value })}>
              <option value="">Select</option>
              {(ingredients.data || []).map((ingredient) => <option key={ingredient.id} value={ingredient.id}>{ingredient.name}</option>)}
            </Select>
          </Field>
          <Field label="Quantity"><TextInput required type="number" min="0.001" step="0.001" value={form.quantity} onChange={(event) => setForm({ ...form, quantity: event.target.value })} /></Field>
          <Field label="Supplier"><TextInput value={form.supplier} onChange={(event) => setForm({ ...form, supplier: event.target.value })} /></Field>
          <Field label="Received"><TextInput type="date" value={form.received_date} onChange={(event) => setForm({ ...form, received_date: event.target.value })} /></Field>
          <Field label="Official expiration"><TextInput type="date" value={form.expiration_date} onChange={(event) => setForm({ ...form, expiration_date: event.target.value })} /></Field>
          <div className="flex items-end"><Button type="submit">Create lot</Button></div>
        </form>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      <Card emoji="📋" title="All lots" tone="blue">
        <Table
          rows={lots.data || []}
          emptyTitle="No lots"
          columns={[...columns, { key: "actions", label: "", render: (row) => <Button variant="danger" onClick={() => remove(row.id)}>Delete</Button> }]}
        />
      </Card>
      <Card emoji="🟠" title="Expiring within 7 days" tone="orange">
        {expiring.error ? <Banner tone="error">{expiring.error}</Banner> : <Table rows={expiring.data || []} emptyTitle="None" columns={columns} />}
      </Card>
      <Card emoji="⛔" title="Expired" tone="red">
        {expired.error ? <Banner tone="error">{expired.error}</Banner> : <Table rows={expired.data || []} emptyTitle="None" columns={columns} />}
      </Card>
    </Page>
  );
}
