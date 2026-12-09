"use client";

import { useState } from "react";
import { clsx } from "clsx";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Brain,
  CheckCircle2,
  Database,
  LayoutDashboard,
  Lightbulb,
  ShieldCheck,
  Sparkles,
  TrendingDown,
  Users,
} from "lucide-react";

type PreviewTab = "overview" | "shap" | "models";
type ScenarioKey = "high_risk" | "retained";

const SCENARIOS: Record<
  ScenarioKey,
  {
    label: string;
    subtitle: string;
    tierLabel: string;
    riskBand: string;
    riskClass: string;
    barClass: string;
    barWidth: string;
    recommendationCategory: string;
    recommendation: string;
    factors: Array<{
      feature: string;
      value: string;
      strengthPct: number;
      strengthLabel: string;
      direction: "risk" | "protect";
    }>;
  }
> = {
  high_risk: {
    label: "Month-to-Month · Fiber",
    subtitle: "Tenure: 4 mo · Payment: Electronic check · TechSupport: No",
    tierLabel: "Elevated Churn Risk Tier",
    riskBand: "High / Critical Band (≥ 50%)",
    riskClass: "risk-badge risk-badge-critical",
    barClass: "from-red-500 to-purple-500",
    barWidth: "78%",
    recommendationCategory: "Contract Upgrade & Auto-Pay Incentive",
    recommendation:
      "Prioritize 12-month contract migration offer and proactive onboarding check-in before next billing cycle.",
    factors: [
      { feature: "Contract", value: "Month-to-month", strengthPct: 88, strengthLabel: "Strong Risk Driver", direction: "risk" },
      { feature: "tenure", value: "4 months", strengthPct: 72, strengthLabel: "High Risk Driver", direction: "risk" },
      { feature: "InternetService", value: "Fiber optic", strengthPct: 58, strengthLabel: "Moderate Driver", direction: "risk" },
      { feature: "PaymentMethod", value: "Electronic check", strengthPct: 46, strengthLabel: "Moderate Driver", direction: "risk" },
      { feature: "TechSupport", value: "No", strengthPct: 34, strengthLabel: "Supporting Driver", direction: "risk" },
    ],
  },
  retained: {
    label: "Two-Year · Auto-Pay",
    subtitle: "Tenure: 46 mo · Payment: Bank transfer (automatic) · OnlineSecurity: Yes",
    tierLabel: "Healthy Retention Tier",
    riskBand: "Low Risk Band (< 30%)",
    riskClass: "risk-badge risk-badge-low",
    barClass: "from-emerald-500 to-cyan-500",
    barWidth: "18%",
    recommendationCategory: "Loyalty Recognition",
    recommendation:
      "Low churn risk — maintain standard engagement and highlight annual account loyalty benefits.",
    factors: [
      { feature: "Contract", value: "Two year", strengthPct: 86, strengthLabel: "Strong Protective", direction: "protect" },
      { feature: "tenure", value: "46 months", strengthPct: 74, strengthLabel: "Strong Protective", direction: "protect" },
      { feature: "PaymentMethod", value: "Bank transfer (automatic)", strengthPct: 52, strengthLabel: "Protective Factor", direction: "protect" },
      { feature: "OnlineSecurity", value: "Yes", strengthPct: 38, strengthLabel: "Protective Factor", direction: "protect" },
      { feature: "TechSupport", value: "Yes", strengthPct: 30, strengthLabel: "Supporting Protective", direction: "protect" },
    ],
  },
};

const SUPPORTED_MODELS = [
  {
    id: "xgboost",
    name: "XGBoost",
    family: "Gradient Boosted Trees",
    imbalance: "scale_pos_weight",
    explainability: "SHAP + Feature Importance",
    notes: "Captures non-linear interactions across tenure, contract, and billing features.",
  },
  {
    id: "gradient_boosting",
    name: "Gradient Boosting",
    family: "Scikit-Learn Ensemble",
    imbalance: "Balanced sample_weight",
    explainability: "SHAP + Feature Importance",
    notes: "Sequential boosting over engineered service ratios and encoded categoricals.",
  },
  {
    id: "random_forest",
    name: "Random Forest",
    family: "Bagged Decision Trees",
    imbalance: "class_weight='balanced'",
    explainability: "SHAP + Impurity Importance",
    notes: "Variance-reduced ensemble across stratified cross-validation folds.",
  },
  {
    id: "logistic_regression",
    name: "Logistic Regression",
    family: "Linear Classifier",
    imbalance: "class_weight='balanced'",
    explainability: "SHAP Linear / Kernel",
    notes: "Fast, well-calibrated linear baseline fit inside fold-isolated scalers.",
  },
  {
    id: "decision_tree",
    name: "Decision Tree",
    family: "Rule-Based Tree",
    imbalance: "class_weight='balanced'",
    explainability: "SHAP + Tree Splits",
    notes: "Transparent decision splits useful as an interpretable benchmark.",
  },
];

const RISK_TIERS = [
  {
    name: "Critical",
    range: "p ≥ 75%",
    dot: "bg-purple-400 shadow-[0_0_8px_rgba(168,85,247,0.75)]",
    badge: "risk-badge risk-badge-critical",
    action: "Immediate retention escalation",
  },
  {
    name: "High",
    range: "50% ≤ p < 75%",
    dot: "bg-red-400 shadow-[0_0_8px_rgba(239,68,68,0.65)]",
    badge: "risk-badge risk-badge-high",
    action: "Targeted pricing or contract outreach",
  },
  {
    name: "Medium",
    range: "30% ≤ p < 50%",
    dot: "bg-amber-400 shadow-[0_0_8px_rgba(245,158,11,0.65)]",
    badge: "risk-badge risk-badge-medium",
    action: "Proactive onboarding & feature nudges",
  },
  {
    name: "Low",
    range: "p < 30%",
    dot: "bg-emerald-400 shadow-[0_0_8px_rgba(16,185,129,0.65)]",
    badge: "risk-badge risk-badge-low",
    action: "Standard lifecycle engagement",
  },
];

/**
 * Interactive platform workspace preview below the landing hero.
 * Showcases ChurnSense AI's real capabilities, risk bands, SHAP factor interface,
 * and 5-algorithm training suite using illustrative sample profiles.
 */
export function InteractivePreview() {
  const [tab, setTab] = useState<PreviewTab>("overview");
  const [scenarioKey, setScenarioKey] = useState<ScenarioKey>("high_risk");
  const [activeModelId, setActiveModelId] = useState<string>("xgboost");

  const scenario = SCENARIOS[scenarioKey];
  const selectedModel =
    SUPPORTED_MODELS.find((m) => m.id === activeModelId) ?? SUPPORTED_MODELS[0];

  return (
    <div className="relative mx-auto max-w-6xl animate-slide-up">
      {/* Subtle aura behind preview window */}
      <div
        className="pointer-events-none absolute -inset-4 rounded-3xl opacity-30 blur-3xl"
        style={{
          background:
            "radial-gradient(ellipse at 25% 20%, rgba(99,102,241,0.35), transparent 60%), radial-gradient(ellipse at 78% 80%, rgba(6,182,212,0.25), transparent 60%)",
        }}
      />

      <div className="relative overflow-hidden rounded-2xl border border-surface-border bg-[#111120]/95 shadow-[0_24px_80px_rgba(0,0,0,0.65)] backdrop-blur-xl">
        {/* Browser Chrome + Interactive View Switcher */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-border bg-[#0d0d18]/90 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full bg-red-500/70" />
              <span className="h-2.5 w-2.5 rounded-full bg-amber-500/70" />
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500/70" />
            </div>
            <div className="hidden sm:flex items-center gap-2 rounded-lg border border-surface-border bg-surface px-3 py-1 text-[11px] font-mono text-slate-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              /dashboard/{tab === "overview" ? "" : tab === "shap" ? "predictions" : "models"}
            </div>
          </div>

          {/* Interactive Tabs */}
          <div className="flex items-center gap-1 rounded-xl border border-surface-border bg-surface p-1" role="tablist" aria-label="Platform preview views">
            {[
              { id: "overview" as const, label: "Workspace Overview" },
              { id: "shap" as const, label: "SHAP Explorer" },
              { id: "models" as const, label: "5-Model Suite" },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={tab === item.id}
                onClick={() => setTab(item.id)}
                className={clsx(
                  "rounded-lg px-3 py-1.5 text-xs font-medium transition-all",
                  tab === item.id
                    ? "bg-brand-600 text-white shadow-brand"
                    : "text-slate-400 hover:text-slate-200"
                )}
              >
                {item.label}
              </button>
            ))}
          </div>

          <span className="inline-flex items-center gap-1.5 rounded-full border border-brand-500/25 bg-brand-500/10 px-2.5 py-1 text-[11px] font-medium text-brand-300">
            <Sparkles className="h-3 w-3" />
            Interactive UI Preview
          </span>
        </div>

        {/* Workspace Shell */}
        <div className="grid grid-cols-1 lg:grid-cols-12">
          {/* Mini Sidebar matching live app navigation */}
          <aside className="hidden lg:col-span-3 lg:flex flex-col justify-between border-r border-surface-border bg-surface-card/70 p-4">
            <div className="space-y-1">
              <div className="mb-3 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                ChurnSense Workspace
              </div>
              {[
                { label: "Executive Dashboard", icon: LayoutDashboard, active: tab === "overview", onClick: () => setTab("overview") },
                { label: "Customers 360", icon: Users, active: false, onClick: () => setTab("shap") },
                { label: "Datasets & Validation", icon: Database, active: false, onClick: () => setTab("overview") },
                { label: "Model Training", icon: Brain, active: tab === "models", onClick: () => setTab("models") },
                { label: "Predictions & SHAP", icon: TrendingDown, active: tab === "shap", onClick: () => setTab("shap") },
                { label: "Exploratory Analytics", icon: BarChart3, active: false, onClick: () => setTab("overview") },
                { label: "Recommendations", icon: Lightbulb, active: false, onClick: () => setTab("shap") },
              ].map((nav) => {
                const Icon = nav.icon;
                return (
                  <button
                    key={nav.label}
                    type="button"
                    onClick={nav.onClick}
                    className={clsx(
                      "flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-xs font-medium transition-all",
                      nav.active
                        ? "border-l-2 border-brand-500 bg-gradient-to-r from-brand-500/20 to-accent/10 text-white"
                        : "text-slate-400 hover:bg-surface-hover hover:text-slate-200"
                    )}
                  >
                    <Icon className="h-3.5 w-3.5 flex-shrink-0" />
                    <span>{nav.label}</span>
                  </button>
                );
              })}
            </div>

            <div className="mt-6 rounded-xl border border-surface-border bg-surface/90 p-3">
              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span>Pipeline Safeguards</span>
                <span className="font-medium text-emerald-400">Active</span>
              </div>
              <div className="mt-1 text-xs font-semibold text-white">
                Fold-Isolated Preprocessing
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                Scalers, encoders &amp; SMOTE fit inside training folds only.
              </p>
            </div>
          </aside>

          {/* Interactive Main Canvas */}
          <div className="lg:col-span-9 p-5 sm:p-7 bg-surface/60">
            {tab === "overview" && (
              <div className="space-y-5 animate-fade-in">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold text-white">Executive Intelligence Workspace</div>
                    <div className="text-xs text-slate-400">
                      Organization-scoped KPIs, stratified risk segmentation, and model governance
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/25 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-medium text-cyan-300">
                    <Activity className="h-3 w-3" />
                    Connects to Live FastAPI + PostgreSQL
                  </span>
                </div>

                {/* Risk Category Architecture */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {RISK_TIERS.map((tier) => (
                    <div
                      key={tier.name}
                      className="rounded-xl border border-surface-border bg-surface-card/90 p-3.5 transition-all hover:border-brand-500/35 hover:-translate-y-0.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className={tier.badge}>
                          <span className={clsx("h-1.5 w-1.5 rounded-full", tier.dot)} />
                          {tier.name}
                        </span>
                        <span className="font-mono text-[11px] text-slate-400">{tier.range}</span>
                      </div>
                      <p className="mt-2.5 text-xs text-slate-300 leading-relaxed">{tier.action}</p>
                    </div>
                  ))}
                </div>

                {/* Feature & Analytics Architecture Cards */}
                <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                  <div className="md:col-span-7 rounded-xl border border-surface-border bg-surface-card/85 p-4">
                    <div className="mb-3 flex items-center justify-between">
                      <div>
                        <div className="text-xs font-semibold text-white">Engineered Feature Groups</div>
                        <div className="text-[11px] text-slate-400">Identical transforms used at training &amp; inference time</div>
                      </div>
                      <span className="rounded-md border border-brand-500/20 bg-brand-500/10 px-2 py-0.5 text-[11px] font-mono text-brand-300">
                        Joblib Bundle
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2.5 text-xs">
                      {[
                        { title: "Numeric Scaling", detail: "Median imputation + StandardScaler (tenure, MonthlyCharges, TotalCharges)" },
                        { title: "Categorical Encoding", detail: "OneHotEncoder with handle_unknown='ignore' across contracts & billing" },
                        { title: "Derived Signals", detail: "Charge-to-tenure ratios & service bundle counts engineered consistently" },
                        { title: "Leakage Guard", detail: "Identifier columns excluded prior to split & SHAP background sampling" },
                      ].map((item) => (
                        <div key={item.title} className="rounded-lg border border-surface-border/80 bg-surface/80 p-3">
                          <div className="font-medium text-white">{item.title}</div>
                          <div className="mt-1 text-[11px] leading-relaxed text-slate-400">{item.detail}</div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="md:col-span-5 rounded-xl border border-surface-border bg-surface-card/85 p-4 flex flex-col justify-between">
                    <div>
                      <div className="text-xs font-semibold text-white">Evaluation Metrics Tracked</div>
                      <div className="text-[11px] text-slate-400">Stored per split (5-fold CV &amp; held-out test)</div>
                    </div>
                    <div className="my-3 space-y-2">
                      {[
                        { name: "ROC-AUC", role: "Ranking discrimination across thresholds" },
                        { name: "PR-AUC", role: "Precision-Recall focus on minority churners" },
                        { name: "Precision & Recall", role: "False-positive vs missed-churn trade-off" },
                        { name: "F1 Score & Confusion Matrix", role: "Thresholded classification summary" },
                      ].map((metric) => (
                        <div key={metric.name} className="flex items-start justify-between gap-3 rounded-lg border border-surface-border/70 bg-surface/70 px-3 py-2">
                          <span className="text-xs font-semibold text-brand-300 whitespace-nowrap">{metric.name}</span>
                          <span className="text-right text-[11px] text-slate-400">{metric.role}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {tab === "shap" && (
              <div className="space-y-5 animate-fade-in">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-semibold text-white">Sample Profile SHAP Explorer (Illustrative)</div>
                    <div className="text-xs text-slate-400">
                      Switch profiles to preview how ChurnSense AI explains risk drivers vs protective factors
                    </div>
                  </div>
                  <div className="flex gap-1.5 rounded-xl border border-surface-border bg-surface p-1">
                    {(["high_risk", "retained"] as const).map((key) => (
                      <button
                        key={key}
                        type="button"
                        onClick={() => setScenarioKey(key)}
                        className={clsx(
                          "rounded-lg px-3 py-1.5 text-xs font-medium transition-all",
                          scenarioKey === key
                            ? "bg-brand-600 text-white shadow-brand"
                            : "text-slate-400 hover:text-white"
                        )}
                      >
                        {SCENARIOS[key].label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                  <div className="md:col-span-5 rounded-xl border border-surface-border bg-surface-card/90 p-4 flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium text-slate-300">Illustrative Risk Band</span>
                        <span className={scenario.riskClass}>{scenario.tierLabel}</span>
                      </div>
                      <div className="mt-4 text-lg font-bold text-white">{scenario.riskBand}</div>
                      <p className="mt-1 text-xs text-slate-400">{scenario.subtitle}</p>
                      <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-surface-border">
                        <div
                          className={clsx("h-full rounded-full bg-gradient-to-r transition-all duration-500", scenario.barClass)}
                          style={{ width: scenario.barWidth }}
                        />
                      </div>
                    </div>
                    <div className="mt-4 rounded-xl border border-amber-500/20 bg-amber-500/5 p-3">
                      <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-400">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        {scenario.recommendationCategory}
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-slate-300">{scenario.recommendation}</p>
                    </div>
                  </div>

                  <div className="md:col-span-7 rounded-xl border border-surface-border bg-surface-card/90 p-4">
                    <div className="mb-3 flex items-center justify-between">
                      <span className="text-xs font-semibold text-white">Original Input Values + SHAP Direction</span>
                      <span className="text-[11px] text-slate-400 font-mono">Training background baseline</span>
                    </div>
                    <div className="space-y-3">
                      {scenario.factors.map((f) => {
                        const isRisk = f.direction === "risk";
                        return (
                          <div key={f.feature} className="space-y-1">
                            <div className="flex items-center justify-between gap-2 text-xs">
                              <span className="truncate text-slate-200">
                                <span className="font-medium">{f.feature}:</span>{" "}
                                <span className="font-mono text-slate-400">{f.value}</span>
                              </span>
                              <span className={clsx("text-[11px] font-medium whitespace-nowrap", isRisk ? "text-red-400" : "text-emerald-400")}>
                                {isRisk ? "↑ " : "↓ "}
                                {f.strengthLabel}
                              </span>
                            </div>
                            <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-border">
                              <div
                                className={clsx(
                                  "h-full rounded-full transition-all duration-500",
                                  isRisk ? "bg-gradient-to-r from-red-500 to-amber-500" : "bg-gradient-to-r from-emerald-500 to-cyan-500"
                                )}
                                style={{ width: `${f.strengthPct}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {tab === "models" && (
              <div className="space-y-4 animate-fade-in">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold text-white">5-Algorithm Training &amp; Selection Architecture</div>
                    <div className="text-xs text-slate-400">Select an algorithm below to inspect how ChurnSense AI trains and explains it</div>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] text-emerald-400">
                    <ShieldCheck className="h-3 w-3" /> CV-Only Model Selection
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
                  {SUPPORTED_MODELS.map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setActiveModelId(m.id)}
                      className={clsx(
                        "rounded-xl border p-3 text-left transition-all",
                        activeModelId === m.id
                          ? "border-brand-500 bg-brand-500/15 text-white shadow-brand"
                          : "border-surface-border bg-surface-card/80 text-slate-400 hover:border-brand-500/40 hover:text-slate-200"
                      )}
                    >
                      <div className="text-xs font-semibold truncate">{m.name}</div>
                      <div className="mt-1 text-[11px] opacity-75 truncate">{m.family}</div>
                    </button>
                  ))}
                </div>

                <div className="rounded-xl border border-surface-border bg-surface-card/90 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <div>
                      <div className="text-sm font-semibold text-white">{selectedModel.name}</div>
                      <div className="text-xs text-slate-400">{selectedModel.family}</div>
                    </div>
                    <span className="risk-badge risk-badge-low">
                      <CheckCircle2 className="h-3 w-3" /> Supported in /api/v1/models/train
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed mb-3">{selectedModel.notes}</p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                    <div className="rounded-lg border border-surface-border bg-surface px-3 py-2">
                      <span className="text-slate-500">Imbalance Strategy: </span>
                      <span className="font-mono text-brand-300">{selectedModel.imbalance}</span>
                    </div>
                    <div className="rounded-lg border border-surface-border bg-surface px-3 py-2">
                      <span className="text-slate-500">Explainability: </span>
                      <span className="font-mono text-cyan-300">{selectedModel.explainability}</span>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
