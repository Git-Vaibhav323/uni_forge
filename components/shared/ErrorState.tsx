"use client";

import { AlertTriangle, RefreshCw, WifiOff } from "lucide-react";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";

/**
 * What went wrong, in words, with a way out.
 *
 * The rule from the brief: "Error 500" is not an error state. The user gets a
 * sentence about what failed and what to do; the raw status and server body
 * stay in a collapsed details block for whoever is debugging, which is also
 * what makes it possible to tell a frontend problem from a backend one without
 * opening devtools.
 */
export function ErrorState({
  title,
  error,
  onRetry,
  retryLabel = "Try again",
  compact = false,
}: {
  title?: string;
  error: unknown;
  onRetry?: () => void;
  retryLabel?: string;
  compact?: boolean;
}) {
  const api = error instanceof ApiError ? error : undefined;
  const message =
    api?.message ??
    (error instanceof Error ? error.message : String(error ?? "Unknown error"));

  const offline = api?.offline ?? false;
  const Icon = offline ? WifiOff : AlertTriangle;

  const heading =
    title ??
    (offline
      ? "You're offline"
      : api?.timedOut
      ? "That took too long"
      : "Something didn't load");

  const hint = offline
    ? "Reconnect and try again — nothing was lost."
    : api?.timedOut
    ? "The workspace API is still working or has stalled. Retrying is safe for anything you were reading."
    : api?.status && api.status >= 500
    ? "This is a backend failure, not a problem with your browser."
    : undefined;

  return (
    <div
      role="alert"
      className={cn(
        "rounded-xl border backdrop-blur-md",
        "border-[rgb(var(--glow-conflict)/0.3)] bg-[rgb(var(--glow-conflict)/0.08)]",
        compact
          ? "flex flex-wrap items-start gap-2.5 px-3 py-2.5"
          : "flex flex-wrap items-start gap-3 px-4 py-3.5"
      )}
    >
      <Icon size={16} className="mt-0.5 shrink-0 text-conflict" />
      <div className="min-w-0 flex-1">
        <p className="text-[13px] font-medium text-ink">{heading}</p>
        <p className="mt-0.5 text-[12px] leading-relaxed text-muted">{message}</p>
        {hint && <p className="mt-1 text-[12px] text-muted">{hint}</p>}
        {api?.detail && api.detail !== message && (
          <details className="mt-1.5">
            <summary className="cursor-pointer font-mono text-[11px] text-faint hover:text-muted">
              Technical detail
            </summary>
            <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px] text-faint">
              {api.status ? `HTTP ${api.status}\n` : ""}
              {api.detail}
            </pre>
          </details>
        )}
      </div>
      {onRetry && (
        <Button
          variant="secondary"
          size="sm"
          onClick={onRetry}
          icon={<RefreshCw size={13} />}
          className="shrink-0"
        >
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
