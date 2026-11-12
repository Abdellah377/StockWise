import React from "react";
import { Activity, AlertTriangle, Clock } from "lucide-react";
import ErrorMessage from "../components/common/ErrorMessage.jsx";
import MetricCard from "../components/common/MetricCard.jsx";
import { SkeletonMetricCard, SkeletonTable } from "../components/common/LoadingState.jsx";
import { Badge, Banner, Card, Page, Table } from "../components/ui.jsx";
import { useApi } from "../hooks/useApi.js";
import { analyticsApi, day, qty } from "../services/stockwise.js";

export default function DashboardPage() {
  const dashboard = useApi(() => analyticsApi.dashboard(), []);
  if (dashboard.loading) {
    return (
      <div className="space-y-4">
        <div className="grid gap-4 md:grid-cols-3">
          <SkeletonMetricCard />
          <SkeletonMetricCard />
          <SkeletonMetricCard />
        </div>
        <SkeletonTable />
      </div>
    );
  }
  if (dashboard.error) return <ErrorMessage message={dashboard.error} onRetry={dashboard.reload} />;

  const data = dashboard.data || {};
  return (
    <Page
      emoji="📊"
      title="Dashboard"
      description="Live summaries from the backend. Each quantity stays in its own unit."
    >
      <Banner tone="info">{data.note}</Banner>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {(data.consumption_by_unit || []).map((row) => (
          <MetricCard
            key={row.unit_of_measure}
            label={`Consumption (${row.unit_of_measure})`}
            value={qty(row.real_quantity)}
            unit={row.unit_of_measure}
            icon={Activity}
            iconBgColor="bg-sky-50"
            iconColor="text-sky-700"
          />
        ))}
        {(data.consumption_by_unit || []).length === 0 && (
          <MetricCard label="Recorded consumption" value="0" icon={Activity} iconBgColor="bg-sky-50" iconColor="text-sky-700" />
        )}
        <MetricCard
          label="Low stock"
          value={(data.low_stock || []).length}
          unit="items"
          icon={AlertTriangle}
          iconBgColor={(data.low_stock || []).length ? "bg-rose-50" : "bg-emerald-50"}
          iconColor={(data.low_stock || []).length ? "text-rose-600" : "text-emerald-700"}
        />
        <MetricCard
          label="Expiring this week"
          value={(data.lots_expiring || []).length}
          unit="lots"
          icon={Clock}
          iconBgColor={(data.lots_expiring || []).length ? "bg-orange-50" : "bg-emerald-50"}
          iconColor={(data.lots_expiring || []).length ? "text-orange-600" : "text-emerald-700"}
        />
      </div>
      <Card emoji="⚠️" title="Low stock" tone={(data.low_stock || []).length ? "red" : "green"}>
        <Table
          rows={data.low_stock || []}
          rowKey={(row) => row.ingredient_id}
          emptyEmoji="✅"
          emptyTitle="No low-stock ingredients"
          emptyMessage="An ingredient appears here when its balance is at or below its minimum threshold."
          columns={[
            { key: "name", label: "Ingredient", render: (row) => row.ingredient_name },
            { key: "quantity", label: "On hand", render: (row) => <Badge tone="danger">{qty(row.quantity)} {row.unit_of_measure || ""}</Badge> },
            { key: "min", label: "Minimum", render: (row) => qty(row.min_threshold) },
          ]}
        />
      </Card>
      <Card emoji="🗓️" title="Lots expiring within 7 days" tone={(data.lots_expiring || []).length ? "orange" : "green"}>
        <Table
          rows={data.lots_expiring || []}
          emptyEmoji="✅"
          emptyTitle="No lots expiring this week"
          columns={[
            { key: "ingredient", label: "Ingredient", render: (row) => row.ingredient_name || row.ingredient_id },
            { key: "quantity", label: "Lot quantity", render: (row) => `${qty(row.quantity)} ${row.unit_of_measure || ""}` },
            { key: "expiration", label: "Official expiration", render: (row) => day(row.expiration_date) },
            { key: "estimate", label: "Estimated quality limit", render: (row) => day(row.estimated_limit_date) },
          ]}
        />
      </Card>
    </Page>
  );
}
