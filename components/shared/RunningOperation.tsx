"use client";

import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * A backend operation that is genuinely still running.
 *
 * The brief's rule, kept literally: never invent a percentage and never invent
 * stages the backend does not report. What this shows is only what is actually
 * known — the name of the operation, that it is still going, and how long it
 * has been going. The elapsed counter is the honest substitute for a progress
 * bar: it proves the request is alive and lets the user judge for themselves
 * whether to keep waiting.
 *
 * `hint` appears once the wait stops being ordinary, so a fast run stays quiet
 * and a slow one explains itself.
 */
export function RunningOperation({
  label,
  elapsed,
  hint,
  slowAfter = 5,
  className,
  children,
}: {
  /** What the backend is doing, in the user's words. "Reading 12 sources…" */
  label: string;
  /** Seconds since the request started. */
  elapsed: number;
  /** Shown once `slowAfter` passes — why this one legitimately takes a while. */
  hint?: string;
  slowAfter?: number;
  className?: string;
  /** An escape hatch, e.g. "Go to the report without waiting". */
  children?: React.ReactNode;
}) {
  const slow = elapsed >= slowAfter;

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "glass flex flex-wrap items-start gap-3 rounded-md px-4 py-3",
        className
      )}
    >
      <Loader2
        size={15}
        className="mt-0.5 shrink-0 animate-spin text-conflict motion-reduce:animate-none"
      />
      <div className="min-w-0 flex-1">
        <p className="text-[13px] font-medium text-ink">
          <span className="text-conflict">● Processing</span> — {label}
          {elapsed > 0 && (
            <span className="num ml-2 font-mono text-[11px] font-normal text-faint">
              {formatElapsed(elapsed)}
            </span>
          )}
        </p>
        {slow && hint && (
          <p className="mt-0.5 text-[12px] leading-relaxed text-muted">{hint}</p>
        )}
      </div>
      {children && <div className="shrink-0">{children}</div>}
    </div>
  );
}

function formatElapsed(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const mins = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return `${mins}m ${String(rest).padStart(2, "0")}s`;
}
