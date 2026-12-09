import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import {
  ArrowRight,
  Brain,
  Database,
  GitBranch,
  Lightbulb,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";
import { InteractivePreview } from "@/components/landing/InteractivePreview";

export const metadata: Metadata = {
  title: "ChurnSense AI — AI-Powered Customer Churn Intelligence",
  description:
    "Predict customer churn before it happens. Understand why customers leave. Take personalized retention action with AI-powered intelligence.",
};

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Ingest & Validate CSV",
    icon: Database,
    accent: "text-brand-400 bg-brand-500/10 border-brand-500/20",
    description:
      "Upload customer datasets with automated column type inference, duplicate detection, missing-value profiling, and quality scoring.",
    badge: "Schema & Quality Gate",
  },
  {
    step: "02",
    title: "Leak-Free CV Training",
    icon: GitBranch,
    accent: "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
    description:
      "Reserve a stratified held-out test split first, then run 5-fold cross-validation fitting scaling, encoding, and class balancing inside each fold.",
    badge: "5 Algorithms Benchmarked",
  },
  {
    step: "03",
    title: "SHAP Explainability",
    icon: Brain,
    accent: "text-purple-400 bg-purple-500/10 border-purple-500/20",
    description:
      "Explain individual and batch predictions with SHAP attributions calibrated against real training background samples and original feature values.",
    badge: "Transparent Attribution",
  },
  {
    step: "04",
    title: "Retention Playbooks",
    icon: Lightbulb,
    accent: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20",
    description:
      "Translate risk bands into targeted retention actions, track feature importances, and inspect organization-isolated analytics trends.",
    badge: "Actionable Operations",
  },
];

export default function LandingPage() {
  return (
    <main className="relative min-h-screen bg-surface overflow-x-hidden">
      {/* Subtle architectural grid overlay */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 opacity-[0.04]"
        style={{
          backgroundImage:
            "linear-gradient(to right, #818cf8 1px, transparent 1px), linear-gradient(to bottom, #818cf8 1px, transparent 1px)",
          backgroundSize: "64px 64px",
        }}
      />

      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 border-b border-surface-border bg-surface/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-8">
          <Link href="/" className="flex items-center gap-3 group">
            <Image
              src="/logo.png"
              alt="ChurnSense AI"
              width={36}
              height={36}
              className="w-9 h-9 rounded-xl object-contain shadow-brand transition-transform duration-200 group-hover:scale-105"
              priority
            />
            <span className="text-white font-bold text-base sm:text-lg tracking-tight">
              ChurnSense AI
            </span>
          </Link>

          <div className="hidden md:flex items-center gap-6 text-sm text-slate-400">
            <a href="#preview" className="hover:text-white transition-colors">
              Platform Preview
            </a>
            <a href="#workflow" className="hover:text-white transition-colors">
              AI Workflow
            </a>
            <a href="#capabilities" className="hover:text-white transition-colors">
              Capabilities
            </a>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            <Link href="/login" className="btn-secondary text-xs sm:text-sm py-2 px-3.5 sm:px-4">
              Sign In
            </Link>
            <Link href="/register" className="btn-primary text-xs sm:text-sm py-2 px-3.5 sm:px-4">
              Get Started
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative pt-28 pb-16 sm:pt-36 sm:pb-20 px-4 sm:px-8">
        {/* Gradient orbs */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-16 left-1/4 w-96 h-96 rounded-full opacity-15 blur-3xl animate-float-slow"
          style={{ background: "radial-gradient(circle, #6366f1, transparent)" }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-36 right-1/4 w-80 h-80 rounded-full opacity-15 blur-3xl animate-float-slow"
          style={{
            background: "radial-gradient(circle, #06b6d4, transparent)",
            animationDelay: "1.5s",
          }}
        />

        <div className="relative max-w-5xl mx-auto text-center animate-fade-in">
          <div className="inline-flex items-center gap-2 rounded-full border border-brand-500/30 bg-brand-500/10 px-4 py-1.5 text-xs font-medium text-brand-300 mb-7 shadow-glow-sm">
            <span className="w-1.5 h-1.5 rounded-full bg-brand-400 animate-pulse-slow" />
            AI-Powered Churn Intelligence Platform
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold text-white leading-[1.1] tracking-tight mb-6">
            Stop Losing Customers
            <br />
            <span className="text-gradient">Before It&apos;s Too Late</span>
          </h1>

          <p className="text-base sm:text-xl text-slate-400 max-w-3xl mx-auto mb-9 leading-relaxed">
            ChurnSense AI identifies at-risk customers, explains <em>why</em> they&apos;re likely to leave,
            and delivers personalized retention recommendations — built on leak-free cross-validation and SHAP interpretability.
          </p>

          <div className="flex items-center justify-center gap-3.5 sm:gap-4 flex-wrap">
            <Link href="/register" className="btn-primary text-sm sm:text-base px-6 sm:px-8 py-3">
              Start Analyzing Free
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link href="/login" className="btn-secondary text-sm sm:text-base px-6 sm:px-8 py-3">
              Open Live Workspace
            </Link>
          </div>
        </div>
      </section>

      {/* Interactive Dashboard Preview */}
      <section id="preview" className="relative px-4 sm:px-8 pb-24">
        <div className="mx-auto max-w-6xl mb-6 text-center">
          <p className="text-xs font-semibold uppercase tracking-widest text-brand-400 mb-2">
            Inside the Platform
          </p>
          <h2 className="text-2xl sm:text-3xl font-bold text-white">
            Explore Predictions, SHAP Drivers &amp; Model Suites
          </h2>
        </div>
        <InteractivePreview />
      </section>

      {/* AI Churn Prediction Workflow */}
      <section id="workflow" className="px-4 sm:px-8 pb-24 max-w-6xl mx-auto">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/25 bg-cyan-500/10 px-3.5 py-1 text-xs font-medium text-cyan-300 mb-4">
            <Sparkles className="w-3.5 h-3.5" />
            End-to-End ML Pipeline
          </div>
          <h2 className="text-2xl sm:text-3xl font-bold text-white mb-3">
            How the AI Churn Prediction Workflow Operates
          </h2>
          <p className="text-sm sm:text-base text-slate-400 leading-relaxed">
            Every training run follows reproducible ML engineering safeguards from CSV validation through SHAP explanation.
          </p>
        </div>

        <div className="relative grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {WORKFLOW_STEPS.map((item, idx) => {
            const Icon = item.icon;
            return (
              <div
                key={item.step}
                className="glass-card-interactive flex flex-col justify-between animate-slide-up"
                style={{ animationDelay: `${idx * 80}ms` }}
              >
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <div className={`p-2.5 rounded-xl border ${item.accent}`}>
                      <Icon className="w-5 h-5" />
                    </div>
                    <span className="font-mono text-xs font-semibold text-slate-500">
                      STEP {item.step}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-white mb-2">{item.title}</h3>
                  <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
                    {item.description}
                  </p>
                </div>
                <div className="mt-5 pt-3 border-t border-surface-border/70 flex items-center justify-between text-[11px] text-slate-400">
                  <span>{item.badge}</span>
                  <ShieldCheck className="w-3.5 h-3.5 text-brand-400" />
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Core Feature Cards */}
      <section id="capabilities" className="px-4 sm:px-8 pb-24 max-w-6xl mx-auto">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[
            {
              icon: Target,
              tone: "text-brand-400 bg-brand-500/10 border-brand-500/20",
              title: "Predict Churn Risk",
              desc: "Train Logistic Regression, Decision Tree, Random Forest, Gradient Boosting, and XGBoost. Evaluate ROC-AUC, PR-AUC, Precision, Recall, and F1.",
            },
            {
              icon: Brain,
              tone: "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
              title: "Understand Why",
              desc: "SHAP-based explainability reveals which customer behaviors increase or reduce risk using real training background distributions.",
            },
            {
              icon: Lightbulb,
              tone: "text-amber-400 bg-amber-500/10 border-amber-500/20",
              title: "Act with Recommendations",
              desc: "Receive personalized, explainable retention recommendations tailored to each customer's risk drivers and profile.",
            },
          ].map((f, idx) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="glass-card-interactive animate-slide-up"
                style={{ animationDelay: `${idx * 90}ms` }}
              >
                <div className={`inline-flex p-3 rounded-xl border mb-4 ${f.tone}`}>
                  <Icon className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-semibold text-white mb-2">{f.title}</h3>
                <p className="text-sm text-slate-400 leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Platform Specifications */}
      <section className="px-4 sm:px-8 pb-24 max-w-6xl mx-auto">
        <div className="glass-card">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8 text-center">
            {[
              { label: "Benchmarked Algorithms", value: "5" },
              { label: "Explainability Engine", value: "SHAP" },
              { label: "Retention Playbooks", value: "6" },
              { label: "REST API Endpoints", value: "29" },
            ].map((s) => (
              <div key={s.label}>
                <div className="text-3xl sm:text-4xl font-extrabold text-gradient mb-1">{s.value}</div>
                <div className="text-xs sm:text-sm text-slate-400">{s.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-surface-border px-4 sm:px-8 py-8 text-center text-xs text-slate-500">
        <p>© 2026 ChurnSense AI · Built by Swaraj Karle · College Software Engineering Project</p>
        <p className="mt-1">
          Open-source libraries used under their respective licenses.{" "}
          <Link href="/login" className="text-brand-400 hover:underline">
            View Attributions
          </Link>
        </p>
      </footer>
    </main>
  );
}
