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
  const { questions, workflow, refreshQuestions, refreshProject } =
    useJobStep("questions");
  const [submitting, setSubmitting] = useState(false);

  const loading = questions === undefined;
  const openQuestion = workflow.openQuestion;
  const answered = workflow.answeredQuestionCount;
  const total = workflow.totalQuestionCount;
  const position = Math.min(answered + 1, Math.max(total, 1));
  const percent = total === 0 ? 0 : Math.round((answered / total) * 100);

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
          <p className="label-caps">
            {total > 0
              ? `Question ${position} of ${total}`
              : "Questions"}
          </p>
          <p className="num font-mono text-[11px] text-faint">
            {answered} answered
          </p>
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
            question={openQuestion}
            onAnswer={handleAnswer}
            submitting={submitting}
          />
          <div className="flex items-center justify-between gap-3">
            <p className="text-[12px] text-muted">
              Answers come from built-in rules, not a model. Each one decides
              what gets asked next.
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
                total === 0
                  ? "No questions for this job"
                  : "Nothing left to ask"
              }
              description={
                total === 0
                  ? "The rules found nothing that needs your input for this work type and deliverable. Move on to evidence."
                  : "Every required field has been asked. Your answers are kept in the context menu, top right."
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
