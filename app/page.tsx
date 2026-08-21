"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FolderOpen, Plus } from "lucide-react";
import * as api from "@/lib/api";
import { ApiError } from "@/lib/api";
import type { Project } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorState } from "@/components/shared/ErrorState";
import { SkeletonJobCard } from "@/components/ui/Skeleton";
import { FilterTabs } from "@/components/ui/FilterTabs";
import { JobCard } from "@/components/jobs/JobCard";
import { gsap, prefersReducedMotion } from "@/lib/motion";

type Filter = "all" | "open" | "generated" | "blocked";

const FILTERS: { id: Filter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "open", label: "Open" },
  { id: "generated", label: "Generated" },
  { id: "blocked", label: "Blocked" },
];

function isGenerated(p: Project): boolean {
  return p.status === "generated" || p.status === "completed";
}

function isBlocked(p: Project): boolean {
  return p.conflictsCount > 0 || p.pendingApprovalsCount > 0;
}

/**
 * Jobs hub.
 *
 * A card grid, not a spreadsheet. Clicking a job resumes it where it stalled;
 * a finished job opens straight onto its report.
 */
export default function JobsHubPage() {
  const [projects, setProjects] = useState<Project[]>();
  const [error, setError] = useState<unknown>();
  const [filter, setFilter] = useState<Filter>("all");
  const [tick, setTick] = useState(0);
  const gridRef = useRef<HTMLDivElement>(null);

  // A short crossfade of the result set when the filter changes — the tabs'
  // own sliding pill already animates; this is the higher-value motion the
  // brief actually asks for (the content changing, not just the indicator).
  useEffect(() => {
    const el = gridRef.current;
    if (!el || prefersReducedMotion()) return;
    gsap.fromTo(
      el,
      { opacity: 0, y: 6 },
      { opacity: 1, y: 0, duration: 0.28, ease: "power2.out" }
    );
  }, [filter]);

  useEffect(() => {
    let cancelled = false;
    setError(undefined);
    api
      .listProjects()
      .then((list) => {
        if (!cancelled) setProjects(list);
      })
      // Without this the hub sat on "Loading jobs…" forever whenever the API
      // was down — the single most convincing way to look frozen.
      .catch((err) => {
        if (!cancelled) setError(err ?? new ApiError({ message: "Unknown error" }));
      });
    return () => {
      cancelled = true;
    };
  }, [tick]);

  const retry = useCallback(() => setTick((t) => t + 1), []);

  const counts = useMemo(() => {
    const list = projects ?? [];
    return {
      all: list.length,
      open: list.filter((p) => !isGenerated(p)).length,
      generated: list.filter(isGenerated).length,
      blocked: list.filter(isBlocked).length,
    };
  }, [projects]);

  const visible = useMemo(() => {
    const list = projects ?? [];
    switch (filter) {
      case "open":
        return list.filter((p) => !isGenerated(p));
      case "generated":
        return list.filter(isGenerated);
      case "blocked":
        return list.filter(isBlocked);
      default:
        return list;
    }
  }, [projects, filter]);

  return (
    // Documentary palette, scoped to this page only: reassigning --accent /
    // --glow-accent to the doc-teal tokens retints the shared Button/FilterTabs
    // primitives for this screen without touching their global default (the
    // rest of the app keeps the orange accent) or the components themselves.
    <div
      className="min-h-full bg-doc-paper px-4 py-6 sm:px-6"
      style={{ "--accent": "var(--doc-teal)", "--glow-accent": "var(--doc-teal)" } as React.CSSProperties}
    >
      <header className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.015em] text-doc-ink">
            Jobs on this desk
          </h1>
          <p className="mt-1.5 max-w-xl text-[13px] leading-relaxed text-doc-ink/60">
            {projects
              ? `${counts.open} still open. Question progress shows how much setup is done — citation coverage appears once evidence is on the record.`
              : error
              ? "The desk could not be read."
              : "Reading the local drawer…"}
          </p>
        </div>
        <Link href="/projects/new">
          <Button variant="primary">
            <Plus size={15} /> Start new job
          </Button>
        </Link>
      </header>

      {projects && projects.length > 0 && (
        <div className="mb-4">
          <FilterTabs
            label="Filter jobs"
            value={filter}
            onChange={setFilter}
            tabs={FILTERS.map((item) => ({
              id: item.id,
              label: item.label,
              count: counts[item.id],
            }))}
          />
        </div>
      )}

      {error !== undefined && (
        <ErrorState
          title="We couldn't load your jobs"
          error={error}
          onRetry={retry}
        />
      )}

      {!projects && !error && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonJobCard key={i} />
          ))}
        </div>
      )}

      {projects && projects.length === 0 && (
        <div>
          <EmptyState
            icon={FolderOpen}
            title="Drawer is empty"
            description="Start a job, name what you are producing, and drop in whatever you already have — a datasheet, a photo of the nameplate, a half-finished CSV."
            action={
              <Link href="/projects/new">
                <Button variant="primary">Start new job</Button>
              </Link>
            }
          />
        </div>
      )}

      {projects && projects.length > 0 && visible.length === 0 && (
        <div>
          <EmptyState
            icon={FolderOpen}
            title="Nothing in this filter"
            description="No job matches the filter you picked. Switch back to All to see everything on the desk."
            action={
              <Button variant="secondary" onClick={() => setFilter("all")}>
                Show all jobs
              </Button>
            }
          />
        </div>
      )}

      {visible.length > 0 && (
        <div ref={gridRef} className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {visible.map((project, index) => (
            <JobCard
              key={project.id}
              project={project}
              index={index}
              onRemoved={() =>
                setProjects((current) =>
                  current?.filter((p) => p.id !== project.id)
                )
              }
            />
          ))}
        </div>
      )}
    </div>
  );
}
