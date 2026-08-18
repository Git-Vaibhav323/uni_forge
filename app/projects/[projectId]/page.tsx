"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useJob } from "@/components/job/JobProvider";
import { stepHref } from "@/lib/workflow";

/**
 * Migration target for the old Overview tab.
 *
 * `/projects/[id]` no longer renders a page of its own — it works out where
 * the job actually stands and forwards to that step. A generated job lands on
 * the report; an unfinished one resumes at its first open question.
 */
export default function ProjectEntryPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { projectId } = params;
  const router = useRouter();
  const { project, questions, attributes, reviewItems, outputs, workflowFor } =
    useJob();

  const ready =
    Boolean(project) &&
    Boolean(questions) &&
    Boolean(attributes) &&
    Boolean(reviewItems) &&
    Boolean(outputs);

  useEffect(() => {
    if (!ready) return;
    router.replace(stepHref(projectId, workflowFor("setup").resumeStep));
  }, [ready, projectId, router, workflowFor]);

  return (
    <p className="font-mono text-[11px] text-faint">
      Finding where you left off…
    </p>
  );
}
