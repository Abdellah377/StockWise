import React, { useState, useEffect, useCallback } from "react";
import { PieChart, DollarSign, TrendingUp, Download, Calendar } from "lucide-react";
import MetricCard from "../components/common/MetricCard.jsx";
import DailyCogsChart from "../components/financials/DailyCogsChart.jsx";
import TopSpendersWidget from "../components/financials/TopSpendersWidget.jsx";
import { SkeletonMetricCard, SkeletonChart } from "../components/common/LoadingState.jsx";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import financialService from "../services/financialService.js";
import { useApp } from "../context/AppContext.jsx";

export default function FinancialsPage() {
  const { formatMoney, isMockMode } = useApp();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [overview, setOverview] = useState(null);
  const [dailyCogs, setDailyCogs] = useState([]);
  const [topSpenders, setTopSpenders] = useState([]);
  const [categories, setCategories] = useState([]);

  const loadFinancialData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ovRes, cogsRes, spendersRes, catRes] = await Promise.all([
        financialService.getOverview(),
        financialService.getDailyCogs(10),
        financialService.getTopSpenders(),
        financialService.getCategoryBreakdown()
      ]);

      setOverview(ovRes.data);
      setDailyCogs(cogsRes.data);
      setTopSpenders(spendersRes.data);
      setCategories(catRes.data);
    } catch (err) {
      setError(err.message || "Failed to load financial data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadFinancialData();
  }, [loadFinancialData, isMockMode]);

  function exportCsvReport() {
    const headers = ["Date", "COGS (MAD)", "Protein", "Produce", "Dairy"];
    const rows = dailyCogs.map(d => [d.date, d.cost, d.protein || "", d.produce || "", d.dairy || ""]);
    const csvContent = [headers.join(","), ...rows.map(r => r.join(","))].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `stockwise-cogs-${new Date().toISOString().slice(0, 10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <div>
          <div className="h-7 w-64 bg-slate-200 rounded mb-2 animate-pulse" />
          <div className="h-4 w-96 bg-slate-100 rounded animate-pulse" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          <SkeletonMetricCard />
          <SkeletonMetricCard />
          <SkeletonMetricCard />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2">
            <SkeletonChart />
          </div>
          <div className="lg:col-span-1">
            <SkeletonChart />
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <ErrorMessage
        title="Financial Service Unavailable"
        message={error}
        onRetry={loadFinancialData}
      />
    );
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header matching Screenshot 3 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">
            Financials & Costs
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Track inventory valuation, daily consumption costs, and future spend projections.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={exportCsvReport}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors shadow-2xs"
          >
            <Download className="w-3.5 h-3.5 text-slate-500" />
            <span>Export COGS CSV</span>
          </button>
        </div>
      </div>

      {/* 3 Metric Cards matching Screenshot 3 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Total Inventory Value */}
        <MetricCard
          label="Total Inventory Value"
          value={formatMoney(overview?.totalInventoryValue || 12450)}
          trendText={`+${overview?.inventoryValueTrend || 2.4}%`}
          trendPositive={true}
          icon={PieChart}
          iconBgColor="bg-teal-50"
          iconColor="text-teal-600"
        />

        {/* Money Consumed (MTD) */}
        <MetricCard
          label="Money Consumed (MTD)"
          value={formatMoney(overview?.moneyConsumedMtd || 45200)}
          trendText={`${overview?.moneyConsumedTrend || -1.1}%`}
          trendPositive={true}
          icon={DollarSign}
          iconBgColor="bg-rose-50"
          iconColor="text-rose-600"
        />

        {/* Predicted Spend (7 Days) */}
        <MetricCard
          label="Predicted Spend (7 Days)"
          value={formatMoney(overview?.predictedSpend7Days || 8400)}
          trendText={`+${overview?.predictedSpendTrend || 4.2}%`}
          trendPositive={false}
          icon={TrendingUp}
          iconBgColor="bg-blue-50"
          iconColor="text-blue-600"
        />
      </div>

      {/* Charts Grid: Daily COGS on Left, Top Spenders on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left (2 Cols): Daily Cost of Goods Consumed Bar Chart */}
        <div className="lg:col-span-2">
          <DailyCogsChart data={dailyCogs} />
        </div>

        {/* Right (1 Col): Top Spenders (MTD) */}
        <div className="lg:col-span-1">
          <TopSpendersWidget spenders={topSpenders} categories={categories} />
        </div>
      </div>

      {/* Financial Health Summary Banner */}
      <div className="bg-white rounded-2xl border border-slate-100 p-5 shadow-2xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center shrink-0">
            <DollarSign className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-bold text-slate-900">Food Cost Target Efficiency</h4>
            <p className="text-xs text-slate-400 mt-0.5">
              Current food cost is <span className="font-bold text-emerald-700">{overview?.currentFoodCostPercentage || 28.2}%</span> (Target: {overview?.targetFoodCostPercentage || 29.5}%). Operating comfortably below threshold par.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-6 text-xs shrink-0 font-mono">
          <div>
            <span className="text-slate-400 block text-[11px] font-sans">Remaining Budget (MTD)</span>
            <span className="font-bold text-slate-800 text-sm">{formatMoney(overview?.budgetRemainingMtd || 14800)}</span>
          </div>
          <div className="border-l border-slate-100 pl-6">
            <span className="text-slate-400 block text-[11px] font-sans">Waste Prevention Gain</span>
            <span className="font-bold text-emerald-700 text-sm">+{formatMoney(overview?.costSavingsEstimated || 3450)}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
