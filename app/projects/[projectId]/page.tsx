"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useJob } from "@/components/job/JobProvider";
import { SkeletonCard } from "@/components/ui/Skeleton";
import { hubResumeStep, stepHref } from "@/lib/workflow";

/**
 * Migration target for the old Overview tab.
 *
 * `/projects/[id]` no longer renders a page of its own — it works out where
 * the job actually stands and forwards to that step. A generated job lands on
 * the report; an unfinished one resumes at its first open question.
 *
 * The redirect used to wait for all five job resources to load before it could
 * decide, so opening a job stalled on whichever read was slowest — on a
 * catalog job, minutes. It now forwards as soon as the project row lands,
 * using the same project-only rule the jobs hub already uses to pick a resume
 * target. The destination step loads the rest itself, and the shared
 * `JobProvider` means those reads are already in flight by the time it mounts.
 */
export default function ProjectEntryPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { projectId } = params;
  const router = useRouter();
  const { project } = useJob();

  useEffect(() => {
    if (!project) return;
    router.replace(stepHref(projectId, hubResumeStep(project)));
  }, [project, projectId, router]);

  return <SkeletonCard bodyLines={3} />;
}
