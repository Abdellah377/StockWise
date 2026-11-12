import React from "react";

export default function MetricCard({
  label,
  value,
  subvalue,
  unit,
  trend,
  trendPositive,
  trendText,
  icon: Icon,
  iconBgColor = "bg-slate-50",
  iconColor = "text-slate-600",
  className = ""
}) {
  return (
    <div className={`bg-white rounded-2xl border border-slate-100 p-5 shadow-2xs hover:shadow-xs transition-shadow flex items-center justify-between gap-4 ${className}`}>
      <div className="flex items-center gap-4">
        {Icon && (
          <div className={`w-12 h-12 rounded-2xl ${iconBgColor} flex items-center justify-center shrink-0`}>
            <Icon className={`w-6 h-6 ${iconColor}`} />
          </div>
        )}

        <div>
          <div className="text-xs font-medium text-slate-500 mb-1">{label}</div>
          <div className="flex items-baseline gap-1.5">
            <span className="text-2xl font-bold tracking-tight text-slate-900 font-mono tabular-nums">
              {value}
            </span>
            {unit && (
              <span className="text-sm font-medium text-slate-500">
                {unit}
              </span>
            )}
            {subvalue && (
              <span className="text-xs text-slate-400 font-medium ml-1">
                {subvalue}
              </span>
            )}
          </div>
        </div>
      </div>

      {trendText && (
        <div className="text-right shrink-0">
          <div className={`inline-flex items-center gap-1 text-xs font-semibold ${
            trendPositive ? "text-emerald-600" : "text-rose-600"
          }`}>
            <span>{trendPositive ? "↗" : "↘"}</span>
            <span>{trendText}</span>
          </div>
          <div className="text-[11px] text-slate-400">vs. last period</div>
        </div>
      )}
    </div>
  );
}
