"use client";

import { createContext, useContext, useCallback, useEffect, useMemo, useRef } from "react";
import * as api from "@/lib/api";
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
import {
  deriveWorkflow,
  hasUsableOutput,
  outputTypeForProject,
  readyToGenerate,
  type StepId,
  type WorkflowView,
} from "@/lib/workflow";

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

  /**
   * Start preparing the report in the background the moment the job is ready
   * for one — the same gate the Report screen's own Print button uses
   * (`readyToGenerate`: no open review holds, and a catalog job's feed has
   * finished processing). By the time the user reaches the Report step,
   * Print's work is already done or well underway instead of starting cold.
   *
   * Fires at most once per project per readiness window: the ref remembers
   * which project this tab has already kicked off, so re-renders (a poll, a
   * tab switch) do not requeue it. A failed attempt is forgotten so the next
   * readiness check retries; a successful one refreshes `outputs`/`project`
   * so the app notices the report exists — the stepper, "Continue" on
   * Evidence, and the hub's resume link all key off `hasUsableOutput`, so
   * without this they would not see the prepared report until something else
   * happened to refetch. (An answer or a re-enrichment after this point
   * clears the prefetch via `clearPrefetchesForProject`, but this ref does
   * not re-arm — the next Print simply generates fresh instead of joining a
   * stale prefetch, which is correct, just not pre-warmed a second time.)
   */
  const prefetchedFor = useRef<Set<string>>(new Set());
  useEffect(() => {
    if (!projectData) return;
    if (hasUsableOutput(outputData)) return;
    if (!readyToGenerate(projectData, reviewData)) return;
    if (prefetchedFor.current.has(projectData.id)) return;

    prefetchedFor.current.add(projectData.id);
    const type = outputTypeForProject(projectData);
    api
      .prefetchOutput(projectData.id, type)
      .then(() => {
        refreshOutputs();
        refreshProject();
      })
      .catch(() => {
        prefetchedFor.current.delete(projectData.id);
      });
  }, [projectData, outputData, reviewData, refreshOutputs, refreshProject]);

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
