import React, { useState } from "react";
import { useApp } from "../../context/AppContext.jsx";
import { X, PieChart, TrendingDown, Layers } from "lucide-react";

export default function TopSpendersWidget({ spenders = [], categories = [] }) {
  const { formatMoney } = useApp();
  const [reportModalOpen, setReportModalOpen] = useState(false);

  return (
    <>
      <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs flex flex-col justify-between">
        <div>
          <h3 className="text-base font-bold text-slate-900 mb-6">Top Spenders (MTD)</h3>

          <div className="space-y-5">
            {spenders.map((item) => (
              <div key={item.id} className="group">
                <div className="flex items-center justify-between mb-1.5">
                  <div className="flex items-center gap-3">
                    <span className="text-xl shrink-0" role="img" aria-label={item.name}>
                      {item.emoji}
                    </span>
                    <div>
                      <div className="text-sm font-semibold text-slate-800">
                        {item.name}
                      </div>
                      <div className="text-xs text-slate-400">
                        {item.category}
                      </div>
                    </div>
                  </div>

                  <div className="text-right">
                    <div className="text-sm font-bold text-slate-900 font-mono tabular-nums">
                      {formatMoney(item.spent)}
                    </div>
                    <div className="text-xs text-slate-400 font-medium">
                      {item.percentage}% of total
                    </div>
                  </div>
                </div>

                {/* Green Progress Bar matching screenshot */}
                <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-emerald-600 rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, item.percentage * 2.8)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* View Detailed Report Button */}
        <div className="pt-6 mt-4 border-t border-slate-50">
          <button
            onClick={() => setReportModalOpen(true)}
            className="w-full py-2.5 px-4 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:text-slate-900 hover:bg-slate-50 hover:border-slate-300 transition-colors shadow-2xs"
          >
            View Detailed Report
          </button>
        </div>
      </div>

      {/* Detailed Financial Report Modal */}
      {reportModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-2xl border border-slate-100 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100 mb-5">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-lg bg-emerald-50 text-emerald-700 flex items-center justify-center">
                  <PieChart className="w-5 h-5" />
                </div>
                <div>
                  <h4 className="font-bold text-slate-900 text-base">Cost Category Breakdown (MTD)</h4>
                  <p className="text-xs text-slate-400">Aggregated restaurant purchase audit</p>
                </div>
              </div>
              <button
                onClick={() => setReportModalOpen(false)}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4 mb-6">
              {categories.map((cat) => (
                <div key={cat.category} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-800 flex items-center gap-2">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0"
                        style={{ backgroundColor: cat.color }}
                      />
                      {cat.category}
                    </span>
                    <span className="font-mono font-bold text-slate-900">
                      {formatMoney(cat.spent)} ({cat.percentage}%)
                    </span>
                  </div>
                  <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all"
                      style={{
                        width: `${cat.percentage}%`,
                        backgroundColor: cat.color
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>

            <div className="bg-slate-50 rounded-xl p-3.5 border border-slate-100 flex items-center justify-between text-xs text-slate-600">
              <div className="flex items-center gap-2">
                <TrendingDown className="w-4 h-4 text-emerald-600 shrink-0" />
                <span>Waste prevention avoided ~3,450 MAD in spoilage this month.</span>
              </div>
              <span className="font-bold text-emerald-700">+7.6% Margin</span>
            </div>

            <div className="mt-5 flex justify-end">
              <button
                onClick={() => setReportModalOpen(false)}
                className="px-4 py-2 bg-slate-900 text-white rounded-lg text-xs font-semibold hover:bg-slate-800 transition-colors"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
