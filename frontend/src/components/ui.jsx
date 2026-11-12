import React from "react";

export function Page({ emoji, title, description, action, children }) {
  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          {emoji && (
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white text-2xl shadow-sm ring-1 ring-slate-100" aria-hidden="true">
              {emoji}
            </div>
          )}
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">{title}</h1>
            {description && <p className="mt-1 max-w-3xl text-sm leading-relaxed text-slate-500">{description}</p>}
          </div>
        </div>
        {action}
      </div>
      {children}
    </div>
  );
}

const cardAccents = {
  green: "border-t-emerald-500",
  orange: "border-t-orange-400",
  red: "border-t-rose-500",
  blue: "border-t-sky-500",
  purple: "border-t-violet-500",
};

export function Card({ title, emoji, tone, children, className = "" }) {
  return (
    <section className={`rounded-2xl border border-slate-100 bg-white p-5 shadow-sm ${tone ? `border-t-4 ${cardAccents[tone] || ""}` : ""} ${className}`}>
      {title && (
        <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-900">
          {emoji && <span aria-hidden="true">{emoji}</span>}
          {title}
        </h2>
      )}
      {children}
    </section>
  );
}

const statTones = {
  green: "bg-emerald-50",
  orange: "bg-orange-50",
  red: "bg-rose-50",
  blue: "bg-sky-50",
  purple: "bg-violet-50",
};

export function Stat({ label, value, unit, hint, emoji, tone = "green" }) {
  return (
    <div className="flex items-center gap-4 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm">
      <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-xl ${statTones[tone] || statTones.green}`} aria-hidden="true">
        {emoji}
      </div>
      <div className="min-w-0">
        <div className="text-xs font-medium text-slate-500">{label}</div>
        <div className="flex items-baseline gap-1.5">
          <span className="font-mono text-2xl font-bold tracking-tight text-slate-900 tabular-nums">{value}</span>
          {unit && <span className="text-sm font-medium text-slate-500">{unit}</span>}
        </div>
        {hint && <div className="mt-0.5 text-xs text-slate-400">{hint}</div>}
      </div>
    </div>
  );
}

const barTones = {
  green: "bg-emerald-500",
  orange: "bg-orange-400",
  red: "bg-rose-500",
  blue: "bg-sky-500",
  purple: "bg-violet-500",
};

export function Bars({ items, tone = "blue", label = "Chart" }) {
  const max = Math.max(...items.map((item) => Number(item.value) || 0), 0.001);
  return (
    <div className="space-y-2.5" role="img" aria-label={label}>
      {items.map((item) => (
        <div key={item.label} className="grid grid-cols-[5.75rem_1fr_auto] items-center gap-2 text-xs">
          <span className="truncate text-slate-500">{item.label}</span>
          <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
            <div className={`h-full rounded-full ${barTones[tone] || barTones.blue}`} style={{ width: `${Math.max(4, (Number(item.value) / max) * 100)}%` }} />
          </div>
          <span className="font-mono text-slate-700">{item.display ?? item.value}</span>
        </div>
      ))}
    </div>
  );
}

const bannerTones = {
  info: "border-sky-100 bg-sky-50 text-sky-950",
  warning: "border-orange-200 bg-orange-50 text-orange-950",
  demo: "border-violet-200 bg-violet-50 text-violet-950",
  error: "border-rose-100 bg-rose-50 text-rose-900",
  ok: "border-emerald-100 bg-emerald-50 text-emerald-950",
};

export function Banner({ tone = "info", title, children }) {
  return (
    <div className={`rounded-xl border px-4 py-3 text-sm ${bannerTones[tone] || bannerTones.info}`}>
      {title && <div className="font-semibold">{title}</div>}
      {children && <div className={title ? "mt-1" : ""}>{children}</div>}
    </div>
  );
}

const badgeTones = {
  ok: "bg-emerald-100 text-emerald-800",
  warning: "bg-orange-100 text-orange-800",
  danger: "bg-rose-100 text-rose-800",
  info: "bg-sky-100 text-sky-800",
  ai: "bg-violet-100 text-violet-800",
  neutral: "bg-slate-100 text-slate-700",
};

export function Badge({ tone = "neutral", children }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold ${badgeTones[tone] || badgeTones.neutral}`}>
      {children}
    </span>
  );
}

export function EmptyState({ emoji = "✨", title, message }) {
  return (
    <div className="rounded-2xl border border-dashed border-slate-200 bg-white px-6 py-10 text-center" role="status">
      <div className="text-2xl" aria-hidden="true">{emoji}</div>
      <div className="mt-2 font-semibold text-slate-800">{title}</div>
      {message && <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">{message}</p>}
    </div>
  );
}

export function Field({ label, children }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</span>
      {children}
    </label>
  );
}

const controlClass =
  "w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 outline-none transition focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20";

export function TextInput(props) {
  return <input className={controlClass} {...props} />;
}

export function Select(props) {
  return <select className={controlClass} {...props} />;
}

export function Button({ variant = "primary", className = "", ...props }) {
  const styles = {
    primary: "bg-emerald-600 text-white shadow-sm shadow-emerald-600/20 hover:bg-emerald-700",
    secondary: "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50",
    danger: "bg-rose-600 text-white hover:bg-rose-700",
    ai: "bg-violet-600 text-white shadow-sm shadow-violet-600/20 hover:bg-violet-700",
  };
  return (
    <button
      className={`inline-flex items-center justify-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 disabled:cursor-not-allowed disabled:opacity-50 ${styles[variant] || styles.primary} ${className}`}
      {...props}
    />
  );
}

export function Table({ columns, rows, rowKey, emptyTitle, emptyMessage, emptyEmoji }) {
  if (!rows || rows.length === 0) {
    return <EmptyState emoji={emptyEmoji} title={emptyTitle || "No records"} message={emptyMessage} />;
  }
  return (
    <div className="max-h-[32rem] overflow-auto rounded-2xl border border-slate-100 bg-white shadow-sm">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            {columns.map((column) => (
              <th key={column.key} className="sticky top-0 z-10 bg-slate-50 px-4 py-3 font-semibold">
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={rowKey ? rowKey(row) : row.id ?? index} className="border-t border-slate-100 odd:bg-white even:bg-slate-50/40 hover:bg-emerald-50/40">
              {columns.map((column) => (
                <td key={column.key} className="px-4 py-3 align-top text-slate-700">
                  {column.render ? column.render(row) : row[column.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
