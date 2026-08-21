import { cn } from "@/lib/utils";

/**
 * Placeholder shapes that stand in for content while it loads.
 *
 * The rule everywhere below: a skeleton must have the same footprint as the
 * thing it replaces. A skeleton that is the wrong size is worse than a spinner,
 * because the page visibly jumps when the real content lands.
 */
export function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden
      className={cn(
        "relative overflow-hidden bg-skeleton",
        // The sweep is the only motion; it stops entirely under reduced motion,
        // leaving a plain block rather than a pulsing one. Both the base and
        // the sweep are theme tokens — a white sweep on a dark base reads as a
        // flash rather than as light moving across a surface.
        "after:absolute after:inset-0 after:animate-shimmer after:bg-gradient-to-r",
        "after:from-transparent after:via-skeleton-sweep after:to-transparent",
        "motion-reduce:after:hidden",
        className
      )}
      {...props}
    />
  );
}

/** A line of text. `w` is a Tailwind width class so lines can be ragged. */
export function SkeletonText({
  lines = 1,
  className,
}: {
  lines?: number;
  className?: string;
}) {
  const widths = ["w-full", "w-11/12", "w-4/5", "w-2/3"];
  return (
    <div className={cn("space-y-1.5", className)}>
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton
          key={i}
          className={cn("h-3", widths[i % widths.length])}
        />
      ))}
    </div>
  );
}

/** Matches `JobCard`'s footprint so the hub grid does not reflow. */
export function SkeletonJobCard() {
  return (
    <div className="glass flex flex-col rounded-xl p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-1.5">
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-3 w-1/2" />
        </div>
        <Skeleton className="h-5 w-16" />
      </div>
      <div className="mt-3 space-y-1.5">
        <Skeleton className="h-2.5 w-20" />
        <Skeleton className="h-1.5 w-full" />
      </div>
      <div className="mt-3 flex gap-3">
        <Skeleton className="h-3 w-10" />
        <Skeleton className="ml-auto h-3 w-14" />
      </div>
      <div className="mt-3 flex items-center justify-between border-t border-[var(--glass-border-soft)] pt-3">
        <Skeleton className="h-3 w-28" />
        <Skeleton className="h-3 w-12" />
      </div>
    </div>
  );
}

/** A bordered panel with a header strip, matching `Card`. */
export function SkeletonCard({
  bodyLines = 3,
  className,
}: {
  bodyLines?: number;
  className?: string;
}) {
  return (
    <div className={cn("glass rounded-xl", className)}>
      <div className="border-b border-[var(--glass-border-soft)] px-4 py-2.5">
        <Skeleton className="h-3.5 w-40" />
      </div>
      <div className="px-4 py-3">
        <SkeletonText lines={bodyLines} />
      </div>
    </div>
  );
}

/** Reserves a chart's box so the dashboard grid holds its shape. */
export function SkeletonChart({ height = 200 }: { height?: number }) {
  return (
    <div className="glass rounded-xl">
      <div className="border-b border-[var(--glass-border-soft)] px-4 py-2.5">
        <Skeleton className="h-3.5 w-32" />
      </div>
      <div className="px-4 py-3">
        <Skeleton className="w-full" style={{ height }} />
      </div>
    </div>
  );
}

export function SkeletonTableRows({
  rows = 6,
  cols = 4,
}: {
  rows?: number;
  cols?: number;
}) {
  return (
    <div className="divide-y divide-[var(--glass-border-soft)]">
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="flex items-center gap-4 px-4 py-2.5">
          {Array.from({ length: cols }).map((_, c) => (
            <Skeleton
              key={c}
              className={cn("h-3", c === 0 ? "w-1/3" : "flex-1")}
            />
          ))}
        </div>
      ))}
    </div>
  );
}
