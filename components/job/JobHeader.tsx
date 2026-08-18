"use client";

import Link from "next/link";
import { ChevronLeft } from "lucide-react";
import type { Attribute, Project, Question } from "@/lib/types";
import { PROJECT_GOAL_LABELS } from "@/lib/types";
import type { OutputArtifact } from "@/lib/types";
import type { StepId, WorkflowStep } from "@/lib/workflow";
import { citationPercent } from "@/lib/analytics";
import { JobStepper } from "./JobStepper";
import { JobContextMenu } from "./JobContextMenu";
import { DownloadOutputButton } from "./DownloadOutputButton";
import { ProjectStatusBadge } from "@/components/shared/StatusBadge";

/**
 * Header for every step of an active job: identity on one line, progress on
 * the next, and the two things that must always be reachable — the context
 * menu and the finished report.
 */
export function JobHeader({
  project,
  questions,
  attributes,
  steps,
  currentStep,
  latestOutput,
}: {
  project: Project;
  questions: Question[] | undefined;
  attributes: Attribute[] | undefined;
  steps: WorkflowStep[];
  currentStep: StepId;
  latestOutput: OutputArtifact | undefined;
}) {
  const hasAttributeRecord = (attributes?.length ?? 0) > 0;
  const cited = hasAttributeRecord ? citationPercent(attributes) : null;

  return (
    <header className="border-b border-line bg-panel px-4 py-3 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <Link
            href="/"
            className="mb-1 inline-flex items-center gap-1 font-mono text-[11px] text-muted hover:text-ink"
          >
            <ChevronLeft size={12} /> All jobs
          </Link>
          <h1 className="truncate text-[17px] font-semibold">{project.name}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-[11px] text-faint">
            <span className="capitalize">
              {project.category.replace(/_/g, " ")}
            </span>
            <span aria-hidden="true">·</span>
            <span>{PROJECT_GOAL_LABELS[project.goal]}</span>
            <span aria-hidden="true">·</span>
            {cited !== null ? (
              <span className="num">{cited}% cited</span>
            ) : (
              <span className="num">{project.completionScore}% questions</span>
            )}
            <ProjectStatusBadge status={project.status} />
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <JobContextMenu
            project={project}
            questions={questions}
            steps={steps}
          />
          <DownloadOutputButton output={latestOutput} />
        </div>
      </div>

      <div className="mt-3">
        <JobStepper steps={steps} currentStep={currentStep} />
      </div>
    </header>
  );
}
