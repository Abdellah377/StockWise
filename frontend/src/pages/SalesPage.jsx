import React, { useMemo, useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Badge, Banner, Button, Card, Field, Page, Select, Stat, Table, TextInput } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { day, dishesApi, qty, salesApi } from "../services/stockwise.js";

function today() {
  const date = new Date();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const dayNumber = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${dayNumber}`;
}

export default function SalesPage() {
  const dishes = useApi(() => dishesApi.list(), []);
  const sales = useApi(() => salesApi.list(), []);
  const [form, setForm] = useState({ sale_date: today(), plat_id: "", quantity_sold: "1", unit_price: "" });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const dish = (dishes.data || []).find((item) => String(item.id) === form.plat_id);
  const total = (Number(form.quantity_sold) || 0) * (Number(form.unit_price) || 0);
  const dishName = (id) => (dishes.data || []).find((item) => item.id === id)?.name || "Dish";

  const history = useMemo(() => {
    const rows = [];
    for (const sale of sales.data || []) {
      const lines = sale.details?.length ? sale.details : [];
      if (lines.length === 0) {
        rows.push({ key: `sale-${sale.id}`, sale, line: null });
      } else {
        lines.forEach((line) => rows.push({ key: `line-${line.id}`, sale, line }));
      }
    }
    return rows;
  }, [sales.data]);

  async function submit(event) {
    event.preventDefault();
    if (!dish) return;
    setSaving(true);
    setError("");
    try {
      await salesApi.create({
        sale_date: `${form.sale_date}T00:00:00`,
        service_id: dish.service_id,
        details: [
          {
            plat_id: dish.id,
            service_id: dish.service_id,
            quantity_sold: Number(form.quantity_sold),
            unit_price: Number(form.unit_price),
          },
        ],
      });
      setForm({ sale_date: form.sale_date, plat_id: "", quantity_sold: "1", unit_price: "" });
      await sales.reload();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  async function cancel(id) {
    setError("");
    try {
      await salesApi.cancel(id);
      await sales.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  return (
    <Page emoji="🛒" title="Sales" description="Record the dishes sold. The total is quantity times the unit price. A sale does not reduce ingredient stock.">
      {(dishes.error || sales.error) && (
        <ErrorMessage message={dishes.error || sales.error} onRetry={() => { dishes.reload(); sales.reload(); }} />
      )}
      <Card emoji="🧾" title="Record a sale" tone="green">
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-4 md:items-end">
          <Field label="Date">
            <TextInput required type="date" value={form.sale_date} onChange={(event) => setForm({ ...form, sale_date: event.target.value })} />
          </Field>
          <Field label="Dish">
            <Select
              required
              value={form.plat_id}
              onChange={(event) => {
                const selected = (dishes.data || []).find((item) => String(item.id) === event.target.value);
                setForm({ ...form, plat_id: event.target.value, unit_price: selected ? String(selected.price) : "" });
              }}
            >
              <option value="">Select</option>
              {(dishes.data || []).map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </Select>
          </Field>
          <Field label="Quantity sold">
            <TextInput required type="number" min="0.001" step="0.001" value={form.quantity_sold} onChange={(event) => setForm({ ...form, quantity_sold: event.target.value })} />
          </Field>
          <Field label="Unit price (MAD)">
            <TextInput required type="number" min="0" step="0.01" value={form.unit_price} onChange={(event) => setForm({ ...form, unit_price: event.target.value })} />
          </Field>
          <div className="md:col-span-4 flex flex-wrap items-center justify-between gap-3">
            <Stat emoji="💰" tone="green" label="Total" value={qty(total)} unit="MAD" hint="Quantity × unit price" />
            <Button disabled={saving || !dish} type="submit">{saving ? "Saving..." : "Record sale"}</Button>
          </div>
        </form>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      <Card emoji="📚" title="Sales history" tone="blue">
        <Table
          rows={history}
          rowKey={(row) => row.key}
          emptyEmoji="🛒"
          emptyTitle="No sales yet"
          emptyMessage="Choose a dish, enter how many were sold, and the total is calculated for you."
          columns={[
            { key: "date", label: "Date", render: (row) => day(row.sale.sale_date) },
            { key: "dish", label: "Dish", render: (row) => (row.line ? dishName(row.line.plat_id) : "—") },
            { key: "quantity", label: "Quantity", render: (row) => (row.line ? qty(row.line.quantity_sold) : "—") },
            { key: "price", label: "Unit price", render: (row) => (row.line ? `${qty(row.line.unit_price)} MAD` : "—") },
            { key: "total", label: "Total", render: (row) => `${qty(row.line ? row.line.total_amount : row.sale.total_amount)} MAD` },
            {
              key: "status",
              label: "Status",
              render: (row) => ((row.sale.note || "").toLowerCase().includes("cancelled") ? <Badge tone="danger">Cancelled</Badge> : <Badge tone="ok">Recorded</Badge>),
            },
            {
              key: "actions",
              label: "",
              render: (row) => (
                <Button
                  variant="secondary"
                  disabled={(row.sale.note || "").toLowerCase().includes("cancelled")}
                  onClick={() => cancel(row.sale.id)}
                >
                  {(row.sale.note || "").toLowerCase().includes("cancelled") ? "Marked cancelled" : "Mark cancelled"}
                </Button>
              ),
            },
          ]}
        />
      </Card>
    </Page>
  );
}
