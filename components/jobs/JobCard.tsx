"use client";

import Link from "next/link";
import { AlertTriangle, FileText } from "lucide-react";
import type { Project } from "@/lib/types";
import { PROJECT_GOAL_LABELS } from "@/lib/types";
import { ProjectStatusBadge } from "@/components/shared/StatusBadge";
import { Progress } from "@/components/ui/Progress";
import { RemoveJobButton } from "@/components/projects/RemoveJobButton";
import { timeAgo } from "@/lib/utils";
import { hubResumeHref, hubResumeStep, stepLabel } from "@/lib/workflow";

/**
 * One job in the hub. The whole card is the link, and where it lands depends
 * on the job: a generated one opens its report, an unfinished one resumes at
 * the step it stalled on.
 */
export function JobCard({
  project,
  onRemoved,
}: {
  project: Project;
  onRemoved: () => void;
}) {
  const issues = project.conflictsCount + project.pendingApprovalsCount;
  const resume = hubResumeStep(project);

  return (
    <div className="group relative flex flex-col border border-line bg-panel p-4 hover:border-line-strong">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="truncate text-[14px] font-medium">
            <Link
              href={hubResumeHref(project)}
              className="after:absolute after:inset-0 after:content-[''] hover:underline"
            >
              {project.name}
            </Link>
          </h2>
          <p className="mt-0.5 truncate font-mono text-[11px] capitalize text-faint">
            {project.category.replace(/_/g, " ")} ·{" "}
            {PROJECT_GOAL_LABELS[project.goal]}
          </p>
        </div>
        <ProjectStatusBadge status={project.status} />
      </div>

      <div className="mt-3">
        <div className="flex items-baseline justify-between">
          <span className="label-caps">Questions</span>
          <span className="num font-mono text-[12px]">
            {project.completionScore}%
          </span>
        </div>
        <Progress
          value={project.completionScore}
          className="mt-1"
          toneClassName={
            project.completionScore >= 90
              ? "bg-verified"
              : project.completionScore >= 60
              ? "bg-review"
              : "bg-conflict"
          }
        />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted">
        <span className="inline-flex items-center gap-1">
          <FileText size={11} /> {project.documents.length}
        </span>
        {issues > 0 && (
          <span className="inline-flex items-center gap-1 text-conflict">
            <AlertTriangle size={11} /> {issues} to decide
          </span>
        )}
        <span className="ml-auto font-mono text-faint">
          {timeAgo(project.updatedAt)}
        </span>
      </div>

      <div className="mt-3 flex items-center justify-between gap-2 border-t border-line pt-3">
        <span className="font-mono text-[11px] text-muted">
          {resume === "report" ? "Open report" : `Resume at ${stepLabel(resume)}`}
        </span>
        {/* Raised above the card-wide link overlay so it stays clickable. */}
        <span className="relative z-10">
          <RemoveJobButton
            projectId={project.id}
            projectName={project.name}
            onRemoved={onRemoved}
          />
        </span>
      </div>
    </div>
  );
}
