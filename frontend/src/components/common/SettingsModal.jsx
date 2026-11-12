import React, { useState } from "react";
import { X } from "lucide-react";
import { useApp } from "../../context/AppContext.jsx";
import { Button, Field, TextInput } from "../ui.jsx";

export default function SettingsModal() {
  const { isSettingsOpen, setIsSettingsOpen, backendUrl, updateBackendUrl, backendHealth, testBackendConnection } = useApp();
  const [url, setUrl] = useState(backendUrl);
  if (!isSettingsOpen) return null;

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/30 p-4">
      <div className="w-full max-w-md overflow-hidden rounded-2xl bg-white shadow-xl">
        <div className="flex items-center justify-between bg-emerald-600 px-5 py-4 text-white">
          <h2 className="text-lg font-bold">Backend connection</h2>
          <button onClick={() => setIsSettingsOpen(false)} className="rounded-lg p-1 text-white/80 hover:bg-white/10" aria-label="Close settings">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5">
        <Field label="API base URL">
          <TextInput value={url} onChange={(event) => setUrl(event.target.value)} />
        </Field>
        <p className="mt-3 text-sm text-slate-500">{backendHealth.message || "Not checked yet."}</p>
        <div className="mt-4 flex justify-end gap-2">
          <Button
            variant="secondary"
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
