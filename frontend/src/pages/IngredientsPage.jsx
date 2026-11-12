import React, { useState } from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { SkeletonTable } from "../components/common/LoadingState.jsx";
import { Badge, Banner, Button, Card, Field, Page, Select, Table, TextInput } from "../components/ui.jsx";
import { useApp } from "../context/AppContext.jsx";
import { useApi } from "../hooks/useApi.js";
import { ingredientsApi, qty } from "../services/stockwise.js";

const UNITS = ["kg", "g", "L", "ml", "unit"];
const emptyForm = { name: "", description: "", category: "", unit_of_measure: "kg", min_threshold: "0" };

export default function IngredientsPage() {
  const { searchQuery } = useApp();
  const list = useApi(() => ingredientsApi.list(), []);
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function update(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const payload = {
      name: form.name.trim(),
      description: form.description || null,
      category: form.category || null,
      unit_of_measure: form.unit_of_measure,
      min_threshold: Number(form.min_threshold),
    };
    try {
      if (editingId) await ingredientsApi.update(editingId, payload);
      else await ingredientsApi.create(payload);
      setForm(emptyForm);
      setEditingId(null);
      await list.reload();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  async function remove(id) {
    if (!window.confirm("Delete this ingredient?")) return;
    setError("");
    try {
      await ingredientsApi.remove(id);
      await list.reload();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  const rows = (list.data || []).filter((item) =>
    `${item.name} ${item.category || ""}`.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <Page
      emoji="🥕"
      title="Ingredients"
      description="Names and units are the identity used later to match an ingredient with a trained model product. Countable items use unit, which corresponds to the model's pieces."
    >
      <Card emoji="➕" title={editingId ? "Edit ingredient" : "New ingredient"} tone="green">
        <form onSubmit={submit} className="grid gap-3 md:grid-cols-5">
          <Field label="Name">
            <TextInput required value={form.name} onChange={(event) => update("name", event.target.value)} />
          </Field>
          <Field label="Category">
            <TextInput value={form.category} onChange={(event) => update("category", event.target.value)} />
          </Field>
          <Field label="Unit">
            <Select value={form.unit_of_measure} onChange={(event) => update("unit_of_measure", event.target.value)}>
              {UNITS.map((unit) => (
                <option key={unit} value={unit}>{unit}</option>
              ))}
            </Select>
          </Field>
          <Field label="Minimum stock">
            <TextInput
              required
              type="number"
              min="0"
              step="0.001"
              value={form.min_threshold}
              onChange={(event) => update("min_threshold", event.target.value)}
            />
          </Field>
          <div className="flex items-end gap-2">
            <Button disabled={saving} type="submit">{saving ? "Saving..." : editingId ? "Update" : "Create"}</Button>
            {editingId && (
              <Button type="button" variant="secondary" onClick={() => { setEditingId(null); setForm(emptyForm); }}>
                Cancel
              </Button>
            )}
          </div>
          <Field label="Description">
            <TextInput value={form.description} onChange={(event) => update("description", event.target.value)} />
          </Field>
        </form>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
      </Card>
      {list.loading ? <SkeletonTable /> : list.error ? <ErrorMessage message={list.error} onRetry={list.reload} /> : (
        <Table
          rows={rows}
          emptyEmoji="🥕"
          emptyTitle="No ingredients"
          emptyMessage="Create the first ingredient to start stock, recipes, and forecasts."
          columns={[
            { key: "name", label: "Name", render: (row) => <span className="font-semibold text-slate-900">{row.name}</span> },
            { key: "category", label: "Category", render: (row) => row.category ? <Badge tone="info">{row.category}</Badge> : "—" },
            { key: "unit", label: "Unit", render: (row) => <Badge>{row.unit_of_measure}</Badge> },
            { key: "min", label: "Minimum", render: (row) => qty(row.min_threshold) },
            {
              key: "actions",
              label: "",
              render: (row) => (
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setEditingId(row.id);
                      setForm({
                        name: row.name,
                        description: row.description || "",
                        category: row.category || "",
                        unit_of_measure: row.unit_of_measure,
                        min_threshold: String(row.min_threshold),
                      });
                    }}
                  >
                    Edit
                  </Button>
                  <Button variant="danger" onClick={() => remove(row.id)}>Delete</Button>
                </div>
              ),
            },
          ]}
        />
      )}
    </Page>
  );
}
