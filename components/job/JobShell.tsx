"use client";

import { usePathname } from "next/navigation";
import { useJob } from "./JobProvider";
import { JobHeader } from "./JobHeader";
import type { StepId } from "@/lib/workflow";

/**
 * Wraps every step of an active job: the header/stepper stays mounted, only
 * the main stage below it changes. The current step is read from the URL so a
 * refresh or a deep link lands in the right place.
 */
export function stepFromPathname(pathname: string): StepId {
  if (pathname.endsWith("/questions")) return "questions";
  if (pathname.endsWith("/evidence")) return "evidence";
  if (pathname.endsWith("/review")) return "review";
  if (pathname.endsWith("/dashboard")) return "report";
  if (pathname.endsWith("/setup")) return "setup";
  return "setup";
}

export function JobShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const currentStep = stepFromPathname(pathname ?? "");
  const { project, questions, attributes, loading, error, workflowFor } = useJob();
  const workflow = workflowFor(currentStep);

  if (loading && !project) {
    return (
      <p className="px-6 py-6 font-mono text-[11px] text-faint">Opening job…</p>
    );
  }

  if (!project) {
    return (
      <div className="px-6 py-6">
        <p className="text-[13px] text-conflict">
          This job could not be opened.{" "}
          {error ? String(error) : "It may have been removed."}
        </p>
      </div>
    );
  }

  return (
    <div className="flex min-h-full flex-col">
      <JobHeader
        project={project}
        questions={questions}
        attributes={attributes}
        steps={workflow.steps}
        currentStep={currentStep}
        latestOutput={workflow.latestOutput}
      />
      <main className="min-w-0 flex-1 px-4 py-5 sm:px-6">{children}</main>
    </div>
  );
}
