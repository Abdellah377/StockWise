import React from "react";
import { BarChart3, AlertCircle } from "lucide-react";

export default function ErrorAnalysisWidget({
  ingredientErrors = [],
  residualDistribution = []
}) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Left: Performance across Key Ingredients */}
      <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Ingredient Prediction Error
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              MAE and RMSE comparison across high-value restaurant proteins & dairy
            </p>
          </div>
        </div>

        <div className="space-y-4">
          {ingredientErrors.map((ing) => (
            <div key={ing.ingredientId} className="space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold text-slate-800">{ing.name}</span>
                  <span className="text-slate-400 ml-2">({ing.category})</span>
                </div>
                <div className="flex items-center gap-3 font-mono">
                  <span className="text-slate-500">
                    MAE: <strong className="text-slate-900">{ing.mae} kg</strong>
                  </span>
                  <span className="text-slate-500">
                    RMSE: <strong className="text-slate-900">{ing.rmse} kg</strong>
                  </span>
                  <span className="text-emerald-700 font-bold">
                    R² {(ing.r2Score * 100).toFixed(0)}%
                  </span>
                </div>
              </div>

              {/* Visual Accuracy Bar */}
              <div className="w-full h-1.5 bg-slate-100 rounded-full overflow-hidden flex">
                <div
                  className="h-full bg-emerald-600 rounded-full"
                  style={{ width: `${Math.min(100, ing.r2Score * 100)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Right: Residual Error Distribution Histogram */}
      <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              Residual Error Distribution
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Frequency distribution of prediction residuals (Actual - Predicted)
            </p>
          </div>
          <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-50 text-emerald-800">
            Centered Mean: 0.08 kg
          </span>
        </div>

        <div className="pt-2">
          {/* Histogram Bars */}
          <div className="h-44 flex items-end justify-between gap-3 border-b border-slate-200 pb-2">
            {residualDistribution.map((item) => {
              const heightPct = (item.percentage / 35) * 100;
              const isCenter = item.bin.includes("0 to +1") || item.bin.includes("-1 to 0");

              return (
                <div
                  key={item.bin}
                  className="flex-1 flex flex-col items-center gap-1 group relative h-full justify-end"
                >
                  <span className="text-[10px] font-mono text-slate-400 opacity-0 group-hover:opacity-100 transition-opacity">
                    {item.percentage}%
                  </span>
                  <div
                    className={`w-full rounded-t-md transition-all duration-300 ${
                      isCenter ? "bg-emerald-600 group-hover:bg-emerald-700" : "bg-slate-300 group-hover:bg-slate-400"
                    }`}
                    style={{ height: `${heightPct}%` }}
                  />
                  <span className="text-[10px] text-slate-500 font-mono text-center truncate w-full mt-1">
                    {item.bin}
                  </span>
                </div>
              );
            })}
          </div>

          <div className="flex justify-between items-center text-[11px] text-slate-400 mt-2 px-1">
            <span>← Under-prediction</span>
            <span className="font-semibold text-emerald-700">Balanced Zero-Center (Gaussian)</span>
            <span>Over-prediction →</span>
          </div>
        </div>
      </div>
    </div>
  );
}
