"use client";

import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * A page-level, unmissable "this is working" state.
 *
 * Used anywhere a backend operation that used to leave the screen looking
 * frozen — a review decision, a report print — now needs to say so instead.
 * It sits above everything (including the shell's own nav/sidebar) so there
 * is no way to read the app as idle while it is actually mid-request, and it
 * blocks interaction with the page underneath so a second click cannot fire
 * a second request.
 *
 * Deliberately indeterminate, same reasoning as `GenerationLoader`: neither a
 * review decision nor a report print has a real progress percentage to show,
 * so this shows that work is happening and how long it has taken, not a bar
 * that implies a distance to travel it cannot honestly measure.
 */
export function FullScreenLoader({
  label,
  detail,
  elapsed,
  className,
}: {
  /** What is happening — "Recording your decision…", "Generating report…". */
  label: string;
  detail?: string;
  /** Seconds elapsed, shown once it stops feeling instant. */
  elapsed?: number;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className={cn(
        "fixed inset-0 z-[100] flex items-center justify-center p-4",
        "bg-[rgb(var(--bg)/0.72)] backdrop-blur-[2px]",
        className
      )}
    >
      <div className="glass-panel flex w-full max-w-[22rem] flex-col items-center gap-3 rounded-xl px-6 py-7 text-center sm:max-w-sm">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-accent-soft text-accent">
          <Loader2 size={20} className="animate-spin" />
        </span>
        <div className="min-w-0">
          <p className="flex flex-wrap items-baseline justify-center gap-x-2 gap-y-0.5 text-[14px] font-medium text-ink">
            <span>{label}</span>
            {typeof elapsed === "number" && elapsed > 0 && (
              <span className="num font-mono text-[11px] font-normal text-faint">
                {formatElapsed(elapsed)}
              </span>
            )}
          </p>
          {detail && (
            <p className="mt-1 text-[12px] leading-relaxed text-muted">{detail}</p>
          )}
        </div>

        {/* Indeterminate sweep — never implies a percentage. */}
        <div className="glass-input relative mt-1 h-1 w-full max-w-[14rem] overflow-hidden rounded-full">
          <div className="absolute inset-y-0 w-1/3 animate-indeterminate-bar bg-accent" />
        </div>
      </div>
    </div>
  );
}

function formatElapsed(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const mins = Math.floor(seconds / 60);
  return `${mins}m ${String(seconds % 60).padStart(2, "0")}s`;
}
