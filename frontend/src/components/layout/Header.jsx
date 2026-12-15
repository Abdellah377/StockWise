import React from "react";
import { useLocation } from "react-router-dom";
import { LogOut, Menu, Search, Server } from "lucide-react";
import { useApp } from "../../context/AppContext.jsx";
import { useAuth } from "../../context/AuthContext.jsx";

const titles = {
  "/dashboard": "Dashboard",
  "/ingredients": "Ingredients",
  "/menu": "Menu",
  "/sales": "Sales",
  "/consumption": "Consumption",
  "/inventory": "Inventory",
  "/lots": "Lots",
  "/forecast": "Demand forecast",
  "/quality": "Quality life",
  "/purchasing": "Purchasing",
  "/training-report": "Training report",
  "/assistant": "AI assistant",
};

export default function Header({ onMenu }) {
  const { pathname } = useLocation();
  const { searchQuery, setSearchQuery, backendHealth, setIsSettingsOpen } = useApp();
  const { required: authenticationRequired, logout } = useAuth();
  const title = titles[pathname] || "StockWise";

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-white/70 bg-white/75 px-4 backdrop-blur-xl md:px-6">
      <button
        type="button"
        onClick={onMenu}
        className="inline-flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 md:hidden"
        aria-label="Open navigation"
      >
        <Menu className="h-4 w-4" aria-hidden="true" />
      </button>
      <div className="hidden min-w-0 sm:block">
        <div className="truncate text-sm font-bold text-slate-950">{title}</div>
        <div className="text-[11px] font-medium text-slate-500">Restaurant operations</div>
      </div>
      <div className="relative mx-1 w-full max-w-md">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
        <input
          value={searchQuery}
          onChange={(event) => setSearchQuery(event.target.value)}
          placeholder="Search ingredients and stock..."
          aria-label="Search ingredients and stock"
          className="w-full rounded-full border border-slate-200 bg-white/90 py-2.5 pl-9 pr-16 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/15"
        />
        {searchQuery && (
          <button
            type="button"
            onClick={() => setSearchQuery("")}
            className="absolute right-3 top-1/2 -translate-y-1/2 cursor-pointer text-xs font-semibold text-slate-500 hover:text-slate-800"
          >
            Clear
          </button>
        )}
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <button
          type="button"
          onClick={() => setIsSettingsOpen(true)}
          className={`inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-2 rounded-xl border px-3 py-1.5 text-sm font-semibold ${
            backendHealth.online
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          <Server className="h-4 w-4" aria-hidden="true" />
          <span className="hidden sm:inline">{backendHealth.online ? "API online" : "API offline"}</span>
        </button>
        {authenticationRequired && (
          <button
            type="button"
            onClick={logout}
            className="inline-flex h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
        <button
          type="button"
          onClick={() => setIsSettingsOpen(true)}
          className="hidden h-11 w-11 shrink-0 cursor-pointer items-center justify-center rounded-full bg-gradient-to-br from-emerald-600 to-teal-700 text-xs font-bold text-white shadow-md shadow-emerald-700/30 sm:flex"
          title="Backend settings"
          aria-label="Open backend settings"
        >
          SW
        </button>
      </div>
    </header>
  );
}
