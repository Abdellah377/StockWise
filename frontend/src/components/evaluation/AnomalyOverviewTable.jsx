import React from "react";
import { AlertTriangle, CheckCircle, Info } from "lucide-react";

export default function AnomalyOverviewTable({ anomalies = [] }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-bold text-slate-900">
              Anomaly Detection Overview
            </h3>
            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-orange-100 text-orange-800">
              {anomalies.length} Flagged Events
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Statistical deviations identified when actual consumption exceeded $\pm 2.5\sigma$ confidence interval
          </p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-slate-400 font-semibold uppercase tracking-wider text-[10px] border-b border-slate-100">
            <tr>
              <th className="py-3 px-4">Ingredient</th>
              <th className="py-3 px-4">Date</th>
              <th className="py-3 px-4">Actual vs Expected</th>
              <th className="py-3 px-4">Deviation</th>
              <th className="py-3 px-4">Severity</th>
              <th className="py-3 px-4">Status</th>
              <th className="py-3 px-4">Root Cause / Explanation</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {anomalies.map((anom) => {
              const isHigh = anom.severity === "HIGH";
              return (
                <tr key={anom.id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="py-3.5 px-4 font-bold text-slate-900">
                    <div>{anom.ingredient}</div>
                    <span className="text-[10px] text-slate-400 font-normal">{anom.category}</span>
                  </td>
                  <td className="py-3.5 px-4 text-slate-600 font-medium whitespace-nowrap">
                    {anom.detectionDate}
                  </td>
                  <td className="py-3.5 px-4 font-mono font-semibold text-slate-800">
                    <span>{anom.actualConsumption}</span>
                    <span className="text-slate-400 font-normal"> / {anom.expectedConsumption} {anom.unit}</span>
                  </td>
                  <td className="py-3.5 px-4 font-mono font-bold">
                    <span className={anom.deviationPercent.startsWith("+") ? "text-rose-600" : "text-amber-600"}>
                      {anom.deviationPercent} ({anom.deviationKg})
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold ${
                        isHigh ? "bg-rose-50 text-rose-700 border border-rose-200" : "bg-amber-50 text-amber-700 border border-amber-200"
                      }`}
                    >
                      {anom.severity}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 whitespace-nowrap">
                    <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium bg-slate-100 text-slate-700">
                      {anom.status.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-slate-600 max-w-xs leading-snug">
                    {anom.explanation}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
