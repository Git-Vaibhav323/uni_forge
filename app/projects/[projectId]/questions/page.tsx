"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import * as api from "@/lib/api";
import { useJobStep } from "@/components/job/JobProvider";
import { QuestionCard } from "@/components/questions/QuestionCard";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Progress } from "@/components/ui/Progress";
import { EmptyState } from "@/components/shared/EmptyState";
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
  const { project, questions, workflow, refreshQuestions, refreshProject } =
    useJobStep("questions");
  const [submitting, setSubmitting] = useState(false);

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

  async function handleAnswer(answer: string) {
    if (!openQuestion) return;
    setSubmitting(true);
    try {
      await api.answerQuestion(projectId, openQuestion.id, answer);
    } catch {
      // The answer may have persisted despite a gateway timeout — re-read
      // rather than guessing which side won.
    } finally {
      refreshQuestions();
      refreshProject();
      setSubmitting(false);
    }
  }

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

      {loading && (
        <p className="font-mono text-[11px] text-faint">Loading questions…</p>
      )}

      {!loading && openQuestion && (
        <>
          <QuestionCard
            key={openQuestion.id}
            question={openQuestion}
            onAnswer={handleAnswer}
            submitting={submitting}
          />
          <div className="flex items-center justify-between gap-3">
            <p className="text-[12px] text-muted">
              Questions adapt to your uploads and goal — one at a time, as many
              as needed to close gaps.
            </p>
            <Link href={stepHref(projectId, "evidence")}>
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
            <Link href={stepHref(projectId, "evidence")}>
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
