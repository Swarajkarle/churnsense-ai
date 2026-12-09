"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { analyticsApi, modelApi } from "@/lib/api";
import type {
  ChurnTrendPoint,
  MLModel,
  OverviewAnalytics,
  SegmentAnalytics,
} from "@/types";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  BarChart,
  Bar,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import {
  ArrowUpRight,
  Brain,
  RefreshCw,
  SlidersHorizontal,
} from "lucide-react";
import { clsx } from "clsx";
import { ChartTooltip, RISK_META } from "@/components/ui/ChartTooltip";
import { ChartCardSkeleton } from "@/components/ui/Skeletons";

const RISK_ORDER = ["critical", "high", "medium", "low"] as const;

/** Format preprocessor feature identifiers like `cat__Contract_Month-to-month` into clean labels. */
function formatFeatureName(raw: string): string {
  const withoutPrefix = raw.replace(/^(num|cat|remainder)__/, "");
  const underscoreIndex = withoutPrefix.indexOf("_");
  if (raw.startsWith("cat__") && underscoreIndex > 0) {
    const col = withoutPrefix.slice(0, underscoreIndex);
    const val = withoutPrefix.slice(underscoreIndex + 1).replace(/_/g, " ");
    return `${col}: ${val}`;
  }
  return withoutPrefix.replace(/_/g, " ");
}

export default function AnalyticsPage() {
  const [selectedModelId, setSelectedModelId] = useState<string>("");
  const [topN, setTopN] = useState<10 | 15>(10);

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
    data: trend,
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

  const {
    data: models = [],
    isLoading: modelsLoading,
    isFetching: modelsFetching,
    refetch: refetchModels,
  } = useQuery<MLModel[]>({
    queryKey: ["models-for-analytics"],
    queryFn: () => modelApi.list().then((r) => r.data),
  });

  const isRefreshing =
    overviewFetching || trendFetching || segmentsFetching || modelsFetching;

  const handleRefresh = () => {
    void Promise.all([
      refetchOverview(),
      refetchTrend(),
      refetchSegments(),
      refetchModels(),
    ]);
  };

  // Extract models that expose backend-computed feature_importances
  const modelsWithImportance = useMemo(() => {
    return models.filter((m) =>
      m.metrics?.some(
        (mt) =>
          mt.feature_importances &&
          Object.keys(mt.feature_importances).length > 0
      )
    );
  }, [models]);

  const selectedModel = useMemo(() => {
    if (modelsWithImportance.length === 0) return null;
    if (selectedModelId) {
      const explicit = modelsWithImportance.find((m) => m.id === selectedModelId);
      if (explicit) return explicit;
    }
    return (
      modelsWithImportance.find((m) => m.is_active) ?? modelsWithImportance[0]
    );
  }, [modelsWithImportance, selectedModelId]);

  const featureImportanceData = useMemo(() => {
    if (!selectedModel) return [];
    const testMetric =
      selectedModel.metrics?.find(
        (mt) => mt.split === "test" && mt.feature_importances
      ) ??
      selectedModel.metrics?.find(
        (mt) => mt.feature_importances && Object.keys(mt.feature_importances).length > 0
      );

    const rawMap = testMetric?.feature_importances;
    if (!rawMap) return [];

    const sorted = Object.entries(rawMap)
      .filter(([, val]) => typeof val === "number" && Number.isFinite(val))
      .sort((a, b) => b[1] - a[1]);

    const totalSum = sorted.reduce((acc, [, v]) => acc + v, 0) || 1;
    return sorted.slice(0, topN).map(([rawName, importance], idx) => ({
      rank: idx + 1,
      rawName,
      feature: formatFeatureName(rawName),
      importance: +importance.toFixed(6),
      sharePct: +((importance / totalSum) * 100).toFixed(1),
    }));
  }, [selectedModel, topN]);

  const riskEntries = segments?.risk_distribution ?? [];
  const totalRiskScored = riskEntries.reduce((sum, e) => sum + (e.count || 0), 0);
  const riskCountMap = Object.fromEntries(
    riskEntries.map((item) => [item.risk_level.toLowerCase(), item.count])
  );

  return (
    <div className="p-4 sm:p-6 lg:p-8 space-y-6 sm:space-y-8 animate-fade-in">
      {/* Header */}
      <div className="section-header">
        <div>
          <h1 className="section-title">Exploratory Analytics</h1>
          <p className="section-subtitle">
            Model feature importances, prediction run trends, and customer segment churn rates
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {!overviewLoading && overview && (
            <div className="rounded-xl border border-surface-border bg-surface-card px-3.5 py-2 text-xs text-slate-300">
              Customers:{" "}
              <span className="font-mono font-semibold text-white">
                {overview.total_customers.toLocaleString()}
              </span>{" "}
              <span className="mx-1.5 text-slate-600">|</span>
              Avg Churn:{" "}
              <span className="font-mono font-semibold text-cyan-300">
                {(overview.average_churn_probability * 100).toFixed(1)}%
              </span>
            </div>
          )}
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

      {/* Feature Importance Chart (Model-Driven) */}
      {modelsLoading ? (
        <ChartCardSkeleton height="h-72" />
      ) : (
        <div className="glass-card">
          <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Brain className="w-4 h-4 text-brand-400" />
                  Global Feature Importances
                </h2>
                {selectedModel?.is_active && (
                  <span className="risk-badge risk-badge-low">Active Model</span>
                )}
              </div>
              <p className="text-xs text-slate-400 mt-1">
                {selectedModel
                  ? `Computed on held-out pipeline evaluation for ${selectedModel.name} (${selectedModel.algorithm.replace(/_/g, " ")})`
                  : "Relative feature weights exported by trained tree-based models"}
              </p>
            </div>

            {modelsWithImportance.length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                {modelsWithImportance.length > 1 && (
                  <select
                    aria-label="Select model for feature importance"
                    value={selectedModel?.id || ""}
                    onChange={(e) => setSelectedModelId(e.target.value)}
                    className="form-input py-1.5 px-3 text-xs w-auto min-w-[190px]"
                  >
                    {modelsWithImportance.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name} {m.is_active ? "(Active)" : ""}
                      </option>
                    ))}
                  </select>
                )}
                <div className="flex items-center rounded-xl border border-surface-border bg-surface p-1 text-xs">
                  {([10, 15] as const).map((n) => (
                    <button
                      key={n}
                      type="button"
                      onClick={() => setTopN(n)}
                      className={clsx(
                        "rounded-lg px-2.5 py-1 font-medium transition-all",
                        topN === n
                          ? "bg-brand-600 text-white shadow-brand"
                          : "text-slate-400 hover:text-white"
                      )}
                    >
                      Top {n}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {featureImportanceData.length > 0 ? (
            <ResponsiveContainer
              width="100%"
              height={Math.max(260, featureImportanceData.length * 30)}
            >
              <BarChart
                data={featureImportanceData}
                layout="vertical"
                margin={{ top: 4, right: 24, left: 12, bottom: 4 }}
              >
                <defs>
                  <linearGradient id="featureImpGrad" x1="0" y1="0" x2="1" y2="0">
                    <stop offset="0%" stopColor="#6366f1" />
                    <stop offset="100%" stopColor="#06b6d4" />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#2a2a45" horizontal={false} />
                <XAxis
                  type="number"
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                  tickFormatter={(v) => `${v}%`}
                  axisLine={{ stroke: "#2a2a45" }}
                  tickLine={false}
                />
                <YAxis
                  dataKey="feature"
                  type="category"
                  width={185}
                  tick={{ fill: "#e2e8f0", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ fill: "rgba(99, 102, 241, 0.08)" }}
                  content={
                    <ChartTooltip
                      valueFormatter={(v, item) => {
                        const rawImp = item.payload?.importance;
                        return `${v.toFixed(1)}% share (${rawImp} weight)`;
                      }}
                      subtitleRenderer={(pl) => {
                        const raw = pl[0]?.payload?.rawName;
                        return raw ? `Feature key: ${raw}` : null;
                      }}
                    />
                  }
                />
                <Bar
                  dataKey="sharePct"
                  name="Relative Importance"
                  fill="url(#featureImpGrad)"
                  radius={[0, 6, 6, 0]}
                  barSize={18}
                  animationDuration={700}
                />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-52 flex flex-col items-center justify-center text-center px-4">
              <SlidersHorizontal className="w-8 h-8 text-slate-600 mb-3" />
              <p className="text-xs text-slate-400 max-w-md leading-relaxed">
                No feature importance data found yet. Train a Decision Tree, Random Forest,
                Gradient Boosting, or XGBoost model to visualize top predictive drivers.
              </p>
              <Link href="/dashboard/models" className="btn-secondary mt-3 text-xs py-1.5 px-3">
                Go to Model Training <ArrowUpRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          )}
        </div>
      )}

      {/* Primary Analytics Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Churn Trend */}
        {trendLoading ? (
          <ChartCardSkeleton height="h-56" />
        ) : (
          <div className="glass-card">
            <div className="mb-4 flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-white">Monthly Churn Rate Trend</h2>
                <p className="text-xs text-slate-400 mt-0.5">Aggregated from prediction runs</p>
              </div>
              {trend && trend.length > 0 && (
                <span className="rounded-full border border-brand-500/25 bg-brand-500/10 px-2.5 py-0.5 text-[11px] font-medium text-brand-300">
                  {trend.length} {trend.length === 1 ? "period" : "periods"}
                </span>
              )}
            </div>
            {trend && trend.length > 0 ? (
              <ResponsiveContainer width="100%" height={230}>
                <AreaChart data={trend} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="analyticsTrendArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#6366f1" stopOpacity={0.38} />
                      <stop offset="100%" stopColor="#06b6d4" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2a2a45" vertical={false} />
                  <XAxis
                    dataKey="period"
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
                    axisLine={{ stroke: "#2a2a45" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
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
                          return `${pt.churned} predicted churner(s) of ${pt.total} run(s)`;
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
                    fill="url(#analyticsTrendArea)"
                    dot={{ fill: "#06b6d4", stroke: "#0f0f1a", strokeWidth: 2, r: 3.5 }}
                    activeDot={{ r: 6, fill: "#818cf8", stroke: "#ffffff", strokeWidth: 2 }}
                    animationDuration={650}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <EmptyViz message="No prediction runs yet. Run individual or bulk predictions to populate this chart." />
            )}
          </div>
        )}

        {/* Risk Distribution */}
        {segmentsLoading ? (
          <ChartCardSkeleton height="h-56" />
        ) : (
          <div className="glass-card">
            <div className="mb-4 flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-white">Risk Level Distribution</h2>
                <p className="text-xs text-slate-400 mt-0.5">Aggregated from prediction runs</p>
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
                        {riskEntries.map((e) => (
                          <Cell
                            key={e.risk_level}
                            fill={RISK_META[e.risk_level.toLowerCase()]?.color || "#6366f1"}
                          />
                        ))}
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
                  <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                    <span className="text-2xl font-bold font-mono tabular-nums text-white">
                      {totalRiskScored.toLocaleString()}
                    </span>
                    <span className="text-[11px] text-slate-400">Runs</span>
                  </div>
                </div>

                <div className="sm:col-span-6 space-y-2.5">
                  {RISK_ORDER.map((tierKey) => {
                    const meta = RISK_META[tierKey];
                    const count = riskCountMap[tierKey] ?? 0;
                    const pct = totalRiskScored > 0 ? (count / totalRiskScored) * 100 : 0;
                    return (
                      <div
                        key={tierKey}
                        className={clsx(
                          "rounded-xl border bg-surface/75 px-3 py-2",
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
                            <span className="text-slate-400 font-normal">({pct.toFixed(0)}%)</span>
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
              <EmptyViz message="No prediction runs yet. Run individual or bulk predictions to populate this chart." />
            )}
          </div>
        )}

        {/* By Contract */}
        {segmentsLoading ? (
          <ChartCardSkeleton height="h-56" />
        ) : (
          <div className="glass-card">
            <div className="mb-4">
              <h2 className="text-sm font-semibold text-white">Churn Rate by Contract Type</h2>
              <p className="text-xs text-slate-400 mt-0.5">Computed from stored customer records</p>
            </div>
            {segments?.by_contract && segments.by_contract.length > 0 ? (
              <ResponsiveContainer width="100%" height={230}>
                <BarChart data={segments.by_contract} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="analyticsContractBar" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#818cf8" />
                      <stop offset="100%" stopColor="#4f46e5" />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2a2a45" vertical={false} />
                  <XAxis
                    dataKey="contract_type"
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
                    axisLine={{ stroke: "#2a2a45" }}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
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
                          const row = pl[0]?.payload as { total: number; churned: number } | undefined;
                          if (!row) return null;
                          return `${row.churned} churned of ${row.total} customer(s)`;
                        }}
                      />
                    }
                  />
                  <Bar
                    dataKey="churn_rate"
                    name="Churn Rate"
                    fill="url(#analyticsContractBar)"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={68}
                    animationDuration={650}
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <EmptyViz message="No stored customer records yet. Contract churn rates require customer records with churn labels, not ad-hoc predictions." />
            )}
          </div>
        )}

        {/* By Payment Method */}
        {segmentsLoading ? (
          <ChartCardSkeleton height="h-56" />
        ) : (
          <div className="glass-card">
            <div className="mb-4">
              <h2 className="text-sm font-semibold text-white">Churn Rate by Payment Method</h2>
              <p className="text-xs text-slate-400 mt-0.5">Computed from stored customer records</p>
            </div>
            {segments?.by_payment_method && segments.by_payment_method.length > 0 ? (
              <ResponsiveContainer width="100%" height={230}>
                <BarChart data={segments.by_payment_method} layout="vertical" margin={{ top: 4, right: 20, left: 4, bottom: 0 }}>
                  <defs>
                    <linearGradient id="analyticsPaymentBar" x1="0" y1="0" x2="1" y2="0">
                      <stop offset="0%" stopColor="#0891b2" />
                      <stop offset="100%" stopColor="#22d3ee" />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2a2a45" horizontal={false} />
                  <XAxis
                    type="number"
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
                    tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
                    axisLine={{ stroke: "#2a2a45" }}
                    tickLine={false}
                    domain={[0, 1]}
                  />
                  <YAxis
                    dataKey="payment_method"
                    type="category"
                    tick={{ fill: "#cbd5e1", fontSize: 10 }}
                    width={135}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "rgba(6, 182, 212, 0.08)" }}
                    content={
                      <ChartTooltip
                        valueFormatter={(v) => `${(v * 100).toFixed(1)}%`}
                        subtitleRenderer={(pl) => {
                          const row = pl[0]?.payload as { total: number; churned: number } | undefined;
                          if (!row) return null;
                          return `${row.churned} churned of ${row.total} customer(s)`;
                        }}
                      />
                    }
                  />
                  <Bar
                    dataKey="churn_rate"
                    name="Churn Rate"
                    fill="url(#analyticsPaymentBar)"
                    radius={[0, 6, 6, 0]}
                    barSize={20}
                    animationDuration={650}
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <EmptyViz message="No stored customer records yet. Payment method churn rates require customer records with churn labels, not ad-hoc predictions." />
            )}
          </div>
        )}
      </div>

      {/* Tenure Cohort Breakdown (rendered when customer tenure groups are returned) */}
      {!segmentsLoading && segments?.by_tenure_group && segments.by_tenure_group.length > 0 && (
        <div className="glass-card">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-white">Churn Rate by Tenure Group</h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Cohort retention curve across customer tenure buckets
            </p>
          </div>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={segments.by_tenure_group} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
              <defs>
                <linearGradient id="analyticsTenureBar" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#a855f7" />
                  <stop offset="100%" stopColor="#6366f1" />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#2a2a45" vertical={false} />
              <XAxis
                dataKey="tenure_group"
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
                cursor={{ fill: "rgba(168, 85, 247, 0.08)" }}
                content={
                  <ChartTooltip
                    valueFormatter={(v) => `${(v * 100).toFixed(1)}%`}
                    subtitleRenderer={(pl) => {
                      const row = pl[0]?.payload as { total: number } | undefined;
                      return row ? `${row.total} customer(s) in cohort` : null;
                    }}
                  />
                }
              />
              <Bar
                dataKey="churn_rate"
                name="Churn Rate"
                fill="url(#analyticsTenureBar)"
                radius={[6, 6, 0, 0]}
                maxBarSize={68}
                animationDuration={650}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}

function EmptyViz({ message }: { message: string }) {
  return (
    <div className="h-52 flex items-center justify-center px-4">
      <p className="text-xs text-slate-400 text-center max-w-xs leading-relaxed">{message}</p>
    </div>
  );
}
