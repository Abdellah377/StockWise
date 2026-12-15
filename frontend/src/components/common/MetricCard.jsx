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
    <div className={`flex items-center justify-between gap-4 rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-[var(--shadow-card)] transition-shadow duration-200 hover:shadow-md ${className}`}>
      <div className="flex min-w-0 items-center gap-4">
        {Icon && (
          <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl ring-1 ring-black/5 ${iconBgColor}`}>
            <Icon className={`h-6 w-6 ${iconColor}`} aria-hidden="true" />
          </div>
        )}

        <div className="min-w-0">
          <div className="mb-1 text-xs font-semibold text-slate-600">{label}</div>
          <div className="flex flex-wrap items-baseline gap-1.5">
            <span className="font-mono text-2xl font-bold tracking-tight text-slate-950 tabular-nums">
              {value}
            </span>
            {unit && (
              <span className="text-sm font-medium text-slate-600">
                {unit}
              </span>
            )}
            {subvalue && (
              <span className="ml-1 text-xs font-medium text-slate-500">
                {subvalue}
              </span>
            )}
          </div>
        </div>
      </div>

      {trendText && (
        <div className="shrink-0 text-right">
          <div className={`inline-flex items-center gap-1 text-xs font-semibold ${
            trendPositive ? "text-emerald-700" : "text-rose-700"
          }`}>
            <span aria-hidden="true">{trendPositive ? "↗" : "↘"}</span>
            <span>{trendText}</span>
          </div>
          <div className="text-[11px] text-slate-500">vs. last period</div>
        </div>
      )}
    </div>
  );
}
