import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import api from "../services/api.js";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [searchQuery, setSearchQuery] = useState("");
  const [backendUrl, setBackendUrlState] = useState(api.getBaseUrl());
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [backendHealth, setBackendHealth] = useState({
    checking: false,
    online: false,
    tested: false,
    message: "",
  });

  useEffect(() => api.subscribe(({ baseUrl }) => setBackendUrlState(baseUrl)), []);

  const updateBackendUrl = useCallback((newUrl) => {
    api.setBaseUrl(newUrl);
    setBackendUrlState(api.getBaseUrl());
  }, []);

  const testBackendConnection = useCallback(async () => {
    setBackendHealth({ checking: true, online: false, tested: true, message: "Checking /health..." });
    const result = await api.checkHealth();
    setBackendHealth({
      checking: false,
      online: result.online,
      tested: true,
      message: result.online ? "Backend connected." : `Cannot reach ${result.url}. ${result.error || ""}`.trim(),
    });
    return result;
  }, []);

  useEffect(() => {
    testBackendConnection();
  }, [testBackendConnection, backendUrl]);

  return (
    <AppContext.Provider
      value={{
        searchQuery,
        setSearchQuery,
        backendUrl,
        updateBackendUrl,
        backendHealth,
        testBackendConnection,
        isSettingsOpen,
        setIsSettingsOpen,
        canChangeBackendUrl: api.canChangeBaseUrl(),
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used inside AppProvider");
  return context;
}
