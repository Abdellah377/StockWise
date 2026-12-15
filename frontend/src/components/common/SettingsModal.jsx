import React, { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { useApp } from "../../context/AppContext.jsx";
import { Button, Field, TextInput } from "../ui.jsx";

export default function SettingsModal() {
  const { isSettingsOpen, setIsSettingsOpen, backendUrl, updateBackendUrl, backendHealth, testBackendConnection, canChangeBackendUrl } = useApp();
  const [url, setUrl] = useState(backendUrl);
  const dialogRef = useRef(null);

  useEffect(() => {
    if (!isSettingsOpen) return undefined;
    const previouslyFocused = document.activeElement;
    const field = dialogRef.current?.querySelector("input");
    field?.focus();
    function onKey(event) {
      if (event.key === "Escape") setIsSettingsOpen(false);
    }
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      if (previouslyFocused instanceof HTMLElement) previouslyFocused.focus();
    };
  }, [isSettingsOpen, setIsSettingsOpen]);

  if (!isSettingsOpen) return null;

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-950/45 p-4 backdrop-blur-[2px]">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="backend-settings-title"
        className="w-full max-w-md overflow-hidden rounded-3xl border border-white/70 bg-white shadow-2xl"
      >
        <div className="flex items-center justify-between bg-gradient-to-r from-emerald-600 to-teal-600 px-5 py-4 text-white">
          <h2 id="backend-settings-title" className="text-lg font-bold">Backend connection</h2>
          <button type="button" onClick={() => setIsSettingsOpen(false)} className="cursor-pointer rounded-lg p-2 text-white/90 hover:bg-white/10" aria-label="Close settings">
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="p-5">
          <Field label="API base URL">
            <TextInput value={url} onChange={(event) => setUrl(event.target.value)} readOnly={!canChangeBackendUrl} />
          </Field>
          {!canChangeBackendUrl && <p className="mt-2 text-xs text-slate-500">Fixed by VITE_API_BASE_URL for this production build.</p>}
          <p className="mt-3 text-sm text-slate-600">{backendHealth.message || "Not checked yet."}</p>
          <div className="mt-4 flex justify-end gap-2">
            <Button
              variant="secondary"
              disabled={!canChangeBackendUrl}
              onClick={() => {
                updateBackendUrl(url);
                testBackendConnection();
              }}
            >
              Save and test
            </Button>
            <Button onClick={() => setIsSettingsOpen(false)}>Close</Button>
          </div>
        </div>
      </div>
    </div>
  );
}
