"use client";

import { createContext, useContext, useMemo } from "react";
import {
  useAttributes,
  useOutputs,
  useProject,
  useQuestions,
  useReviewItems,
} from "@/hooks/useProjectData";
import type {
  Attribute,
  OutputArtifact,
  Project,
  Question,
  ReviewItem,
} from "@/lib/types";
import { deriveWorkflow, type StepId, type WorkflowView } from "@/lib/workflow";

/**
 * One fetch per resource per job.
 *
 * The old tabbed UI re-ran useProject/useQuestions/etc. on every page. The
 * stepper, the context menu and the step body all need the same data now, so
 * the layout loads it once and hands it down. Individual steps keep calling
 * `refresh()` after a mutation exactly as before.
 */

interface JobContextValue {
  projectId: string;
  project: Project | undefined;
  questions: Question[] | undefined;
  attributes: Attribute[] | undefined;
  reviewItems: ReviewItem[] | undefined;
  outputs: OutputArtifact[] | undefined;
  loading: boolean;
  error: string | undefined;
  refreshProject: () => void;
  refreshQuestions: () => void;
  refreshAttributes: () => void;
  refreshReviewItems: () => void;
  refreshOutputs: () => void;
  refreshAll: () => void;
  workflowFor: (step: StepId) => WorkflowView;
}

const JobContext = createContext<JobContextValue | undefined>(undefined);

export function JobProvider({
  projectId,
  children,
}: {
  projectId: string;
  children: React.ReactNode;
}) {
  const project = useProject(projectId);
  const questions = useQuestions(projectId);
  const attributes = useAttributes(projectId);
  const reviewItems = useReviewItems(projectId);
  const outputs = useOutputs(projectId);

  const value = useMemo<JobContextValue>(() => {
    const refreshAll = () => {
      project.refresh();
      questions.refresh();
      attributes.refresh();
      reviewItems.refresh();
      outputs.refresh();
    };

    return {
      projectId,
      project: project.data,
      questions: questions.data,
      attributes: attributes.data,
      reviewItems: reviewItems.data,
      outputs: outputs.data,
      loading: project.loading,
      error:
        project.error ??
        questions.error ??
        attributes.error ??
        reviewItems.error ??
        outputs.error,
      refreshProject: project.refresh,
      refreshQuestions: questions.refresh,
      refreshAttributes: attributes.refresh,
      refreshReviewItems: reviewItems.refresh,
      refreshOutputs: outputs.refresh,
      refreshAll,
      workflowFor: (step: StepId) =>
        deriveWorkflow({
          project: project.data,
          questions: questions.data,
          attributes: attributes.data,
          reviewItems: reviewItems.data,
          outputs: outputs.data,
          currentStep: step,
        }),
    };
  }, [projectId, project, questions, attributes, reviewItems, outputs]);

  return <JobContext.Provider value={value}>{children}</JobContext.Provider>;
}

export function useJob(): JobContextValue {
  const ctx = useContext(JobContext);
  if (!ctx) {
    throw new Error("useJob must be used inside a JobProvider");
  }
  return ctx;
}

/** Convenience for a step page: job data plus the workflow view for that step. */
export function useJobStep(step: StepId) {
  const job = useJob();
  const workflow = useMemo(() => job.workflowFor(step), [job, step]);
  return { ...job, workflow };
}
