import React from "react";

export function Page({ emoji, title, description, action, children }) {
  return (
    <div className="sw-rise mx-auto max-w-7xl space-y-6">
      <div className="relative overflow-hidden rounded-3xl border border-white/80 bg-white/75 px-5 py-5 shadow-[var(--shadow-card)] backdrop-blur-md">
        <div className="pointer-events-none absolute -right-10 -top-12 h-36 w-36 rounded-full bg-emerald-300/40 blur-2xl" />
        <div className="pointer-events-none absolute -bottom-10 left-16 h-24 w-40 rounded-full bg-orange-200/50 blur-2xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            {emoji && (
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-600 text-2xl text-white shadow-md shadow-emerald-600/25" aria-hidden="true">
                {emoji}
              </div>
            )}
            <div>
              <h1 className="text-2xl font-extrabold tracking-tight text-slate-950">{title}</h1>
              {description && <p className="mt-1 max-w-3xl text-sm leading-relaxed text-slate-600">{description}</p>}
            </div>
          </div>
          {action}
        </div>
      </div>
      {children}
    </div>
  );
}

const cardAccents = {
  green: "from-emerald-400 to-teal-500",
  orange: "from-orange-400 to-amber-500",
  red: "from-rose-400 to-rose-600",
  blue: "from-sky-400 to-blue-500",
  purple: "from-violet-400 to-fuchsia-500",
};

export function Card({ title, emoji, tone, children, className = "" }) {
  return (
    <section className={`relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-[var(--shadow-card)] ${className}`}>
      {tone && <div className={`absolute inset-x-0 top-0 h-1 bg-gradient-to-r ${cardAccents[tone] || cardAccents.green}`} />}
      {title && (
        <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-950">
          {emoji && <span aria-hidden="true">{emoji}</span>}
          {title}
        </h2>
      )}
      {children}
    </section>
  );
}

const statTones = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  orange: "bg-orange-50 text-orange-700 ring-orange-100",
  red: "bg-rose-50 text-rose-700 ring-rose-100",
  blue: "bg-sky-50 text-sky-700 ring-sky-100",
  purple: "bg-violet-50 text-violet-700 ring-violet-100",
};

export function Stat({ label, value, unit, hint, emoji, tone = "green", featured = false }) {
  return (
    <div className={`flex items-center gap-4 rounded-2xl border p-5 shadow-[var(--shadow-card)] ${featured ? "border-transparent bg-gradient-to-br from-emerald-600 to-teal-700 text-white" : "border-slate-200/80 bg-white/90"}`}>
      <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-xl ring-1 ${featured ? "bg-white/15 text-white ring-white/20" : statTones[tone] || statTones.green}`} aria-hidden="true">
        {emoji}
      </div>
      <div className="min-w-0">
        <div className={`text-xs font-semibold ${featured ? "text-emerald-50" : "text-slate-600"}`}>{label}</div>
        <div className="flex flex-wrap items-baseline gap-1.5">
          <span className={`font-mono text-2xl font-bold tracking-tight tabular-nums ${featured ? "text-white" : "text-slate-950"}`}>{value}</span>
          {unit && <span className={`text-sm font-medium ${featured ? "text-emerald-50" : "text-slate-600"}`}>{unit}</span>}
        </div>
        {hint && <div className={`mt-0.5 text-xs ${featured ? "text-emerald-100" : "text-slate-500"}`}>{hint}</div>}
      </div>
    </div>
  );
}

const barTones = {
  green: "from-emerald-400 to-emerald-600",
  orange: "from-orange-300 to-orange-500",
  red: "from-rose-400 to-rose-600",
  blue: "from-sky-400 to-blue-600",
  purple: "from-violet-400 to-fuchsia-600",
};

export function Bars({ items, tone = "blue", label = "Chart" }) {
  const max = Math.max(...items.map((item) => Number(item.value) || 0), 0.001);
  const peak = items.reduce((best, item) => (Number(item.value) > Number(best.value) ? item : best), items[0] || { value: 0, label: "" });
  return (
    <div className="space-y-3" role="img" aria-label={label}>
      {peak?.label && (
        <p className="text-xs font-medium text-slate-600">
          Highest: <span className="font-semibold text-slate-900">{peak.label}</span>
          {peak.display ? ` · ${peak.display}` : ""}
        </p>
      )}
      {items.map((item, index) => (
        <div key={item.label} className="grid grid-cols-[4.5rem_1fr] items-center gap-3 text-xs sm:grid-cols-[5.5rem_1fr_auto]">
          <span className="truncate font-medium text-slate-600">{item.label}</span>
          <div className="h-3 overflow-hidden rounded-full bg-slate-100">
            <div
              className={`sw-bar h-full rounded-full bg-gradient-to-r ${barTones[tone] || barTones.blue}`}
              style={{
                width: Number(item.value) > 0 ? `${Math.max(6, (Number(item.value) / max) * 100)}%` : "0%",
                animationDelay: `${index * 40}ms`,
              }}
            />
          </div>
          <span className="hidden font-mono text-slate-700 sm:block">{item.display ?? item.value}</span>
        </div>
      ))}
    </div>
  );
}

const bannerTones = {
  info: "border-sky-200 bg-sky-50 text-sky-950",
  warning: "border-orange-200 bg-orange-50 text-orange-950",
  demo: "border-violet-200 bg-violet-50 text-violet-950",
  error: "border-rose-200 bg-rose-50 text-rose-950",
  ok: "border-emerald-200 bg-emerald-50 text-emerald-950",
};

export function Banner({ tone = "info", title, children }) {
  return (
    <div className={`rounded-2xl border px-4 py-3 text-sm leading-relaxed ${bannerTones[tone] || bannerTones.info}`} role={tone === "error" ? "alert" : "status"}>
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
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${badgeTones[tone] || badgeTones.neutral}`}>
      {children}
    </span>
  );
}

export function EmptyState({ emoji = "✨", title, message }) {
  return (
    <div className="rounded-2xl border border-dashed border-slate-300 bg-white/70 px-6 py-12 text-center" role="status">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-50 to-orange-50 text-2xl ring-1 ring-slate-200" aria-hidden="true">{emoji}</div>
      <div className="mt-3 font-semibold text-slate-900">{title}</div>
      {message && <p className="mx-auto mt-1 max-w-md text-sm leading-relaxed text-slate-600">{message}</p>}
    </div>
  );
}

export function Field({ label, children }) {
  return (
    <label className="block text-sm">
      <span className="mb-1.5 block text-xs font-semibold tracking-wide text-slate-600">{label}</span>
      {children}
    </label>
  );
}

const controlClass =
  "w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition duration-200 placeholder:text-slate-400 hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/15";

export function TextInput(props) {
  return <input className={controlClass} {...props} />;
}

export function Select(props) {
  return <select className={`${controlClass} cursor-pointer`} {...props} />;
}

export function Button({ variant = "primary", className = "", ...props }) {
  const styles = {
    primary: "bg-emerald-600 text-white shadow-sm shadow-emerald-600/25 hover:bg-emerald-700",
    secondary: "border border-slate-200 bg-white text-slate-700 shadow-sm hover:border-slate-300 hover:bg-slate-50",
    danger: "bg-rose-600 text-white shadow-sm hover:bg-rose-700",
    ai: "bg-gradient-to-r from-violet-600 to-fuchsia-600 text-white shadow-sm shadow-violet-600/25 hover:from-violet-700 hover:to-fuchsia-700",
  };
  return (
    <button
      className={`inline-flex min-h-11 cursor-pointer items-center justify-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 active:translate-y-px disabled:cursor-not-allowed disabled:opacity-50 disabled:active:translate-y-0 ${styles[variant] || styles.primary} ${className}`}
      {...props}
    />
  );
}

export function Table({ columns, rows, rowKey, emptyTitle, emptyMessage, emptyEmoji }) {
  if (!rows || rows.length === 0) {
    return <EmptyState emoji={emptyEmoji} title={emptyTitle || "No records"} message={emptyMessage} />;
  }
  return (
    <div className="max-h-[32rem] overflow-auto rounded-2xl border border-slate-200/80 bg-white shadow-[var(--shadow-card)]">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead className="text-xs font-semibold tracking-wide text-slate-600">
          <tr>
            {columns.map((column) => (
              <th key={column.key} className="sticky top-0 z-10 bg-slate-50/95 px-4 py-3 backdrop-blur">
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={rowKey ? rowKey(row) : row.id ?? index} className="border-t border-slate-100 odd:bg-white even:bg-slate-50/70 hover:bg-emerald-50/70">
              {columns.map((column) => (
                <td key={column.key} className="px-4 py-3 align-middle text-slate-700">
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
