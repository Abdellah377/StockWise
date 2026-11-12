import React from "react";
import { AlertCircle, RefreshCw } from "lucide-react";

export default function ErrorMessage({ title = "The backend did not respond", message, onRetry }) {
  return (
    <div className="mx-auto my-8 max-w-lg rounded-2xl border border-rose-100 bg-white p-8 text-center">
      <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-rose-50 text-rose-600">
        <AlertCircle className="h-6 w-6" />
      </div>
      <h4 className="mb-1 text-base font-bold text-slate-900">{title}</h4>
      <p className="mb-6 text-sm leading-relaxed text-slate-500">{message || "Check that the API is running, then try again."}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      )}
    </div>
  );
}
