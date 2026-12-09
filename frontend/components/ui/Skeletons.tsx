"use client";

import { clsx } from "clsx";

/**
 * Reusable shimmer skeleton building blocks matching ChurnSense AI's dark navy glass surfaces.
 */

export function KpiGridSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="stat-card space-y-4">
          <div className="flex items-center justify-between">
            <div className="skeleton h-9 w-9 rounded-lg" />
            <div className="skeleton h-4 w-16 rounded-full" />
          </div>
          <div className="space-y-2">
            <div className="skeleton h-8 w-24 rounded-lg" />
            <div className="skeleton h-4 w-32 rounded" />
            <div className="skeleton h-3 w-40 rounded" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function ModelStripSkeleton() {
  return (
    <div className="glass-card space-y-5">
      <div className="flex items-center justify-between">
        <div className="space-y-2">
          <div className="skeleton h-4 w-44 rounded" />
          <div className="skeleton h-3 w-32 rounded" />
        </div>
        <div className="skeleton h-6 w-20 rounded-full" />
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4">
        {Array.from({ length: 5 }).map((_, idx) => (
          <div key={idx} className="rounded-xl bg-surface p-4 border border-surface-border space-y-2.5">
            <div className="skeleton h-4 w-4 mx-auto rounded" />
            <div className="skeleton h-6 w-16 mx-auto rounded" />
            <div className="skeleton h-3 w-14 mx-auto rounded" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function ChartCardSkeleton({
  height = "h-56",
  className,
}: {
  height?: string;
  className?: string;
}) {
  return (
    <div className={clsx("glass-card space-y-5", className)}>
      <div className="flex items-center justify-between">
        <div className="space-y-2">
          <div className="skeleton h-4 w-44 rounded" />
          <div className="skeleton h-3 w-56 rounded" />
        </div>
        <div className="skeleton h-6 w-16 rounded-lg" />
      </div>
      <div className={clsx("skeleton w-full rounded-xl", height)} />
    </div>
  );
}

export function TableCardSkeleton({ rows = 5, cols = 6 }: { rows?: number; cols?: number }) {
  return (
    <div className="p-6 space-y-3">
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="grid gap-4" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
          {Array.from({ length: cols }).map((__, c) => (
            <div key={c} className="skeleton h-4 rounded" />
          ))}
        </div>
      ))}
    </div>
  );
}
