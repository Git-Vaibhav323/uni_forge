"use client";

import { createContext, useCallback, useContext, useMemo, useRef } from "react";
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
 *
 * The context value is memoised on the *data*, not on the hook results. The
 * hooks now return stable `refresh` callbacks, so this memo actually holds and
 * a step page only re-renders when something it reads has really changed.
 * `workflowFor` is cached per step for the same reason: `deriveWorkflow` walks
 * every question, attribute, review and output, and it used to run on every
 * render of every consumer.
 */

interface JobContextValue {
  projectId: string;
  project: Project | undefined;
  questions: Question[] | undefined;
  attributes: Attribute[] | undefined;
  reviewItems: ReviewItem[] | undefined;
  outputs: OutputArtifact[] | undefined;
  /** The job row itself is still loading — there is no shell to draw yet. */
  loading: boolean;
  /** Any of the five resources is still on its first read. */
  loadingAny: boolean;
  /** Something is being re-read in the background; the screen stays usable. */
  refreshing: boolean;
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

  const projectData = project.data;
  const questionData = questions.data;
  const attributeData = attributes.data;
  const reviewData = reviewItems.data;
  const outputData = outputs.data;

  const refreshProject = project.refresh;
  const refreshQuestions = questions.refresh;
  const refreshAttributes = attributes.refresh;
  const refreshReviewItems = reviewItems.refresh;
  const refreshOutputs = outputs.refresh;

  const refreshAll = useCallback(() => {
    refreshProject();
    refreshQuestions();
    refreshAttributes();
    refreshReviewItems();
    refreshOutputs();
  }, [
    refreshProject,
    refreshQuestions,
    refreshAttributes,
    refreshReviewItems,
    refreshOutputs,
  ]);

  // One derivation per step per data change, reused by the shell, the stepper,
  // the context menu and the step body — all of which ask for the same view.
  const workflowCache = useRef(new Map<StepId, WorkflowView>());
  const workflowFor = useMemo(() => {
    workflowCache.current = new Map<StepId, WorkflowView>();
    return (step: StepId): WorkflowView => {
      const cached = workflowCache.current.get(step);
      if (cached) return cached;
      const view = deriveWorkflow({
        project: projectData,
        questions: questionData,
        attributes: attributeData,
        reviewItems: reviewData,
        outputs: outputData,
        currentStep: step,
      });
      workflowCache.current.set(step, view);
      return view;
    };
  }, [projectData, questionData, attributeData, reviewData, outputData]);

  const loading = project.loading;
  const loadingAny =
    project.loading ||
    questions.loading ||
    attributes.loading ||
    reviewItems.loading ||
    outputs.loading;
  const refreshing =
    project.refreshing ||
    questions.refreshing ||
    attributes.refreshing ||
    reviewItems.refreshing ||
    outputs.refreshing;
  const error =
    project.error ??
    questions.error ??
    attributes.error ??
    reviewItems.error ??
    outputs.error;

  const value = useMemo<JobContextValue>(
    () => ({
      projectId,
      project: projectData,
      questions: questionData,
      attributes: attributeData,
      reviewItems: reviewData,
      outputs: outputData,
      loading,
      loadingAny,
      refreshing,
      error,
      refreshProject,
      refreshQuestions,
      refreshAttributes,
      refreshReviewItems,
      refreshOutputs,
      refreshAll,
      workflowFor,
    }),
    [
      projectId,
      projectData,
      questionData,
      attributeData,
      reviewData,
      outputData,
      loading,
      loadingAny,
      refreshing,
      error,
      refreshProject,
      refreshQuestions,
      refreshAttributes,
      refreshReviewItems,
      refreshOutputs,
      refreshAll,
      workflowFor,
    ]
  );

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
  const workflow = job.workflowFor(step);
  return { ...job, workflow };
}
