import React from "react";
import { Menu, Search, Server } from "lucide-react";
import { useApp } from "../../context/AppContext.jsx";

export default function Header({ onMenu }) {
  const { searchQuery, setSearchQuery, backendHealth, setIsSettingsOpen } = useApp();

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-slate-100 bg-white px-4 md:px-6">
      <button
        type="button"
        onClick={onMenu}
        className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-600 md:hidden"
        aria-label="Open navigation"
      >
        <Menu className="h-4 w-4" />
      </button>
      <div className="hidden text-sm font-semibold text-slate-800 sm:block">Restaurant operations</div>
      <div className="relative mx-1 w-full max-w-md">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          value={searchQuery}
          onChange={(event) => setSearchQuery(event.target.value)}
          placeholder="Search ingredients and stock..."
          aria-label="Search ingredients and stock"
          className="w-full rounded-full border border-slate-200 bg-slate-50/80 py-2 pl-9 pr-16 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 hover:bg-slate-50 focus:border-emerald-500 focus:bg-white focus:ring-2 focus:ring-emerald-500/20"
        />
        {searchQuery && (
          <button
            type="button"
            onClick={() => setSearchQuery("")}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-600"
          >
            Clear
          </button>
        )}
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <button
          onClick={() => setIsSettingsOpen(true)}
          className={`inline-flex shrink-0 items-center gap-2 rounded-lg border px-3 py-1.5 text-sm font-semibold ${
            backendHealth.online
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          <Server className="h-4 w-4" />
          <span className="hidden sm:inline">{backendHealth.online ? "API online" : "API offline"}</span>
        </button>
        <button
          onClick={() => setIsSettingsOpen(true)}
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-xs font-bold text-white shadow-sm hover:ring-2 hover:ring-emerald-500/30"
          title="Backend settings"
          aria-label="Open backend settings"
        >
          SW
        </button>
      </div>
    </header>
  );
}
