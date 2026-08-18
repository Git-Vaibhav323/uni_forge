"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { FolderOpen, Plus } from "lucide-react";
import * as api from "@/lib/api";
import type { Project } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/shared/EmptyState";
import { JobCard } from "@/components/jobs/JobCard";
import { cn } from "@/lib/utils";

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
  const [filter, setFilter] = useState<Filter>("all");

  useEffect(() => {
    api.listProjects().then(setProjects);
  }, []);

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
    <div className="px-4 py-6 sm:px-6">
      <header className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[17px] font-semibold">Jobs on this desk</h1>
          <p className="mt-1 max-w-xl text-[12px] leading-relaxed text-muted">
            {projects
              ? `${counts.open} still open. Question progress shows how much setup is done — citation coverage appears once evidence is on the record.`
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
        <div
          role="tablist"
          aria-label="Filter jobs"
          className="mb-4 flex flex-wrap gap-1 border-b border-line"
        >
          {FILTERS.map((item) => {
            const active = filter === item.id;
            return (
              <button
                key={item.id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => setFilter(item.id)}
                className={cn(
                  "-mb-px border-b-2 px-3 py-1.5 text-[13px]",
                  active
                    ? "border-ink font-medium text-ink"
                    : "border-transparent text-muted hover:text-ink"
                )}
              >
                {item.label}
                <span className="num ml-1.5 font-mono text-[11px] text-faint">
                  {counts[item.id]}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {!projects && (
        <p className="font-mono text-[11px] text-faint">Loading jobs…</p>
      )}

      {projects && projects.length === 0 && (
        <div className="border border-line bg-panel">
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
        <div className="border border-line bg-panel">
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
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {visible.map((project) => (
            <JobCard
              key={project.id}
              project={project}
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
