"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { analyticsApi } from "@/lib/api";
import type { OverviewAnalytics, ChurnTrendPoint, SegmentAnalytics } from "@/types";
import {
  Users,
  AlertTriangle,
  TrendingDown,
  Activity,
  Target,
  Cpu,
  Percent,
  BarChart2,
  RefreshCw,
  ArrowUpRight,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
  CartesianGrid,
} from "recharts";
import { clsx } from "clsx";
import { ChartTooltip, RISK_META } from "@/components/ui/ChartTooltip";
import {
  ChartCardSkeleton,
  KpiGridSkeleton,
  ModelStripSkeleton,
} from "@/components/ui/Skeletons";

const RISK_ORDER = ["critical", "high", "medium", "low"] as const;

/**
 * ChurnSense AI — Executive Dashboard
 * Displays real-time KPIs, churn trends, and segment analytics.
 * All metrics remain strictly backed by live API responses.
 */
export default function DashboardPage() {
  const {
    data: overview,
    isLoading: overviewLoading,
    isFetching: overviewFetching,
    refetch: refetchOverview,
  } = useQuery<OverviewAnalytics>({
    queryKey: ["analytics-overview"],
    queryFn: () => analyticsApi.overview().then((r) => r.data),
  });

  const {
    data: trendData,
    isLoading: trendLoading,
    isFetching: trendFetching,
    refetch: refetchTrend,
  } = useQuery<ChurnTrendPoint[]>({
    queryKey: ["churn-trend"],
    queryFn: () => analyticsApi.churnTrend().then((r) => r.data),
  });

  const {
    data: segments,
    isLoading: segmentsLoading,
    isFetching: segmentsFetching,
    refetch: refetchSegments,
  } = useQuery<SegmentAnalytics>({
    queryKey: ["segments"],
    queryFn: () => analyticsApi.segments().then((r) => r.data),
  });

  const isRefreshing = overviewFetching || trendFetching || segmentsFetching;

  const handleRefresh = () => {
    void Promise.all([refetchOverview(), refetchTrend(), refetchSegments()]);
  };

  const riskEntries = segments?.risk_distribution ?? [];
  const totalRiskScored = riskEntries.reduce((sum, item) => sum + (item.count || 0), 0);
  const riskCountMap = Object.fromEntries(
    riskEntries.map((item) => [item.risk_level.toLowerCase(), item.count])
  );

  return (
    <div className="p-4 sm:p-6 lg:p-8 space-y-6 sm:space-y-8 animate-fade-in">
      {/* Header */}
      <div className="section-header">
        <div>
          <h1 className="section-title">Executive Dashboard</h1>
          <p className="section-subtitle">
            Real-time churn intelligence and model performance for your organization
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link href="/dashboard/analytics" className="btn-secondary text-xs py-2 px-3">
            <BarChart2 className="w-3.5 h-3.5 text-brand-400" />
            Deep Analytics
          </Link>
          <button
            type="button"
            onClick={handleRefresh}
            disabled={isRefreshing}
            className="btn-secondary text-xs py-2 px-3 gap-1.5"
          >
            <RefreshCw className={clsx("w-3.5 h-3.5", isRefreshing && "animate-spin")} />
            {isRefreshing ? "Refreshing…" : "Refresh"}
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      {overviewLoading ? (
        <KpiGridSkeleton count={4} />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
          <KpiCard
            icon={<Users className="w-5 h-5" />}
            label="Stored Customers"
            value={(overview?.total_customers ?? 0).toLocaleString()}
            color="brand"
            sub="Customer records in database"
            tag="Cohort"
          />
          <KpiCard
            icon={<AlertTriangle className="w-5 h-5" />}
            label="At Risk Predictions"
            value={(overview?.customers_at_risk ?? 0).toLocaleString()}
            color="amber"
            sub="High + critical prediction runs"
            tag="Triage"
          />
          <KpiCard
            icon={<TrendingDown className="w-5 h-5" />}
            label="Predicted Churners"
            value={(overview?.predicted_churners ?? 0).toLocaleString()}
            color="red"
            sub="Across prediction runs"
            tag="Forecast"
          />
          <KpiCard
            icon={<Activity className="w-5 h-5" />}
            label="Avg Churn Probability"
            value={`${((overview?.average_churn_probability ?? 0) * 100).toFixed(1)}%`}
            color="cyan"
            sub="Mean probability across prediction runs"
            tag="Score"
            progress={(overview?.average_churn_probability ?? 0) * 100}
          />
        </div>
      )}

      {/* Active Model Metrics */}
      {overviewLoading ? (
        <ModelStripSkeleton />
      ) : overview?.active_model_name ? (
        <div className="glass-card">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
            <div>
              <h2 className="text-sm font-semibold text-white">Active Model Performance</h2>
              <p className="text-xs text-slate-400 mt-0.5">{overview.active_model_name}</p>
            </div>
            <div className="flex items-center gap-2.5">
              <span className="risk-badge risk-badge-low">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(16,185,129,0.65)]" />
                Deployed
              </span>
              <Link
                href="/dashboard/models"
                className="inline-flex items-center gap-1 text-xs text-brand-400 hover:text-brand-300 transition-colors"
              >
                Manage models <ArrowUpRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-3.5 sm:gap-4">
            {[
              { label: "Accuracy", value: overview.active_model_accuracy, icon: <Target className="w-4 h-4" /> },
              { label: "Precision", value: overview.active_model_precision, icon: <Percent className="w-4 h-4" /> },
              { label: "Recall", value: overview.active_model_recall, icon: <BarChart2 className="w-4 h-4" /> },
              { label: "F1 Score", value: overview.active_model_f1, icon: <Activity className="w-4 h-4" /> },
              { label: "ROC-AUC", value: overview.active_model_roc_auc, icon: <Cpu className="w-4 h-4" /> },
            ].map((m) => {
              const pct =
                m.value !== undefined && m.value !== null ? +(m.value * 100).toFixed(1) : null;
              return (
                <div
                  key={m.label}
                  className="rounded-xl bg-surface/90 p-4 border border-surface-border transition-colors hover:border-brand-500/35"
                >
                  <div className="flex items-center justify-between mb-2 text-brand-400">
                    <span className="text-xs text-slate-400">{m.label}</span>
                    {m.icon}
                  </div>
                  <div className="text-2xl font-bold font-mono tabular-nums text-white">
                    {pct !== null ? `${pct}%` : "—"}
                  </div>
                  <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-surface-border">
                    <div
                      className="h-full rounded-full bg-gradient-brand transition-all duration-700"
                      style={{ width: `${pct ?? 0}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="glass-card text-center py-12">
          <Cpu className="w-10 h-10 text-slate-600 mx-auto mb-3" />
          <h3 className="text-sm font-medium text-slate-300">No Active Model</h3>
          <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
            Upload a dataset and train a model to see live performance metrics here.
          </p>
          <Link href="/dashboard/models" className="btn-secondary mt-4 text-xs py-2 px-4">
            Open Model Training <ArrowUpRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      )}

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Churn Trend */}
        {trendLoading ? (
          <ChartCardSkeleton height="h-56" />
        ) : (
          <div className="glass-card">
            <div className="mb-5 flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-white">Monthly Churn Trend</h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Predicted churn rate across scoring periods
                </p>
              </div>
              {trendData && trendData.length > 0 && (
                <span className="rounded-full border border-brand-500/25 bg-brand-500/10 px-2.5 py-0.5 text-[11px] font-medium text-brand-300">
                  {trendData.length} {trendData.length === 1 ? "period" : "periods"}
                </span>
              )}
            </div>

            {trendData && trendData.length > 0 ? (
              <ResponsiveContainer width="100%" height={230}>
                <AreaChart data={trendData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="dashChurnArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#6366f1" stopOpacity={0.38} />
                      <stop offset="100%" stopColor="#06b6d4" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2a2a45" vertical={false} />
                  <XAxis
                    dataKey="period"
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                    axisLine={{ stroke: "#2a2a45" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                    tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                    axisLine={false}
                    tickLine={false}
                    domain={[0, 1]}
                  />
                  <Tooltip
                    cursor={{ stroke: "#6366f1", strokeWidth: 1, strokeDasharray: "4 4" }}
                    content={
                      <ChartTooltip
                        valueFormatter={(v) => `${(v * 100).toFixed(1)}%`}
                        subtitleRenderer={(pl) => {
                          const pt = pl[0]?.payload as ChurnTrendPoint | undefined;
                          if (!pt) return null;
                          return `${pt.churned} predicted churner(s) out of ${pt.total} run(s)`;
                        }}
                      />
                    }
                  />
                  <Area
                    type="monotone"
                    dataKey="churn_rate"
                    name="Churn Rate"
                    stroke="#818cf8"
                    strokeWidth={2.5}
                    fill="url(#dashChurnArea)"
                    dot={{ fill: "#06b6d4", stroke: "#0f0f1a", strokeWidth: 2, r: 4 }}
                    activeDot={{ r: 6, fill: "#818cf8", stroke: "#ffffff", strokeWidth: 2 }}
                    animationDuration={650}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <EmptyChart
                message="No prediction history yet. Run predictions to see trend data."
                href="/dashboard/predictions"
                cta="Run Predictions"
              />
            )}
          </div>
        )}

        {/* Risk Distribution */}
        {segmentsLoading ? (
          <ChartCardSkeleton height="h-56" />
        ) : (
          <div className="glass-card">
            <div className="mb-5 flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-white">Risk Category Distribution</h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Severity breakdown across prediction runs
                </p>
              </div>
              {totalRiskScored > 0 && (
                <span className="rounded-full border border-surface-border bg-surface px-2.5 py-0.5 text-[11px] font-mono text-slate-300">
                  {totalRiskScored.toLocaleString()} scored
                </span>
              )}
            </div>

            {riskEntries.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-center">
                <div className="sm:col-span-6 relative h-[220px]">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={riskEntries}
                        dataKey="count"
                        nameKey="risk_level"
                        cx="50%"
                        cy="50%"
                        innerRadius={56}
                        outerRadius={84}
                        paddingAngle={3}
                        stroke="#161625"
                        strokeWidth={2}
                        animationDuration={650}
                      >
                        {riskEntries.map((entry) => {
                          const meta = RISK_META[entry.risk_level.toLowerCase()];
                          return (
                            <Cell
                              key={entry.risk_level}
                              fill={meta?.color || "#6366f1"}
                            />
                          );
                        })}
                      </Pie>
                      <Tooltip
                        content={
                          <ChartTooltip
                            labelFormatter={(_, pl) => {
                              const lvl = String(pl[0]?.name || "");
                              return RISK_META[lvl.toLowerCase()]?.label || lvl;
                            }}
                            valueFormatter={(v) => {
                              const pct =
                                totalRiskScored > 0 ? ((v / totalRiskScored) * 100).toFixed(1) : "0.0";
                              return `${v.toLocaleString()} (${pct}%)`;
                            }}
                          />
                        }
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  {/* Center summary label */}
                  <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                    <span className="text-2xl font-bold font-mono tabular-nums text-white">
                      {totalRiskScored.toLocaleString()}
                    </span>
                    <span className="text-[11px] text-slate-400">Predictions</span>
                  </div>
                </div>

                {/* Distinct Severity Legend List */}
                <div className="sm:col-span-6 space-y-2.5">
                  {RISK_ORDER.map((tierKey) => {
                    const meta = RISK_META[tierKey];
                    const count = riskCountMap[tierKey] ?? 0;
                    const pct = totalRiskScored > 0 ? (count / totalRiskScored) * 100 : 0;
                    return (
                      <div
                        key={tierKey}
                        className={clsx(
                          "rounded-xl border bg-surface/75 px-3 py-2 transition-colors",
                          count > 0 ? meta.borderTint : "border-surface-border/60 opacity-60"
                        )}
                      >
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className={meta.badgeClass}>
                            <span className={clsx("h-1.5 w-1.5 rounded-full", meta.dotClass)} />
                            {meta.label}
                          </span>
                          <span className="font-mono font-semibold tabular-nums text-white">
                            {count.toLocaleString()}{" "}
                            <span className="text-slate-400 font-normal">
                              ({pct.toFixed(0)}%)
                            </span>
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-surface-border">
                          <div
                            className={clsx("h-full rounded-full transition-all duration-700", meta.barClass)}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              <EmptyChart
                message="No risk data yet. Run predictions to see distribution."
                href="/dashboard/predictions"
                cta="Score Customers"
              />
            )}
          </div>
        )}
      </div>

      {/* Contract Churn Breakdown */}
      {segmentsLoading ? (
        <ChartCardSkeleton height="h-56" />
      ) : (
        <div className="glass-card">
          <div className="mb-5 flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-white">Churn Rate by Contract Type</h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Historical churn rate from stored customer records
              </p>
            </div>
            {segments?.by_contract && segments.by_contract.length > 0 && (
              <span className="rounded-full border border-surface-border bg-surface px-2.5 py-0.5 text-[11px] text-slate-400">
                {segments.by_contract.length} contract segments
              </span>
            )}
          </div>

          {segments?.by_contract && segments.by_contract.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={segments.by_contract} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <defs>
                  <linearGradient id="dashContractBar" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#818cf8" />
                    <stop offset="100%" stopColor="#4f46e5" />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#2a2a45" vertical={false} />
                <XAxis
                  dataKey="contract_type"
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                  axisLine={{ stroke: "#2a2a45" }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                  tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                  axisLine={false}
                  tickLine={false}
                  domain={[0, 1]}
                />
                <Tooltip
                  cursor={{ fill: "rgba(99, 102, 241, 0.08)" }}
                  content={
                    <ChartTooltip
                      valueFormatter={(v) => `${(v * 100).toFixed(1)}%`}
                      subtitleRenderer={(pl) => {
                        const row = pl[0]?.payload as
                          | { total: number; churned: number }
                          | undefined;
                        if (!row) return null;
                        return `${row.churned} churned of ${row.total} customer(s)`;
                      }}
                    />
                  }
                />
                <Bar
                  dataKey="churn_rate"
                  name="Churn Rate"
                  fill="url(#dashContractBar)"
                  radius={[7, 7, 0, 0]}
                  maxBarSize={72}
                  animationDuration={650}
                />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <EmptyChart
              message="No stored customer records with contract data yet. Ad-hoc predictions do not create customer records."
              href="/dashboard/customers"
              cta="View Customers"
            />
          )}
        </div>
      )}
    </div>
  );
}

/* ── Sub-components ─────────────────────────────────────────────────────── */

function KpiCard({
  icon,
  label,
  value,
  color = "brand",
  sub,
  tag,
  progress,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  color?: "brand" | "amber" | "red" | "cyan";
  sub?: string;
  tag?: string;
  progress?: number;
}) {
  const colorMap: Record<string, string> = {
    brand: "text-brand-400 bg-brand-500/10 border-brand-500/20",
    amber: "text-amber-400 bg-amber-500/10 border-amber-500/20",
    red: "text-red-400 bg-red-500/10 border-red-500/20",
    cyan: "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
  };

  return (
    <div className="stat-card flex flex-col justify-between">
      <div>
        <div className="flex items-start justify-between mb-4">
          <div className={`p-2.5 rounded-xl border ${colorMap[color]}`}>{icon}</div>
          {tag && (
            <span className="rounded-full border border-surface-border bg-surface/80 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-slate-400">
              {tag}
            </span>
          )}
        </div>
        <div className="text-3xl font-bold font-mono tabular-nums text-white mb-1">
          {value}
        </div>
        <div className="text-sm font-medium text-slate-200">{label}</div>
        {sub && <div className="text-xs text-slate-500 mt-0.5">{sub}</div>}
      </div>

      {progress !== undefined && (
        <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-surface-border">
          <div
            className="h-full rounded-full bg-gradient-brand transition-all duration-700"
            style={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
          />
        </div>
      )}
    </div>
  );
}

function EmptyChart({
  message,
  href,
  cta,
}: {
  message: string;
  href?: string;
  cta?: string;
}) {
  return (
    <div className="h-52 flex flex-col items-center justify-center text-center px-4">
      <p className="text-xs text-slate-400 max-w-xs leading-relaxed">{message}</p>
      {href && cta && (
        <Link href={href} className="btn-secondary mt-3 text-xs py-1.5 px-3">
          {cta} <ArrowUpRight className="w-3.5 h-3.5" />
        </Link>
      )}
    </div>
  );
}
