"use client";

import { FileOutput } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * The report-generation state.
 *
 * The brief asks for a staged loader — "Preparing verified data → Building
 * report → Running QA" — *only where the stages are real*. They are not: the
 * backend exposes a single `POST /outputs` and returns when the artifact
 * exists. There is no progress channel and no intermediate status to read.
 *
 * So this shows what is true instead: that generation is running, what it is
 * doing in aggregate, and how long it has taken. Inventing four checkmarks
 * that tick on a timer would be exactly the fabricated progress §36 forbids —
 * and on a job that fails at second three, a fake "QA passed" would be a lie
 * the user acts on.
 *
 * The indeterminate bar is a sweep, not a fill: it never implies a percentage.
 */
export function GenerationLoader({
  elapsed,
  className,
}: {
  elapsed: number;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("glass rounded-md px-4 py-3.5", className)}
    >
      <div className="flex items-start gap-3">
        <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded bg-conflict-soft text-conflict">
          <FileOutput size={14} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="flex items-baseline gap-2 text-[13px] font-medium text-ink">
            <span className="inline-flex items-center gap-1 text-conflict">
              ● Processing
            </span>
            <span className="text-ink">— generating report</span>
            <span className="num font-mono text-[11px] font-normal text-faint">
              {formatElapsed(elapsed)}
            </span>
          </p>
          <p className="mt-0.5 text-[12px] leading-relaxed text-muted">
            ForgeData is re-deriving every publishable field, checking each one
            carries a citation, and writing the artifact. A catalog job checks a
            thousand rows.
          </p>

          {/* Indeterminate: a band travelling across the track, with no end
              state, because the duration is genuinely unknown. */}
          <div className="glass-input relative mt-2.5 h-1 overflow-hidden rounded-full">
            <div className="absolute inset-y-0 w-1/3 animate-indeterminate-bar bg-conflict" />
          </div>
        </div>
      </div>
    </div>
  );
}

function formatElapsed(seconds: number): string {
  if (seconds <= 0) return "";
  if (seconds < 60) return `${seconds}s`;
  const mins = Math.floor(seconds / 60);
  return `${mins}m ${String(seconds % 60).padStart(2, "0")}s`;
}
