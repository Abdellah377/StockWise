import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import api from "../services/api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [state, setState] = useState({ checking: true, authenticated: false, required: true, error: "" });

  const checkAuthentication = useCallback(async () => {
    setState((current) => ({ ...current, checking: true, error: "" }));
    try {
      const status = await api.get("/api/auth/status", { auth: false });
      const required = Boolean(status.authentication_required);
      setState({ checking: false, authenticated: !required, required, error: "" });
    } catch (error) {
      setState({ checking: false, authenticated: false, required: true, error: error.message || "Unable to reach StockWise." });
    }
  }, []);

  useEffect(() => {
    checkAuthentication();
    return api.subscribeUnauthorized(() => {
      setState((current) => ({ ...current, authenticated: false, error: "Your session expired. Sign in again." }));
    });
  }, [checkAuthentication]);

  const login = useCallback(async (username, password) => {
    const result = await api.post("/api/auth/login", { username, password }, { auth: false });
    api.setAccessToken(result.access_token);
    setState({ checking: false, authenticated: true, required: true, error: "" });
  }, []);

  const logout = useCallback(() => {
    api.clearAccessToken();
    setState({ checking: false, authenticated: false, required: true, error: "" });
  }, []);

  return (
    <AuthContext.Provider value={{ ...state, login, logout, retry: checkAuthentication }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
