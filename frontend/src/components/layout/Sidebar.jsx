import React from "react";
import { NavLink } from "react-router-dom";
import { Brain, Settings } from "lucide-react";
import { useApp } from "../../context/AppContext.jsx";

const groups = [
  {
    label: "Operations",
    items: [
      { to: "/dashboard", label: "Dashboard", emoji: "📊" },
      { to: "/ingredients", label: "Ingredients", emoji: "🥕" },
      { to: "/menu", label: "Menu", emoji: "🍽️" },
      { to: "/sales", label: "Sales", emoji: "🛒" },
      { to: "/consumption", label: "Consumption", emoji: "📉" },
    ],
  },
  {
    label: "Stock",
    items: [
      { to: "/inventory", label: "Inventory", emoji: "📦" },
      { to: "/lots", label: "Lots", emoji: "🗓️" },
    ],
  },
  {
    label: "Estimates",
    items: [
      { to: "/forecast", label: "Demand forecast", emoji: "📈" },
      { to: "/quality", label: "Quality life", emoji: "🧠" },
      { to: "/purchasing", label: "Purchasing", emoji: "💡" },
      { to: "/training-report", label: "Training report", emoji: "📑" },
    ],
  },
];

export default function Sidebar({ onNavigate }) {
  const { setIsSettingsOpen, backendHealth } = useApp();

  return (
    <aside className="flex h-screen w-64 shrink-0 select-none flex-col border-r border-slate-100 bg-white">
      <div className="flex h-16 items-center gap-3 border-b border-slate-50 px-6">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm shadow-emerald-500/20">
          <Brain className="h-5 w-5" />
        </div>
        <span className="text-lg font-bold tracking-tight text-slate-900">
          StockWise <span className="font-extrabold text-emerald-700">AI</span>
        </span>
      </div>
      <div className="flex flex-1 flex-col justify-between overflow-y-auto p-4">
        <div className="space-y-5">
          {groups.map((group) => (
            <div key={group.label}>
              <div className="mb-2 px-3 text-[11px] font-bold uppercase tracking-wider text-slate-400">{group.label}</div>
              <nav className="space-y-1">
                {group.items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                        isActive
                          ? "bg-emerald-600 text-white shadow-sm shadow-emerald-600/25"
                          : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                      }`
                    }
                  >
                    <span className="w-5 shrink-0 text-center text-base leading-none" aria-hidden="true">{item.emoji}</span>
                    <span className="truncate">{item.label}</span>
                  </NavLink>
                ))}
              </nav>
            </div>
          ))}
        </div>
        <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
          <div className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
            <div className="flex items-center justify-between text-slate-500">
              <span className="text-[11px] font-medium uppercase tracking-wider">Backend</span>
              <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${backendHealth.online ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"}`}>
                {backendHealth.online ? "Connected" : "Offline"}
              </span>
            </div>
            <p className="mt-1 text-[11px] leading-tight text-slate-400">
              {backendHealth.online ? "Live restaurant data" : "Start the API to load records"}
            </p>
          </div>
          <button
            onClick={() => setIsSettingsOpen(true)}
            className="flex w-full items-center gap-3 rounded-lg px-3.5 py-2.5 text-left text-sm font-medium text-slate-600 hover:bg-slate-50 hover:text-slate-900"
          >
            <Settings className="h-4 w-4 text-slate-400" />
            Settings
          </button>
        </div>
      </div>
    </aside>
  );
}
