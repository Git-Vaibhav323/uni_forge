"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, ShieldCheck } from "lucide-react";
import * as api from "@/lib/api";
import { useJobStep } from "@/components/job/JobProvider";
import { ReviewItemCard } from "@/components/review/ReviewItemCard";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/shared/EmptyState";
import { isOpenReview, stepHref } from "@/lib/workflow";

/**
 * Step 4, conditional.
 *
 * This step only exists while the backend is holding something. A job that
 * never raised a hold is bounced straight to the report — the URL still works
 * so old links do not 404, it just does not linger.
 */
export default function ReviewStepPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { projectId } = params;
  const router = useRouter();
  const {
    reviewItems,
    workflow,
    refreshReviewItems,
    refreshProject,
    refreshAttributes,
  } = useJobStep("review");

  const loading = reviewItems === undefined;
  const pending = (reviewItems ?? []).filter(isOpenReview);
  const resolved = (reviewItems ?? []).filter((r) => !isOpenReview(r));
  const nothingToReview =
    !loading && reviewItems!.length === 0 && !workflow.needsReview;

  // No holds and no history: this step is not part of the job.
  useEffect(() => {
    if (nothingToReview) {
      router.replace(stepHref(projectId, "report"));
    }
  }, [nothingToReview, projectId, router]);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="label-caps mb-2">
          Needs your decision ({pending.length})
        </p>

        {loading && (
          <p className="font-mono text-[11px] text-faint">Loading holds…</p>
        )}

        {!loading && pending.length === 0 && (
          <Card>
            <EmptyState
              icon={ShieldCheck}
              title="Every hold is cleared"
              description="Nothing is blocking the report. Anything decided here is recorded against the field it belongs to."
            />
          </Card>
        )}

        {!loading && pending.length > 0 && (
          <div className="space-y-3">
            {pending.map((item) => (
              <ReviewItemCard
                key={item.id}
                item={item}
                onDecide={async (decision) => {
                  await api.submitReviewDecision(projectId, item.id, decision);
                  refreshReviewItems();
                  refreshProject();
                  refreshAttributes();
                }}
              />
            ))}
          </div>
        )}
      </div>

      {resolved.length > 0 && (
        <div>
          <p className="label-caps mb-2">Resolved ({resolved.length})</p>
          <div className="space-y-3 opacity-70">
            {resolved.map((item) => (
              <ReviewItemCard key={item.id} item={item} onDecide={() => {}} />
            ))}
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
        <p className="text-[12px] text-muted">
          {pending.length > 0
            ? "Held fields stay out of the report until each one is decided."
            : "All clear — the report can be printed."}
        </p>
        <Button
          variant="primary"
          disabled={pending.length > 0}
          onClick={() => router.push(stepHref(projectId, "report"))}
        >
          Continue to report <ArrowRight size={14} />
        </Button>
      </div>
    </div>
  );
}
