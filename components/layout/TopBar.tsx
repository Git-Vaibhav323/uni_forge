"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowLeft, Menu } from "lucide-react";
import { apiMode } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * The application header — a floating glass bar rather than an edge-to-edge
 * strip, matching the Sidebar's elevated treatment so the two read as one
 * floating shell around the content.
 *
 * It carries location, not decoration: where you are, how to get back, and
 * which store the desk is talking to. Inside a job the workspace header takes
 * over identity and actions, so this bar deliberately stays thin there rather
 * than competing with it.
 */
export function TopBar({ onOpenNav }: { onOpenNav: () => void }) {
  const pathname = usePathname() ?? "";
  const inJob = pathname.startsWith("/projects/") && pathname !== "/projects/new";

  const crumb = inJob
    ? "Workspace"
    : pathname === "/projects/new"
    ? "New job"
    : pathname.startsWith("/settings")
    ? "Connection"
    : "Jobs";

  const live = apiMode !== "mock";

  return (
    <header
      className={cn(
        "glass-panel sticky top-3 z-40 mx-3 flex h-11 shrink-0 items-center gap-2 rounded-lg",
        "px-3 sm:px-5"
      )}
    >
      <button
        type="button"
        onClick={onOpenNav}
        aria-label="Open navigation"
        className="-ml-1 rounded-lg p-1.5 text-muted transition-colors duration-micro hover:bg-[var(--glass-bg-2)] hover:text-ink lg:hidden"
      >
        <Menu size={16} />
      </button>

      {inJob ? (
        <Link
          href="/"
          prefetch
          className="group inline-flex items-center gap-1.5 rounded px-1 py-1 text-[12px] text-muted transition-colors duration-micro hover:text-ink"
        >
          <ArrowLeft
            size={13}
            className="transition-transform duration-micro ease-forge group-hover:-translate-x-0.5"
          />
          Jobs
        </Link>
      ) : (
        <span className="text-[12px] font-medium text-ink">{crumb}</span>
      )}

      {inJob && (
        <>
          <span aria-hidden className="text-faint">
            /
          </span>
          <span className="truncate text-[12px] font-medium text-ink">
            {crumb}
          </span>
        </>
      )}

      <div className="ml-auto flex items-center gap-3">
        <span
          className={cn(
            "hidden items-center gap-1.5 rounded border px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.12em] sm:inline-flex",
            live
              ? "border-verified/30 bg-verified-soft text-verified"
              : "border-review/30 bg-review-soft text-review"
          )}
          title={
            live
              ? "Connected to the workspace API"
              : "No backend connected — reading the local mock drawer"
          }
        >
          {/* A quiet breathing dot, not a glow — proves the indicator is a
              live system status rather than a static decoration, without a
              blurred halo. Freezes under prefers-reduced-motion globally. */}
          <span
            aria-hidden
            className={cn(
              "h-1.5 w-1.5 shrink-0 animate-pulse-soft rounded-full",
              live ? "bg-verified" : "bg-review"
            )}
          />
          {live ? "Live" : "Mock"}
        </span>
      </div>
    </header>
  );
}
