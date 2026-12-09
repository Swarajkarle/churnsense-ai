"use client";

export interface RiskMetaEntry {
  key: "low" | "medium" | "high" | "critical";
  label: string;
  color: string;
  dotClass: string;
  badgeClass: string;
  barClass: string;
  borderTint: string;
}

export const RISK_META: Record<string, RiskMetaEntry> = {
  low: {
    key: "low",
    label: "Low Risk",
    color: "#10b981",
    dotClass: "bg-emerald-400 shadow-[0_0_8px_rgba(16,185,129,0.65)]",
    badgeClass: "risk-badge risk-badge-low",
    barClass: "bg-emerald-500",
    borderTint: "border-emerald-500/20",
  },
  medium: {
    key: "medium",
    label: "Medium Risk",
    color: "#f59e0b",
    dotClass: "bg-amber-400 shadow-[0_0_8px_rgba(245,158,11,0.65)]",
    badgeClass: "risk-badge risk-badge-medium",
    barClass: "bg-amber-500",
    borderTint: "border-amber-500/20",
  },
  high: {
    key: "high",
    label: "High Risk",
    color: "#ef4444",
    dotClass: "bg-red-400 shadow-[0_0_8px_rgba(239,68,68,0.65)]",
    badgeClass: "risk-badge risk-badge-high",
    barClass: "bg-red-500",
    borderTint: "border-red-500/20",
  },
  critical: {
    key: "critical",
    label: "Critical Risk",
    color: "#a855f7",
    dotClass: "bg-purple-400 shadow-[0_0_8px_rgba(168,85,247,0.75)]",
    badgeClass: "risk-badge risk-badge-critical",
    barClass: "bg-purple-500",
    borderTint: "border-purple-500/30",
  },
};

export interface TooltipPayloadItem {
  name?: string;
  value?: number;
  color?: string;
  dataKey?: string;
  payload?: Record<string, any>;
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: TooltipPayloadItem[];
  label?: string | number;
  valueFormatter?: (value: number, item: TooltipPayloadItem) => string;
  labelFormatter?: (label: string | number, payload: TooltipPayloadItem[]) => string;
  subtitleRenderer?: (payload: TooltipPayloadItem[]) => string | null;
}

/**
 * Stripe/Linear-inspired frosted dark Recharts tooltip with tabular monospace readouts.
 */
export function ChartTooltip({
  active,
  payload,
  label,
  valueFormatter,
  labelFormatter,
  subtitleRenderer,
}: CustomTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;

  const title = labelFormatter
    ? labelFormatter(label ?? "", payload)
    : String(label ?? payload[0]?.name ?? "");
  const subtitle = subtitleRenderer ? subtitleRenderer(payload) : null;

  return (
    <div className="rounded-xl border border-brand-500/30 bg-[#121222]/95 px-3.5 py-2.5 text-xs shadow-2xl backdrop-blur-xl min-w-[168px]">
      {title && (
        <div className="mb-1.5 flex items-center justify-between gap-4 border-b border-surface-border/80 pb-1.5 font-semibold text-white">
          <span className="truncate">{title}</span>
        </div>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => {
          const val = Number(entry.value ?? 0);
          const formatted = valueFormatter
            ? valueFormatter(val, entry)
            : Number.isFinite(val)
              ? val.toLocaleString()
              : String(entry.value ?? "—");
          return (
            <div key={`${entry.dataKey || entry.name}-${idx}`} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-2 text-slate-300">
                <span
                  className="h-2 w-2 rounded-full flex-shrink-0"
                  style={{ backgroundColor: entry.color || "#6366f1" }}
                />
                <span className="truncate">{entry.name || entry.dataKey}</span>
              </span>
              <span className="font-mono font-semibold tabular-nums text-white">
                {formatted}
              </span>
            </div>
          );
        })}
      </div>
      {subtitle && (
        <div className="mt-1.5 border-t border-surface-border/70 pt-1.5 text-[11px] text-slate-400">
          {subtitle}
        </div>
      )}
    </div>
  );
}
