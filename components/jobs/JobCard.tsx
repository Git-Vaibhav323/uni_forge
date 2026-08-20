"use client";

import Link from "next/link";
import { AlertTriangle, ArrowRight, FileText } from "lucide-react";
import type { Project } from "@/lib/types";
import { PROJECT_GOAL_LABELS } from "@/lib/types";
import { ProjectStatusBadge } from "@/components/shared/StatusBadge";
import { RemoveJobButton } from "@/components/projects/RemoveJobButton";
import { timeAgo } from "@/lib/utils";
import { hubResumeHref, hubResumeStep, stepLabel } from "@/lib/workflow";
import { cn } from "@/lib/utils";

/**
 * One job in the hub — a case file, not a SaaS tile.
 *
 * Reading order is deliberate: name, then health, then what needs attention,
 * then the way in. The job name is the dominant element and everything else
 * steps down in weight, so a grid of these scans as a list of jobs rather than
 * a wall of equal-weight boxes.
 *
 * The whole card is the link, via the title's `after:` overlay. Hover lifts it
 * 2px and nudges the arrow — transform only, no scaling of the card itself,
 * which would blur the text mid-transition.
 */
export function JobCard({
  project,
  onRemoved,
  index = 0,
}: {
  project: Project;
  onRemoved: () => void;
  /** Position in the grid, for the entry stagger. */
  index?: number;
}) {
  const issues = project.conflictsCount + project.pendingApprovalsCount;
  const resume = hubResumeStep(project);
  const percent = project.completionScore;
  const needsAttention = issues > 0;

  return (
    <article
      className="stagger-item h-full"
      // Capped so the last card in a long list never waits on the animation.
      style={{ "--stagger-delay": `${Math.min(index, 8) * 40}ms` } as React.CSSProperties}
    >
      <div
        className={cn(
          "group relative flex h-full flex-col border bg-panel p-4",
          "transition-[transform,border-color,box-shadow,background-color]",
          "duration-micro ease-forge",
          "hover:-translate-y-0.5 hover:shadow-raised active:translate-y-0",
          needsAttention
            ? "border-conflict/30 hover:border-conflict/55"
            : "border-line hover:border-line-strong"
        )}
      >
        <header className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="truncate text-[15px] font-semibold leading-snug tracking-[-0.01em]">
              <Link
                href={hubResumeHref(project)}
                prefetch
                className="outline-none after:absolute after:inset-0 after:content-[''] group-focus-within:underline"
              >
                {project.name}
              </Link>
            </h2>
            <p className="mt-1 truncate text-[12px] capitalize text-muted">
              {project.category.replace(/_/g, " ")}
              <span aria-hidden className="mx-1.5 text-faint">
                ·
              </span>
              {PROJECT_GOAL_LABELS[project.goal]}
            </p>
          </div>
          <ProjectStatusBadge status={project.status} />
        </header>

        <div className="mt-4">
          <div className="flex items-baseline justify-between">
            <span className="label-caps">Questions</span>
            <span className="num font-mono text-[12px] font-medium text-ink">
              {percent}%
            </span>
          </div>
          {/* Scaled rather than width-animated, so it composites. */}
          <div className="mt-1.5 h-1 overflow-hidden bg-line">
            <div
              className={cn(
                "h-full origin-left transition-transform duration-500 ease-forge",
                percent >= 90
                  ? "bg-verified"
                  : percent >= 60
                  ? "bg-accent"
                  : "bg-review"
              )}
              style={{ transform: `scaleX(${Math.max(0, Math.min(100, percent)) / 100})` }}
            />
          </div>
        </div>

        {/* `mb` sets the minimum gap; the footer's `mt-auto` absorbs whatever
            slack the tallest card in the row leaves, so footers line up. */}
        <div className="mb-3.5 mt-3.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted">
          <span className="inline-flex items-center gap-1">
            <FileText size={11} className="text-faint" />
            <span className="num">{project.documents.length}</span>
            <span>source{project.documents.length === 1 ? "" : "s"}</span>
          </span>
          {needsAttention && (
            <span className="inline-flex items-center gap-1 font-medium text-conflict">
              <AlertTriangle size={11} />
              <span className="num">{issues}</span>
              <span>to decide</span>
            </span>
          )}
          <span className="num ml-auto font-mono text-faint">
            {timeAgo(project.updatedAt)}
          </span>
        </div>

        <footer className="mt-auto flex items-center justify-between gap-2 border-t border-line pt-3">
          <span
            className={cn(
              "inline-flex items-center gap-1.5 text-[12px] font-medium",
              "text-muted transition-colors duration-micro group-hover:text-accent"
            )}
          >
            {resume === "report" ? "Open report" : `Resume ${stepLabel(resume).toLowerCase()}`}
            <ArrowRight
              size={13}
              className="transition-transform duration-micro ease-forge group-hover:translate-x-1"
            />
          </span>
          {/* Raised above the card-wide link overlay so it stays clickable. */}
          <span className="relative z-10">
            <RemoveJobButton
              projectId={project.id}
              projectName={project.name}
              onRemoved={onRemoved}
            />
          </span>
        </footer>
      </div>
    </article>
  );
}
