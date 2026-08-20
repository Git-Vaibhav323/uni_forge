"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowLeft, Menu } from "lucide-react";
import { apiMode } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * The application header.
 *
 * It carries location, not decoration: where you are, how to get back, and
 * which store the desk is talking to. Inside a job the workspace header takes
 * over identity and actions, so this bar deliberately stays thin there rather
 * than competing with it.
 *
 * `sticky` rather than `fixed` — no layout offset to maintain, and the stage
 * below scrolls under it naturally.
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

  return (
    <header
      className={cn(
        "sticky top-0 z-40 flex h-11 shrink-0 items-center gap-2 border-b border-line",
        "bg-panel/90 px-3 backdrop-blur-sm sm:px-5"
      )}
    >
      <button
        type="button"
        onClick={onOpenNav}
        aria-label="Open navigation"
        className="-ml-1 rounded p-1.5 text-muted transition-colors duration-micro hover:bg-hover hover:text-ink lg:hidden"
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
          className="hidden items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.12em] text-faint sm:inline-flex"
          title={
            apiMode === "mock"
              ? "No backend connected — reading the local mock drawer"
              : "Connected to the workspace API"
          }
        >
          <span
            aria-hidden
            className={cn(
              "h-1.5 w-1.5 rounded-full",
              apiMode === "mock" ? "bg-review" : "bg-verified"
            )}
          />
          {apiMode === "mock" ? "Mock" : "Live"}
        </span>
      </div>
    </header>
  );
}
