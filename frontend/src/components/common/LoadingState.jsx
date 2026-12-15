import React from "react";

export function SkeletonMetricCard() {
  return (
    <div className="flex animate-pulse items-center justify-between rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-[var(--shadow-card)]">
      <div className="flex items-center gap-4">
        <div className="h-12 w-12 rounded-2xl bg-slate-100" />
        <div className="space-y-2">
          <div className="h-3 w-24 rounded bg-slate-100" />
          <div className="h-6 w-32 rounded bg-slate-200" />
        </div>
      </div>
      <div className="h-4 w-16 rounded bg-slate-100" />
    </div>
  );
}

export function SkeletonChart() {
  return (
    <div className="animate-pulse space-y-4 rounded-2xl border border-slate-200/80 bg-white/90 p-6 shadow-[var(--shadow-card)]">
      <div className="flex items-center justify-between">
        <div className="space-y-1.5">
          <div className="h-4 w-44 rounded bg-slate-200" />
          <div className="h-3 w-64 rounded bg-slate-100" />
        </div>
        <div className="h-4 w-32 rounded bg-slate-100" />
      </div>
      <div className="h-56 rounded-xl bg-slate-50" />
    </div>
  );
}

export function SkeletonTable({ rows = 5 }) {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-[var(--shadow-card)]">
      <div className="h-12 border-b border-slate-100 bg-slate-50" />
      <div className="divide-y divide-slate-100">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="flex h-14 items-center justify-between px-6">
            <div className="h-4 w-40 rounded bg-slate-100" />
            <div className="h-4 w-20 rounded bg-slate-100" />
            <div className="hidden h-4 w-28 rounded bg-slate-100 sm:block" />
            <div className="hidden h-4 w-16 rounded bg-slate-100 md:block" />
          </div>
        ))}
      </div>
    </div>
  );
}
