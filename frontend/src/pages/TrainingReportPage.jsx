import React from "react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import { Banner, Card, Page, Stat } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { predictionsApi, qty } from "../services/stockwise.js";

function percent(value) {
  if (value == null) return "—";
  return `${(Number(value) * 100).toFixed(1)}%`;
}

export default function TrainingReportPage() {
  const report = useApi(() => predictionsApi.trainingReport(), []);
  if (report.loading) return <Page emoji="📑" title="Training report" description="Loading the saved training figures." />;
  if (report.error) return <ErrorMessage message={report.error} onRetry={report.reload} />;
  const data = report.data || {};
  const lstm = data.lstm || {};
  const shelf = data.shelf_life || {};

  return (
    <Page emoji="📑" title="Training report" description="These numbers were saved when the models were trained. They are not live scores and they are not calculated from the restaurant database.">
      <Banner tone="demo" title="Not a live result">{data.label}</Banner>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat emoji="📈" tone="purple" label="Demand test R²" value={percent(lstm.test_median_r2)} />
        <Stat emoji="📉" tone="blue" label="Demand test WAPE" value={percent(lstm.test_median_wape)} />
        <Stat emoji="🧠" tone="purple" label="Perishable MAE" value={qty(shelf.perishable_test_mae_days)} unit="days" />
        <Stat emoji="🧊" tone="blue" label="Long-life MAE" value={qty(shelf.long_life_test_mae_days)} unit="days" />
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Card emoji="📈" title={`Demand model ${lstm.model_version || ""}`} tone="purple">
          <dl className="divide-y divide-slate-100 text-sm">
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Selected model</dt><dd className="font-semibold text-slate-950">{lstm.selected_model || "—"}</dd></div>
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Test median R²</dt><dd className="font-mono">{percent(lstm.test_median_r2)}</dd></div>
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Test median WAPE</dt><dd className="font-mono">{percent(lstm.test_median_wape)}</dd></div>
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Ingredients</dt><dd className="font-mono">{lstm.ingredients ?? "—"}</dd></div>
          </dl>
          <p className="mt-3 text-xs leading-relaxed text-slate-500">{lstm.evaluation_note}</p>
        </Card>
        <Card emoji="🧠" title={`Quality model ${shelf.model_version || ""}`} tone="blue">
          <dl className="divide-y divide-slate-100 text-sm">
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Perishable test MAE</dt><dd className="font-mono">{qty(shelf.perishable_test_mae_days)} days</dd></div>
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Perishable test R²</dt><dd className="font-mono">{percent(shelf.perishable_test_r2)}</dd></div>
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Long-life test MAE</dt><dd className="font-mono">{qty(shelf.long_life_test_mae_days)} days</dd></div>
            <div className="flex justify-between gap-4 py-2"><dt className="text-slate-600">Long-life test R²</dt><dd className="font-mono">{percent(shelf.long_life_test_r2)}</dd></div>
          </dl>
          <p className="mt-3 text-xs leading-relaxed text-slate-500">{shelf.note}</p>
        </Card>
      </div>
    </Page>
  );
}
