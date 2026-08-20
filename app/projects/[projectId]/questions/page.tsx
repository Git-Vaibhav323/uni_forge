"use client";

import Link from "next/link";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import * as api from "@/lib/api";
import { useJobStep } from "@/components/job/JobProvider";
import { useAsyncAction } from "@/hooks/useAsyncAction";
import { QuestionCard } from "@/components/questions/QuestionCard";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Progress } from "@/components/ui/Progress";
import { useToast } from "@/components/ui/Toast";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorState } from "@/components/shared/ErrorState";
import { RunningOperation } from "@/components/shared/RunningOperation";
import { Skeleton, SkeletonText } from "@/components/ui/Skeleton";
import { stepHref } from "@/lib/workflow";

/**
 * Step 2: one question at a time.
 *
 * The history sidebar is gone — it lives in the three-line context menu now,
 * so the stage holds nothing but the question being asked.
 */
export default function QuestionsStepPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { projectId } = params;
  const toast = useToast();
  const { project, questions, workflow, refreshQuestions, refreshProject } =
    useJobStep("questions");

  const loading = questions === undefined;
  const openQuestion = workflow.openQuestion;
  const answered = workflow.answeredQuestionCount;
  const percent = project?.completionScore ?? 0;

  const progressLabel = openQuestion
    ? answered > 0
      ? `${answered} answered · next question`
      : "First question"
    : answered > 0
      ? `${answered} answered`
      : "Questions";

  /**
   * Answering used to swallow its own failure in a bare `catch {}`, then
   * refresh anyway — so a rejected answer looked exactly like an accepted one
   * and the user moved on believing it was recorded. The write is not
   * idempotent, so it is never retried automatically; `api.answerQuestion`
   * already re-reads on a gateway timeout to settle which side won, and
   * anything left over is shown here.
   */
  const answer = useAsyncAction(
    async (text: string) => {
      if (!openQuestion) return undefined;
      return api.answerQuestion(projectId, openQuestion.id, text);
    },
    {
      successMs: 0,
      onSuccess: () => {
        refreshQuestions();
        refreshProject();
      },
      onError: () => {
        // The record may still have moved on the server; re-read so the screen
        // shows what is actually stored rather than what we hoped.
        refreshQuestions();
        refreshProject();
        toast.error(
          "Your answer was not saved",
          "Nothing was recorded for this question. Try again."
        );
      },
    }
  );

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <div className="flex items-baseline justify-between gap-3">
          <p className="label-caps">{progressLabel}</p>
          {openQuestion && (
            <p className="font-mono text-[11px] text-faint">
              More may follow from your sources
            </p>
          )}
        </div>
        <Progress
          value={percent}
          className="mt-1.5"
          toneClassName={percent === 100 ? "bg-verified" : "bg-ink"}
        />
      </div>

      {answer.error && (
        <ErrorState
          title="That answer didn't save"
          error={answer.errorDetail ?? new Error(answer.error)}
          onRetry={answer.reset}
          retryLabel="Dismiss"
        />
      )}

      {answer.pending && answer.elapsed >= 3 && (
        <RunningOperation
          label="Saving your answer"
          elapsed={answer.elapsed}
          slowAfter={3}
          hint="The desk is recording the answer and working out what to ask next."
        />
      )}

      {loading && (
        <div className="border border-line bg-panel p-5">
          <Skeleton className="mb-3 h-3 w-40" />
          <Skeleton className="mb-2 h-4 w-3/4" />
          <SkeletonText lines={2} className="mb-4" />
          <div className="grid gap-2">
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        </div>
      )}

      {!loading && openQuestion && (
        <>
          <QuestionCard
            key={openQuestion.id}
            question={openQuestion}
            onAnswer={(text) => answer.run(text)}
            submitting={answer.pending}
          />
          <div className="flex items-center justify-between gap-3">
            <p className="text-[12px] text-muted">
              Questions adapt to your uploads and goal — one at a time, as many
              as needed to close gaps.
            </p>
            <Link href={stepHref(projectId, "evidence")} prefetch>
              <Button variant="secondary" size="sm">
                Skip ahead to evidence <ArrowRight size={13} />
              </Button>
            </Link>
          </div>
        </>
      )}

      {!loading && !openQuestion && (
        <>
          <Card>
            <EmptyState
              icon={CheckCircle2}
              title={
                answered === 0
                  ? "No questions for this job"
                  : "Nothing left to ask"
              }
              description={
                answered === 0
                  ? "Nothing needs your input for this work type and deliverable. Move on to evidence."
                  : "Every gap we could ask about is answered. Your history is in the context menu, top right."
              }
            />
          </Card>
          <div className="flex justify-end">
            <Link href={stepHref(projectId, "evidence")} prefetch>
              <Button variant="primary">
                Continue to evidence <ArrowRight size={14} />
              </Button>
            </Link>
          </div>
        </>
      )}
    </div>
  );
}
