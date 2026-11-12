import React from "react";
import { Clock, ShieldCheck, Activity } from "lucide-react";

export default function HorizonPerformanceChart({ horizons = [] }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-base font-bold text-slate-900">
            Forecast Horizon Analysis
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Model error decay and variance explained across evaluation horizons (3, 7, 14 days)
          </p>
        </div>
        <div className="flex items-center gap-1.5 text-xs text-slate-500 font-medium bg-slate-50 px-2.5 py-1 rounded-lg border border-slate-100">
          <Clock className="w-3.5 h-3.5 text-slate-400" />
          <span>7-Day Standard Par</span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
        {horizons.map((h) => {
          const isBaseline = h.horizonDays === 7;
          return (
            <div
              key={h.horizonDays}
              className={`p-4 rounded-xl border transition-all ${
                isBaseline
                  ? "bg-emerald-50/40 border-emerald-200 ring-1 ring-emerald-500/20"
                  : "bg-slate-50/60 border-slate-100"
              }`}
            >
              <div className="flex items-center justify-between mb-3">
                <span className="font-bold text-sm text-slate-900">{h.label}</span>
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    h.reliability === "High"
                      ? "bg-blue-100 text-blue-700"
                      : h.reliability === "Optimal"
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {h.reliability} ({h.reliabilityScore}%)
                </span>
              </div>

              <div className="space-y-2.5 text-xs">
                <div className="flex justify-between items-center">
                  <span className="text-slate-400">Mean Absolute Error (MAE):</span>
                  <span className="font-mono font-bold text-slate-900">{h.mae} kg</span>
                </div>
                <div className="w-full h-1.5 bg-slate-200/70 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-emerald-600 rounded-full"
                    style={{ width: `${Math.max(15, 100 - (h.mae / 2.5) * 100)}%` }}
                  />
                </div>

                <div className="flex justify-between items-center pt-1">
                  <span className="text-slate-400">Root Mean Sq (RMSE):</span>
                  <span className="font-mono font-bold text-slate-800">{h.rmse} kg</span>
                </div>

                <div className="flex justify-between items-center">
                  <span className="text-slate-400">R² Score (Goodness of Fit):</span>
                  <span className="font-mono font-bold text-emerald-700">
                    {(h.r2Score * 100).toFixed(1)}%
                  </span>
                </div>

                <div className="flex justify-between items-center">
                  <span className="text-slate-400">Mean Abs % Error (MAPE):</span>
                  <span className="font-mono text-slate-600">{h.mape}</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
