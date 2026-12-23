import React from "react";
import { Badge, Bars, Stat, Table } from "../ui.jsx";
import { qty } from "../../services/stockwise.js";
import DemandForecastCard from "./DemandForecastCard.jsx";

const statusTone = (status) => {
  if (["out", "expired", "shortage"].includes(status)) return "warning";
  if (["low", "tight", "not_recorded", "expiring"].includes(status)) return "warning";
  return "ok";
};

function SimulationBadge({ simulation }) {
  return <Badge tone={simulation ? "warning" : "ai"}>{simulation ? "Simulation data" : "Operational data"}</Badge>;
}

function DemandComparison({ data }) {
  const items = data.items || [];
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">Demand comparison</p>
        <SimulationBadge simulation={data.provenance === "simulation"} />
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {items.map((item) => (
          <div key={item.ingredient_name} className="rounded-2xl border border-slate-200 bg-white p-3">
            <div className="flex items-baseline justify-between gap-2">
              <p className="font-semibold text-slate-900">{item.ingredient_name}</p>
              <p className="font-mono text-sm font-bold text-slate-900">
                {qty(item.weekly_total)} <span className="text-xs font-medium text-slate-600">{item.unit}</span>
              </p>
            </div>
            <div className="mt-2">
              <Bars
                tone="purple"
                label={`${item.ingredient_name} seven-day demand`}
                items={(item.daily_predictions || []).map((row) => ({
                  label: row.date.slice(5),
                  value: row.quantity,
                  display: `${qty(row.quantity)} ${item.unit}`,
                }))}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function InventoryTable({ data }) {
  const rows = data.items || [];
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">{data.title || "Inventory"}</p>
        {data.simulation && <SimulationBadge simulation />}
      </div>
      <Table
        rows={rows}
        rowKey={(row) => row.ingredient_name}
        columns={[
          { key: "name", label: "Ingredient", render: (row) => row.ingredient_name },
          { key: "stock", label: "Stock", render: (row) => (row.stock == null ? "—" : `${qty(row.stock)} ${row.unit}`) },
          { key: "min", label: "Minimum", render: (row) => `${qty(row.minimum)} ${row.unit}` },
          { key: "status", label: "Status", render: (row) => <Badge tone={statusTone(row.status)}>{row.status.replace("_", " ")}</Badge> },
        ]}
      />
    </div>
  );
}

function StockRiskTable({ data }) {
  const rows = data.items || [];
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">Possible shortages</p>
        <SimulationBadge simulation={data.simulation} />
      </div>
      <Table
        rows={rows}
        rowKey={(row) => row.ingredient_name}
        emptyTitle="No projected shortage"
        columns={[
          { key: "name", label: "Ingredient", render: (row) => row.ingredient_name },
          { key: "stock", label: "Stock", render: (row) => `${qty(row.stock)} ${row.unit}` },
          { key: "demand", label: "7-day demand", render: (row) => `${qty(row.weekly_demand)} ${row.unit}` },
          { key: "shortage", label: "Gap", render: (row) => `${qty(row.shortage)} ${row.unit}` },
          { key: "coverage", label: "Coverage", render: (row) => (row.coverage == null ? "—" : `${qty(row.coverage)}×`) },
          { key: "status", label: "Status", render: (row) => <Badge tone={statusTone(row.status)}>{row.status}</Badge> },
        ]}
      />
    </div>
  );
}

function PurchasingPlan({ data }) {
  const rows = data.items || [];
  const summary = data.summary || {};
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-slate-900">Purchasing plan</p>
          <p className="text-xs text-slate-500">
            {data.forecast_start_date} to {data.delivery_date} · {summary.ingredients_calculated} calculated · {summary.ingredients_skipped} skipped
          </p>
        </div>
        <SimulationBadge simulation={data.simulation} />
      </div>
      <div className="grid gap-2 sm:grid-cols-3">
        <Stat emoji="🛒" tone="purple" label="Need purchase" value={summary.purchase_needed_count ?? 0} unit="ingredients" />
        <Stat emoji="✅" tone="green" label="Calculated" value={summary.ingredients_calculated ?? 0} unit={`of ${summary.ingredients_considered ?? 0}`} />
        <Stat
          emoji="💰"
          tone="orange"
          label="Estimated cost"
          value={summary.estimated_total_cost == null ? "—" : qty(summary.estimated_total_cost)}
          unit={summary.estimated_total_cost == null ? undefined : summary.currency}
        />
      </div>
      <Table
        rows={rows}
        rowKey={(row) => row.ingredient_name}
        emptyTitle="No purchase calculated"
        columns={[
          { key: "name", label: "Ingredient", render: (row) => row.ingredient_name },
          { key: "demand", label: "7-day demand", render: (row) => (row.predicted_demand == null ? "—" : `${qty(row.predicted_demand)} ${row.unit}`) },
          { key: "stock", label: "Usable stock", render: (row) => (row.usable_stock == null ? "—" : `${qty(row.usable_stock)} ${row.unit}`) },
          { key: "safety", label: "Safety", render: (row) => (row.safety_stock == null ? "—" : `${qty(row.safety_stock)} ${row.unit}`) },
          {
            key: "buy",
            label: "Buy",
            render: (row) => (
              <span className={row.purchase_needed ? "font-bold text-slate-950" : "text-slate-400"}>
                {row.recommended_quantity == null ? "—" : `${qty(row.recommended_quantity)} ${row.unit}`}
              </span>
            ),
          },
          { key: "delivery", label: "Delivery", render: (row) => row.delivery_date || "—" },
          { key: "cost", label: "Cost", render: (row) => (row.estimated_cost == null ? "—" : `${qty(row.estimated_cost)} ${summary.currency || "MAD"}`) },
        ]}
      />
      <p className="text-xs text-slate-500">{summary.quantities_note || "Quantities stay in each ingredient's own unit and are not summed together."}</p>
    </div>
  );
}

function PurchasingRecommendation({ data }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">{data.ingredient_name}</p>
        <SimulationBadge simulation={data.simulation} />
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <Stat emoji="📈" tone="orange" label="Predicted demand" value={qty(data.predicted_demand)} unit={data.unit} />
        <Stat emoji="📦" tone="blue" label="Usable stock" value={qty(data.usable_stock)} unit={data.unit} />
        <Stat featured emoji="🛒" label="Recommended quantity" value={qty(data.recommended_quantity)} unit={data.unit} />
        <Stat emoji="➕" tone="purple" label="Safety stock" value={qty(data.safety_stock ?? 0)} unit={data.unit} />
        <Stat emoji="📅" tone="orange" label="Delivery" value={data.delivery_date || "—"} />
        <Stat emoji="💰" tone="green" label="Estimated cost" value={data.estimated_cost == null ? "—" : qty(data.estimated_cost)} unit={data.estimated_cost == null ? undefined : "MAD"} />
      </div>
      {data.explanation && <p className="text-sm text-slate-700">{data.explanation}</p>}
    </div>
  );
}

function ExpiringLots({ data }) {
  const rows = data.items || [];
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">Expiration within {data.within_days} days</p>
        {data.simulation && <SimulationBadge simulation />}
      </div>
      <Table
        rows={rows}
        rowKey={(row) => `${row.lot_id || row.ingredient_name}-${row.official_expiration}`}
        emptyTitle="No lot expires in this window"
        columns={[
          { key: "name", label: "Ingredient", render: (row) => row.ingredient_name || "—" },
          { key: "qty", label: "Quantity", render: (row) => `${qty(row.quantity)} ${row.unit || ""}` },
          { key: "exp", label: "Official expiration", render: (row) => row.official_expiration },
          { key: "status", label: "Status", render: (row) => <Badge tone={statusTone(row.status)}>{row.status}</Badge> },
          { key: "days", label: "Days", render: (row) => row.days_left },
        ]}
      />
    </div>
  );
}

function SalesTrend({ data }) {
  const points = data.points || [];
  return (
    <div className="space-y-2">
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">Sales trend</p>
        <p className="font-mono text-sm font-bold text-slate-900">{qty(data.total)} {data.currency}</p>
      </div>
      <Bars
        tone="green"
        label="Sales by day"
        items={points.map((point) => ({
          label: point.date.slice(5),
          value: point.total,
          display: `${qty(point.total)} ${data.currency}`,
        }))}
      />
    </div>
  );
}

function PopularDishes({ data }) {
  const rows = data.items || [];
  return (
    <Table
      rows={rows}
      rowKey={(row) => row.dish_name}
      emptyTitle="No recorded sale lines"
      columns={[
        { key: "dish", label: "Dish", render: (row) => row.dish_name },
        { key: "qty", label: "Quantity sold", render: (row) => qty(row.quantity_sold) },
        { key: "revenue", label: "Revenue", render: (row) => `${qty(row.revenue)} MAD` },
      ]}
    />
  );
}

function ConsumptionSummary({ data }) {
  const rows = data.items || [];
  return (
    <Table
      rows={rows}
      rowKey={(row) => `${row.ingredient_name}-${row.unit}`}
      emptyTitle="No consumption records"
      columns={[
        { key: "name", label: "Ingredient", render: (row) => row.ingredient_name },
        { key: "real", label: "Real", render: (row) => `${qty(row.real_quantity)} ${row.unit}` },
        { key: "theoretical", label: "Theoretical", render: (row) => `${qty(row.theoretical_quantity)} ${row.unit}` },
        { key: "records", label: "Records", render: (row) => row.records },
      ]}
    />
  );
}

function Recipes({ data }) {
  const rows = data.items || [];
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {rows.map((recipe) => (
        <div key={recipe.dish_name} className="rounded-2xl border border-slate-200 bg-white p-3">
          <p className="font-semibold text-slate-900">{recipe.dish_name}</p>
          <p className="text-xs text-slate-500">{recipe.recipe_name}</p>
          <ul className="mt-2 space-y-1 text-sm text-slate-700">
            {recipe.ingredients.map((ingredient) => (
              <li key={ingredient.ingredient_name} className="flex justify-between gap-2">
                <span>{ingredient.ingredient_name}</span>
                <span className="font-mono text-slate-900">{qty(ingredient.quantity)} {ingredient.unit}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

function KpiSummary({ data }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {(data.items || []).map((item) => (
        <Stat key={item.label} emoji="📊" tone="blue" label={item.label} value={item.value} unit={item.unit} />
      ))}
      {data.note && <p className="text-xs text-slate-500 sm:col-span-2">{data.note}</p>}
    </div>
  );
}

const REGISTRY = {
  demand_forecast: ({ data }) => <DemandForecastCard forecast={data} showBadge />,
  demand_comparison: DemandComparison,
  inventory_table: InventoryTable,
  stock_risk: StockRiskTable,
  purchasing_recommendation: PurchasingRecommendation,
  purchasing_plan: PurchasingPlan,
  expiring_lots: ExpiringLots,
  sales_trend: SalesTrend,
  popular_dishes: PopularDishes,
  consumption_summary: ConsumptionSummary,
  recipes: Recipes,
  kpi_summary: KpiSummary,
};

export default function AssistantComponent({ component }) {
  if (!component || typeof component !== "object") return null;
  const Renderer = REGISTRY[component.type];
  if (!Renderer || !component.data || typeof component.data !== "object") return null;
  try {
    return (
      <div className="rounded-2xl bg-white/70 p-2">
        <Renderer data={component.data} />
      </div>
    );
  } catch {
    return null;
  }
}
