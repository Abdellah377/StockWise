import React, { useEffect, useRef, useState } from "react";
import { Brain, LockKeyhole } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";

export default function LoginPage() {
  const { login, error: sessionError, retry } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(sessionError);
  const usernameRef = useRef(null);

  useEffect(() => usernameRef.current?.focus(), []);
  useEffect(() => setError(sessionError), [sessionError]);

  async function onSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await login(username, password);
      setPassword("");
    } catch (requestError) {
      setError(requestError.message || "Sign-in failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-10">
      <section className="sw-rise w-full max-w-md overflow-hidden rounded-3xl border border-white/80 bg-white/90 shadow-[var(--shadow-card)] backdrop-blur-xl" aria-labelledby="login-title">
        <div className="border-b border-slate-100 px-6 py-6 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-md shadow-emerald-600/25">
              <Brain className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <div className="text-xl font-extrabold tracking-tight text-slate-950">StockWise <span className="text-emerald-700">AI</span></div>
              <div className="text-xs font-medium text-slate-500">Restaurant inventory</div>
            </div>
          </div>
        </div>

        <form className="space-y-5 px-6 py-7 sm:px-8" onSubmit={onSubmit}>
          <div>
            <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 ring-1 ring-emerald-100">
              <LockKeyhole className="h-5 w-5" aria-hidden="true" />
            </div>
            <h1 id="login-title" className="text-2xl font-extrabold tracking-tight text-slate-950">Manager sign in</h1>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">Use the administrator credentials configured for this StockWise environment.</p>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900" role="alert">
              {error}
              {error.includes("reach") && <button type="button" onClick={retry} className="ml-2 font-semibold underline">Retry</button>}
            </div>
          )}

          <label className="block text-sm">
            <span className="mb-1.5 block text-xs font-semibold tracking-wide text-slate-600">Username</span>
            <input ref={usernameRef} value={username} onChange={(event) => setUsername(event.target.value)} autoComplete="username" required maxLength={120} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/15" />
          </label>
          <label className="block text-sm">
            <span className="mb-1.5 block text-xs font-semibold tracking-wide text-slate-600">Password</span>
            <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required maxLength={512} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition hover:border-slate-300 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/15" />
          </label>
          <button type="submit" disabled={submitting} className="inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm shadow-emerald-600/25 transition hover:bg-emerald-700 disabled:cursor-wait disabled:opacity-60">
            {submitting ? "Signing in…" : "Sign in"}
          </button>
          <p className="text-center text-xs leading-relaxed text-slate-500">Access is limited to the restaurant manager. Credentials are verified by the StockWise API.</p>
        </form>
      </section>
    </main>
  );
}
