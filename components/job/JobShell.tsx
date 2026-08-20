"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { useJob } from "./JobProvider";
import { JobHeader } from "./JobHeader";
import { Button } from "@/components/ui/Button";
import { Skeleton, SkeletonCard } from "@/components/ui/Skeleton";
import { ErrorState } from "@/components/shared/ErrorState";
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

  // The header and stepper are drawn at their real size while the job row
  // loads, so the workspace does not appear and then jump. The step body below
  // gets its own skeleton from the route's `loading.tsx`.
  if (loading && !project) {
    return (
      <div className="flex min-h-full flex-col">
        <div className="border-b border-line bg-panel px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-2">
              <Skeleton className="h-4 w-52" />
              <Skeleton className="h-3 w-36" />
            </div>
            <Skeleton className="h-7 w-28" />
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-6 w-24" />
            ))}
          </div>
        </div>
        <main className="min-w-0 flex-1 px-4 py-5 sm:px-6">
          <SkeletonCard bodyLines={3} />
        </main>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="px-4 py-6 sm:px-6">
        <ErrorState
          title="This job could not be opened"
          error={
            error
              ? new Error(error)
              : new Error(
                  "The job is not on this desk any more — it may have been removed."
                )
          }
        />
        <div className="mt-3">
          <Link href="/">
            <Button variant="secondary" size="sm">
              <ArrowLeft size={13} /> Back to all jobs
            </Button>
          </Link>
        </div>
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
