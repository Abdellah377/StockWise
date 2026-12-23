import React from "react";
import { Badge, Bars } from "../ui.jsx";
import { qty } from "../../services/stockwise.js";

function normalize(forecast) {
  const daily = (forecast?.daily_predictions || []).map((row) => ({
    date: row.date,
    quantity: Number(row.quantity) || 0,
  }));
  return {
    name: forecast?.ingredient_name || forecast?.product_name || "Ingredient",
    unit: forecast?.unit || "",
    start: forecast?.forecast_start_date || "",
    weeklyTotal: Number(forecast?.weekly_total) || 0,
    daily,
    model: forecast?.model_version || "lstm-demand-v6-multi-core",
    provenance: forecast?.provenance || forecast?.data_provenance?.source || "operational",
  };
}

export default function DemandForecastCard({ forecast, showBadge = true, className = "" }) {
  const data = normalize(forecast);
  const simulation = data.provenance === "simulation";
  const end = data.daily.length > 0 ? data.daily[data.daily.length - 1].date : data.start;
  const highest = data.daily.reduce(
    (best, row) => (row.quantity > best.quantity ? row : best),
    { date: "", quantity: 0 }
  );

  return (
    <div className={`rounded-2xl border border-violet-100 bg-white p-4 ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Ingredient</p>
          <p className="text-lg font-bold text-slate-950">{data.name}</p>
          <p className="text-xs text-slate-500">{data.start} to {end}</p>
        </div>
        {showBadge && (
          <Badge tone={simulation ? "warning" : "ai"}>{simulation ? "Simulation data" : "Operational data"}</Badge>
        )}
      </div>
      <div className="mt-3 rounded-2xl bg-gradient-to-br from-violet-600 via-fuchsia-600 to-emerald-600 px-5 py-4 text-white shadow-lg shadow-violet-600/20">
        <div className="text-xs font-semibold uppercase tracking-wide text-violet-100">Weekly predicted demand</div>
        <div className="mt-1 font-mono text-3xl font-bold tracking-tight">
          {qty(data.weeklyTotal)} <span className="text-lg font-semibold">{data.unit}</span>
        </div>
        <p className="mt-1 text-xs text-violet-100">
          {data.model} · start {data.start}
        </p>
      </div>
      <div className="mt-4">
        <Bars
          tone="purple"
          label="Seven-day demand forecast"
          items={data.daily.map((row) => ({
            label: row.date.slice(5),
            value: row.quantity,
            display: `${qty(row.quantity)} ${data.unit}`,
          }))}
        />
      </div>
      {highest.date && (
        <p className="mt-3 text-xs text-slate-600">
          Highest day: <span className="font-semibold text-slate-900">{highest.date}</span> · {qty(highest.quantity)} {data.unit}
        </p>
      )}
    </div>
  );
}
