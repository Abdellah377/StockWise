import React from "react";
import { AlertCircle, RefreshCw } from "lucide-react";

export default function ErrorMessage({ title = "The backend did not respond", message, onRetry }) {
  return (
    <div className="mx-auto my-8 max-w-lg rounded-3xl border border-rose-200 bg-white/90 p-8 text-center shadow-[var(--shadow-card)]" role="alert">
      <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-50 text-rose-600 ring-1 ring-rose-100">
        <AlertCircle className="h-6 w-6" aria-hidden="true" />
      </div>
      <h2 className="mb-1 text-base font-bold text-slate-950">{title}</h2>
      <p className="mb-6 text-sm leading-relaxed text-slate-600">{message || "Check that the API is running, then try again."}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry
        </button>
      )}
    </div>
  );
}
