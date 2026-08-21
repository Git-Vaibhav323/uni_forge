/**
 * Linear workflow model for a job.
 *
 * The UI is no longer five equal tabs. A job moves Setup → Questions →
 * Evidence → (Review) → Report, and Review only exists when the backend says
 * a person has to decide something. Everything here is derived from payloads
 * the API already returns — no new endpoints, no new backend fields.
 */

import type {
  Attribute,
  OutputArtifact,
  Project,
  Question,
  ReviewItem,
} from "./types";
import { DELIVERY_FORMAT_OUTPUT } from "./types";

export type StepId =
  | "setup"
  | "questions"
  | "evidence"
  | "catalog"
  | "review"
  | "report";

export type StepState = "done" | "current" | "todo" | "blocked";

export interface WorkflowStep {
  id: StepId;
  label: string;
  href: string;
  state: StepState;
  /** One-line recap shown in the stepper tooltip and the context menu. */
  summary: string;
  /** Steps behind the current one are navigable; steps ahead are not. */
  navigable: boolean;
}

export interface WorkflowView {
  steps: WorkflowStep[];
  /** True when the backend is holding fields for a human decision. */
  needsReview: boolean;
  pendingReviewCount: number;
  openQuestion: Question | undefined;
  openQuestionCount: number;
  answeredQuestionCount: number;
  totalQuestionCount: number;
  /** Newest artifact that actually produced a file, if any. */
  latestOutput: OutputArtifact | undefined;
  hasGeneratedOutput: boolean;
  /** Where a "resume this job" click should land. */
  resumeStep: StepId;
}

export interface WorkflowInput {
  project: Project | undefined;
  questions: Question[] | undefined;
  attributes: Attribute[] | undefined;
  reviewItems: ReviewItem[] | undefined;
  outputs: OutputArtifact[] | undefined;
  currentStep: StepId;
}

const STEP_ORDER: StepId[] = [
  "setup",
  "questions",
  "evidence",
  "catalog",
  "review",
  "report",
];

const STEP_LABELS: Record<StepId, string> = {
  setup: "Setup",
  questions: "Questions",
  evidence: "Evidence",
  catalog: "Catalog",
  review: "Review",
  report: "Report",
};

export function isOpenReview(item: ReviewItem): boolean {
  return item.status === "pending" || item.status === "unresolved";
}

export function stepHref(projectId: string, step: StepId): string {
  switch (step) {
    case "setup":
      return `/projects/${projectId}/setup`;
    case "questions":
      return `/projects/${projectId}/questions`;
    case "evidence":
      return `/projects/${projectId}/evidence`;
    case "catalog":
      return `/projects/${projectId}/catalog`;
    case "review":
      return `/projects/${projectId}/review`;
    case "report":
      return `/projects/${projectId}/dashboard`;
  }
}

export function stepLabel(step: StepId): string {
  return STEP_LABELS[step];
}

/**
 * Review is conditional. It appears when the project counters report holds, or
 * when the review list itself still has an undecided row. A job that never had
 * a conflict never sees the step at all.
 */
export function reviewIsNeeded(
  project: Project | undefined,
  reviewItems: ReviewItem[] | undefined
): boolean {
  const openItems = (reviewItems ?? []).filter(isOpenReview).length;
  if (openItems > 0) return true;
  if (!project) return false;
  // Counters can lead the list (the list may not be loaded yet).
  return project.pendingApprovalsCount > 0 || project.conflictsCount > 0;
}

/** Review already happened, so keep the step visible as history. */
function reviewHasHistory(reviewItems: ReviewItem[] | undefined): boolean {
  return (reviewItems ?? []).length > 0;
}

/**
 * Catalog is conditional, the same way Review is. A job with no catalog CSV
 * has nothing to enrich into the delivery format and never sees the step.
 */
export function catalogIsRelevant(project: Project | undefined): boolean {
  return (project?.documents ?? []).some((doc) => doc.type === "catalog");
}

export function hasUsableOutput(outputs: OutputArtifact[] | undefined): boolean {
  return (outputs ?? []).some(
    (o) => o.status === "generated" || o.status === "qa_passed"
  );
}

export function latestOutput(
  outputs: OutputArtifact[] | undefined
): OutputArtifact | undefined {
  return latestOutputOfType(outputs);
}

/** Latest printable report artifact (PDF/Markdown), not the delivery CSV. */
export function latestReportOutput(
  outputs: OutputArtifact[] | undefined
): OutputArtifact | undefined {
  const list = (outputs ?? []).filter(
    (o) =>
      o.status !== "draft" &&
      o.type !== DELIVERY_FORMAT_OUTPUT &&
      Boolean(o.downloadUrl)
  );
  if (list.length === 0) {
    return (outputs ?? []).find(
      (o) => o.status !== "draft" && o.type !== DELIVERY_FORMAT_OUTPUT
    );
  }
  return [...list].sort((a, b) => {
    const at = a.generatedAt ? Date.parse(a.generatedAt) : 0;
    const bt = b.generatedAt ? Date.parse(b.generatedAt) : 0;
    return bt - at;
  })[0];
}

export function latestDeliveryOutput(
  outputs: OutputArtifact[] | undefined
): OutputArtifact | undefined {
  return latestOutputOfType(outputs, DELIVERY_FORMAT_OUTPUT);
}

function latestOutputOfType(
  outputs: OutputArtifact[] | undefined,
  type?: string
): OutputArtifact | undefined {
  const list = (outputs ?? []).filter((o) => {
    if (o.status === "draft") return false;
    if (type) return o.type === type;
    return true;
  });
  if (list.length === 0) return undefined;
  return [...list].sort((a, b) => {
    const at = a.generatedAt ? Date.parse(a.generatedAt) : 0;
    const bt = b.generatedAt ? Date.parse(b.generatedAt) : 0;
    return bt - at;
  })[0];
}

function evidenceTouched(
  project: Project | undefined,
  attributes: Attribute[] | undefined
): boolean {
  if ((project?.documents.length ?? 0) > 0) return true;
  return (attributes ?? []).length > 0;
}

/**
 * Where an unfinished job should resume: first open question, then evidence,
 * then any hold, then the report.
 */
export function resumeStepFor(
  project: Project | undefined,
  questions: Question[] | undefined,
  attributes: Attribute[] | undefined,
  reviewItems: ReviewItem[] | undefined,
  outputs: OutputArtifact[] | undefined
): StepId {
  if (hasUsableOutput(outputs)) return "report";
  if (project?.status === "generated" || project?.status === "completed") {
    return "report";
  }
  if ((questions ?? []).some((q) => q.status === "open")) return "questions";
  if (!evidenceTouched(project, attributes)) return "evidence";
  if (reviewIsNeeded(project, reviewItems)) return "review";
  return "report";
}

/**
 * Resume target that only needs the project row — used by the jobs hub, which
 * lists projects without fetching each one's questions.
 */
export function hubResumeStep(project: Project): StepId {
  if (project.status === "generated" || project.status === "completed") {
    return "report";
  }
  if (project.pendingApprovalsCount > 0 || project.conflictsCount > 0) {
    return "review";
  }
  if (project.documents.length === 0) return "evidence";
  if (project.status === "waiting_for_user" || project.status === "draft") {
    return "questions";
  }
  if (project.status === "ready_to_generate") return "report";
  return "questions";
}

export function hubResumeHref(project: Project): string {
  return stepHref(project.id, hubResumeStep(project));
}

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

export function deriveWorkflow(input: WorkflowInput): WorkflowView {
  const { project, questions, attributes, reviewItems, outputs, currentStep } =
    input;
  const projectId = project?.id ?? "";

  const allQuestions = questions ?? [];
  const openQuestions = allQuestions.filter((q) => q.status === "open");
  const answeredQuestions = allQuestions.filter((q) => q.status !== "open");
  const openQuestion = openQuestions[0];

  const openReviews = (reviewItems ?? []).filter(isOpenReview);
  const needsReview = reviewIsNeeded(project, reviewItems);
  const pendingReviewCount = Math.max(
    openReviews.length,
    project ? project.pendingApprovalsCount : 0
  );

  const output = latestReportOutput(outputs);
  const generated = hasUsableOutput(outputs);

  const documents = project?.documents ?? [];
  const citedAttributes = (attributes ?? []).filter(
    (a) => a.evidence.length > 0
  );

  const showReview = needsReview || reviewHasHistory(reviewItems);
  const showCatalog = catalogIsRelevant(project);
  const catalogDocuments = documents.filter((doc) => doc.type === "catalog");

  const done: Record<StepId, boolean> = {
    setup: Boolean(project),
    questions: allQuestions.length > 0 && openQuestions.length === 0,
    evidence: evidenceTouched(project, attributes),
    // A processed catalog document means enrichment has already run over it.
    catalog:
      showCatalog && catalogDocuments.every((doc) => doc.status === "processed"),
    review: showReview && !needsReview,
    report: generated,
  };

  const summaries: Record<StepId, string> = {
    setup: project
      ? `${plural(documents.length, "file", "files")} at open`
      : "Not started",
    questions:
      allQuestions.length === 0
        ? "No questions yet"
        : openQuestions.length > 0
        ? `${openQuestions.length} still open · ${answeredQuestions.length} answered`
        : `${plural(answeredQuestions.length, "answer", "answers")} recorded`,
    evidence:
      documents.length === 0 && citedAttributes.length === 0
        ? "No sources yet"
        : `${plural(documents.length, "source", "sources")} · ${
            citedAttributes.length
          } cited ${citedAttributes.length === 1 ? "field" : "fields"}`,
    catalog:
      catalogDocuments.length === 0
        ? "No catalog uploaded"
        : `${plural(catalogDocuments.length, "feed", "feeds")} · delivery format`,
    review:
      openReviews.length > 0
        ? `${plural(openReviews.length, "hold", "holds")} waiting`
        : reviewHasHistory(reviewItems)
        ? `${plural(
            (reviewItems ?? []).length,
            "hold",
            "holds"
          )} resolved`
        : "No holds raised",
    report: output?.generatedAt
      ? `Generated ${new Date(output.generatedAt).toLocaleDateString("en-US", {
          day: "2-digit",
          month: "short",
        })}`
      : generated
      ? "Report ready"
      : "Not generated yet",
  };

  const visible = STEP_ORDER.filter((id) => {
    if (id === "review") return showReview;
    if (id === "catalog") return showCatalog;
    return true;
  });
  const currentIndex = visible.indexOf(currentStep);

  const steps: WorkflowStep[] = visible.map((id, index) => {
    let state: StepState;
    if (id === currentStep) {
      state = "current";
    } else if (done[id]) {
      state = "done";
    } else if (id === "review" && needsReview) {
      state = "blocked";
    } else {
      state = "todo";
    }

    // Anything already completed, or anything at/behind the current step, can
    // be jumped to. Report stays reachable once a report exists.
    const navigable =
      done[id] ||
      (currentIndex >= 0 && index <= currentIndex) ||
      (id === "review" && needsReview) ||
      (id === "report" && generated);

    return {
      id,
      label: STEP_LABELS[id],
      href: stepHref(projectId, id),
      state,
      summary: summaries[id],
      navigable,
    };
  });

  return {
    steps,
    needsReview,
    pendingReviewCount,
    openQuestion,
    openQuestionCount: openQuestions.length,
    answeredQuestionCount: answeredQuestions.length,
    totalQuestionCount: allQuestions.length,
    latestOutput: output,
    hasGeneratedOutput: generated,
    resumeStep: resumeStepFor(
      project,
      questions,
      attributes,
      reviewItems,
      outputs
    ),
  };
}

/**
 * Where "Continue" goes from the evidence step: a hold jumps to Review,
 * otherwise straight to the report.
 */
export function stepAfterEvidence(
  project: Project | undefined,
  reviewItems: ReviewItem[] | undefined
): StepId {
  return reviewIsNeeded(project, reviewItems) ? "review" : "report";
}

/**
 * The output `type` Printing this job actually produces.
 *
 * A catalog job's deliverable is always the delivery format, whatever goal it
 * was created with — the backend redirects `POST /outputs` for one to the
 * delivery CSV regardless of the `type` in the request body (see
 * `generate_output` in the generation service). The frontend has to agree on
 * the same type string wherever it asks for or caches that job's report —
 * background pre-generation (Catalog step) and the Report screen's own Print
 * button must key the same prefetch, or the prefetch is never reused.
 */
export function outputTypeForProject(project: Project): string {
  return catalogIsRelevant(project) ? DELIVERY_FORMAT_OUTPUT : project.goal;
}

/**
 * True once a job has everything Print needs: no open review holds, and — for
 * a catalog job — the catalog documents have finished processing. Used both
 * to enable the visible Print button and to decide when background
 * pre-generation may start (§3) — the same gate, so a report is never
 * prepared before the app itself considers the job ready to generate one.
 */
export function readyToGenerate(
  project: Project | undefined,
  reviewItems: ReviewItem[] | undefined
): boolean {
  if (!project) return false;
  if (reviewIsNeeded(project, reviewItems)) return false;
  if (!catalogIsRelevant(project)) return true;
  const catalogDocs = project.documents.filter((doc) => doc.type === "catalog");
  return catalogDocs.length > 0 && catalogDocs.every((doc) => doc.status === "processed");
}
