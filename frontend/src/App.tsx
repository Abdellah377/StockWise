import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext.jsx";
import { AuthProvider, useAuth } from "./context/AuthContext.jsx";
import AppLayout from "./components/layout/AppLayout.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import IngredientsPage from "./pages/IngredientsPage.jsx";
import MenuPage from "./pages/MenuPage.jsx";
import SalesPage from "./pages/SalesPage.jsx";
import ConsumptionPage from "./pages/ConsumptionPage.jsx";
import InventoryPage from "./pages/InventoryPage.jsx";
import LotsPage from "./pages/LotsPage.jsx";
import ForecastPage from "./pages/ForecastPage.jsx";
import QualityPage from "./pages/QualityPage.jsx";
import PurchasingPage from "./pages/PurchasingPage.jsx";
import TrainingReportPage from "./pages/TrainingReportPage.jsx";
import AssistantPage from "./pages/AssistantPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";

function AuthenticatedApplication() {
  const { checking, authenticated } = useAuth();
  if (checking) {
    return <main className="flex min-h-screen items-center justify-center text-sm font-semibold text-slate-600" role="status">Connecting to StockWise…</main>;
  }
  if (!authenticated) return <LoginPage />;

  return (
    <AppProvider>
      <Routes>
        <Route path="/" element={<AppLayout />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="ingredients" element={<IngredientsPage />} />
          <Route path="menu" element={<MenuPage />} />
          <Route path="sales" element={<SalesPage />} />
          <Route path="consumption" element={<ConsumptionPage />} />
          <Route path="inventory" element={<InventoryPage />} />
          <Route path="lots" element={<LotsPage />} />
          <Route path="forecast" element={<ForecastPage />} />
          <Route path="quality" element={<QualityPage />} />
          <Route path="purchasing" element={<PurchasingPage />} />
          <Route path="training-report" element={<TrainingReportPage />} />
          <Route path="assistant" element={<AssistantPage />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Route>
      </Routes>
    </AppProvider>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AuthenticatedApplication />
      </AuthProvider>
    </BrowserRouter>
  );
}
