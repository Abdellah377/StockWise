import React from "react";
import { NavLink } from "react-router-dom";
import {
  Bot,
  Brain,
  CalendarDays,
  Carrot,
  FileText,
  LayoutDashboard,
  Lightbulb,
  LineChart,
  Package,
  Settings,
  ShoppingCart,
  Sparkles,
  TrendingDown,
  UtensilsCrossed,
} from "lucide-react";
import { useApp } from "../../context/AppContext.jsx";

const groups = [
  {
    label: "Operations",
    items: [
      { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { to: "/ingredients", label: "Ingredients", icon: Carrot },
      { to: "/menu", label: "Menu", icon: UtensilsCrossed },
      { to: "/sales", label: "Sales", icon: ShoppingCart },
      { to: "/consumption", label: "Consumption", icon: TrendingDown },
    ],
  },
  {
    label: "Stock",
    items: [
      { to: "/inventory", label: "Inventory", icon: Package },
      { to: "/lots", label: "Lots", icon: CalendarDays },
    ],
  },
  {
    label: "Estimates",
    items: [
      { to: "/forecast", label: "Demand forecast", icon: LineChart },
      { to: "/quality", label: "Quality life", icon: Sparkles },
      { to: "/purchasing", label: "Purchasing", icon: Lightbulb },
      { to: "/assistant", label: "AI assistant", icon: Bot },
      { to: "/training-report", label: "Training report", icon: FileText },
    ],
  },
];

export default function Sidebar({ onNavigate }) {
  const { setIsSettingsOpen, backendHealth } = useApp();

  return (
    <aside className="flex h-screen w-72 shrink-0 select-none flex-col border-r border-white/70 bg-white/80 shadow-[8px_0_30px_-24px_rgba(15,23,42,0.45)] backdrop-blur-xl">
      <div className="flex h-16 items-center gap-3 border-b border-slate-100 px-5">
        <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-md shadow-emerald-600/30">
          <Brain className="h-5 w-5" aria-hidden="true" />
        </div>
        <div>
          <div className="text-lg font-extrabold tracking-tight text-slate-950">
            StockWise <span className="text-emerald-700">AI</span>
          </div>
          <div className="text-[11px] font-medium text-slate-500">Restaurant inventory</div>
        </div>
      </div>
      <div className="flex flex-1 flex-col justify-between overflow-y-auto p-3">
        <div className="space-y-5">
          {groups.map((group) => (
            <div key={group.label}>
              <div className="mb-2 px-3 text-[11px] font-bold uppercase tracking-wider text-slate-500">{group.label}</div>
              <nav className="space-y-1" aria-label={group.label}>
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      onClick={onNavigate}
                      className={({ isActive }) =>
                        `flex min-h-11 cursor-pointer items-center gap-3 rounded-xl px-3 py-2 text-sm font-semibold transition duration-200 ${
                          isActive
                            ? "bg-gradient-to-r from-emerald-600 to-teal-600 text-white shadow-md shadow-emerald-600/25"
                            : "text-slate-600 hover:bg-emerald-50 hover:text-slate-950"
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span className="truncate">{item.label}</span>
                    </NavLink>
                  );
                })}
              </nav>
            </div>
          ))}
        </div>
        <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
          <div className="rounded-2xl border border-slate-200/80 bg-slate-50/80 px-3 py-2.5 text-xs">
            <div className="flex items-center justify-between text-slate-600">
              <span className="text-[11px] font-semibold uppercase tracking-wider">Backend</span>
              <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${backendHealth.online ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"}`}>
                {backendHealth.online ? "Connected" : "Offline"}
              </span>
            </div>
            <p className="mt-1 text-[11px] leading-tight text-slate-500">
              {backendHealth.online ? "Live restaurant data" : "Start the API to load records"}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setIsSettingsOpen(true)}
            className="flex min-h-11 w-full cursor-pointer items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-semibold text-slate-600 transition hover:bg-slate-50 hover:text-slate-950"
          >
            <Settings className="h-4 w-4 text-slate-500" aria-hidden="true" />
            Settings
          </button>
        </div>
      </div>
    </aside>
  );
}
