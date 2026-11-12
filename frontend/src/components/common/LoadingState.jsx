import React from "react";

export function SkeletonMetricCard() {
  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-2xs animate-pulse flex items-center justify-between">
      <div className="flex items-center gap-4">
        <div className="w-12 h-12 rounded-2xl bg-slate-100" />
        <div className="space-y-2">
          <div className="h-3 w-24 bg-slate-100 rounded" />
          <div className="h-6 w-32 bg-slate-200 rounded" />
        </div>
      </div>
      <div className="h-4 w-16 bg-slate-100 rounded" />
    </div>
  );
}

export function SkeletonChart() {
  return (
    <div className="bg-white rounded-2xl border border-slate-100 p-6 shadow-2xs animate-pulse space-y-4">
      <div className="flex justify-between items-center">
        <div className="space-y-1.5">
          <div className="h-4 w-44 bg-slate-200 rounded" />
          <div className="h-3 w-64 bg-slate-100 rounded" />
        </div>
        <div className="h-4 w-32 bg-slate-100 rounded" />
      </div>
      <div className="h-56 bg-slate-50 rounded-xl" />
    </div>
  );
}

export function SkeletonTable({ rows = 5 }) {
  return (
    <div className="bg-white rounded-2xl border border-slate-100 overflow-hidden shadow-2xs animate-pulse">
      <div className="h-12 bg-slate-50 border-b border-slate-100" />
      <div className="divide-y divide-slate-100">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="h-14 px-6 flex items-center justify-between">
            <div className="h-4 w-40 bg-slate-100 rounded" />
            <div className="h-4 w-20 bg-slate-100 rounded" />
            <div className="h-4 w-28 bg-slate-100 rounded" />
            <div className="h-4 w-16 bg-slate-100 rounded" />
          </div>
        ))}
      </div>
    </div>
  );
}
