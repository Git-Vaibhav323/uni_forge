"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Check, ShieldCheck, X } from "lucide-react";
import * as api from "@/lib/api";
import type { ReviewItem } from "@/lib/types";
import { useJobStep } from "@/components/job/JobProvider";
import { ReviewItemCard } from "@/components/review/ReviewItemCard";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { SkeletonCard } from "@/components/ui/Skeleton";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorState } from "@/components/shared/ErrorState";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { FullScreenLoader } from "@/components/shared/FullScreenLoader";
import { isOpenReview, stepHref } from "@/lib/workflow";

/** Same rule the individual card uses for whether a decision propagates. */
function isBulkFix(item: ReviewItem): boolean {
  return item.issueType === "bulk_propagation" || (item.affectedProducts ?? 0) > 1;
}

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
  const toast = useToast();
  const {
    reviewItems,
    workflow,
    error,
    refreshReviewItems,
    refreshProject,
    refreshAttributes,
  } = useJobStep("review");

  // Full-screen while a decision — single or bulk — is in flight. The UI used
  // to just sit there until the backend answered; this makes the wait
  // unmissable instead of looking frozen, and blocks every other card's
  // buttons so a second decision cannot fire while the first is still being
  // recorded.
  const [singleBusy, setSingleBusy] = useState(false);
  const [bulkAction, setBulkAction] = useState<"approve" | "reject">();
  const [confirmingReject, setConfirmingReject] = useState(false);
  const anyDecisionPending = singleBusy || bulkAction !== undefined;

  const [decisionElapsed, setDecisionElapsed] = useState(0);
  useEffect(() => {
    if (!anyDecisionPending) {
      setDecisionElapsed(0);
      return;
    }
    const started = Date.now();
    const timer = setInterval(
      () => setDecisionElapsed(Math.floor((Date.now() - started) / 1000)),
      1000
    );
    return () => clearInterval(timer);
  }, [anyDecisionPending]);

  /**
   * A decision moves the held field, the project's counters and possibly
   * sibling jobs, so all three reads are re-run. The card surfaces its own
   * failure; the toast is the receipt for the ones that land, because the card
   * itself disappears from "needs your decision" the moment it succeeds.
   *
   * `singleBusy` wraps the whole request so the full-screen loader is up for
   * exactly as long as the backend is working — it comes down on success *or*
   * failure, and on failure the error re-throws so the originating card's own
   * `useAsyncAction` still catches it and shows the retry affordance there.
   */
  const decide = useCallback(
    async (
      reviewId: string,
      field: string,
      input: {
        action: "approve" | "edit" | "reject" | "unresolved";
        value?: string;
        propagate?: boolean;
      }
    ) => {
      setSingleBusy(true);
      try {
        await api.submitReviewDecision(projectId, reviewId, input);
        refreshReviewItems();
        refreshProject();
        refreshAttributes();
        if (input.action !== "unresolved") {
          toast.success(
            `${field} — ${input.action}d`,
            input.propagate
              ? "Applied to every job carrying the same value."
              : undefined
          );
        }
      } finally {
        setSingleBusy(false);
      }
    },
    [projectId, refreshReviewItems, refreshProject, refreshAttributes, toast]
  );

  const loading = reviewItems === undefined;
  const pending = (reviewItems ?? []).filter(isOpenReview);
  const resolved = (reviewItems ?? []).filter((r) => !isOpenReview(r));
  const nothingToReview =
    !loading && reviewItems!.length === 0 && !workflow.needsReview;

  /**
   * Loops the exact same `submitReviewDecision` call the individual card
   * buttons make, once per currently-listed open item — no bulk endpoint.
   * Sequential, not `Promise.all`: a decision can propagate to sibling jobs
   * and change shared counters, and this app already treats one decision at
   * a time as the unit of consistency (see `ReviewItemCard`'s own comment on
   * why decisions need a `try/finally` instead of a fire-and-forget call).
   *
   * Failures are collected, not swallowed — a bulk action that silently
   * drops three failures and reports "done" would be worse than useless on a
   * screen whose entire point is that a hold either got decided or it did not.
   */
  const runBulk = useCallback(
    async (action: "approve" | "reject") => {
      const items = pending;
      if (items.length === 0) return;
      setBulkAction(action);
      let succeeded = 0;
      const failed: string[] = [];
      for (const item of items) {
        try {
          await api.submitReviewDecision(projectId, item.id, {
            action,
            value: action === "approve" ? item.proposedValue : undefined,
            propagate: isBulkFix(item),
          });
          succeeded += 1;
        } catch (err) {
          failed.push(item.field);
        }
      }
      refreshReviewItems();
      refreshProject();
      refreshAttributes();
      if (failed.length === 0) {
        toast.success(
          `${succeeded} field${succeeded === 1 ? "" : "s"} ${action}d`,
          "Every listed hold was recorded."
        );
      } else {
        toast.error(
          `${succeeded} of ${items.length} recorded`,
          `${failed.length} did not go through (${failed.slice(0, 3).join(", ")}${
            failed.length > 3 ? ", …" : ""
          }). Decide those individually below.`
        );
      }
      setBulkAction(undefined);
    },
    [pending, projectId, refreshReviewItems, refreshProject, refreshAttributes, toast]
  );

  // No holds and no history: this step is not part of the job.
  useEffect(() => {
    if (nothingToReview) {
      router.replace(stepHref(projectId, "report"));
    }
  }, [nothingToReview, projectId, router]);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <p className="label-caps">Needs your decision ({pending.length})</p>
          {pending.length > 0 && (
            <div className="flex gap-2">
              <Button
                variant="ghost"
                size="sm"
                className="border border-verified/30 bg-verified-soft text-verified hover:bg-verified/15"
                disabled={anyDecisionPending}
                loading={bulkAction === "approve"}
                loadingLabel="Approving all…"
                onClick={() => runBulk("approve")}
              >
                <Check size={13} /> Accept all
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="border border-conflict/30 bg-conflict-soft text-conflict hover:bg-conflict/15"
                disabled={anyDecisionPending}
                onClick={() => setConfirmingReject(true)}
              >
                <X size={13} /> Reject all
              </Button>
            </div>
          )}
        </div>

        {loading && !error && (
          <div className="space-y-3">
            <SkeletonCard bodyLines={4} />
            <SkeletonCard bodyLines={3} />
          </div>
        )}

        {error && (
          <ErrorState
            title="The holds could not be loaded"
            error={new Error(error)}
            onRetry={refreshReviewItems}
          />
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
                disabled={anyDecisionPending}
                onDecide={(input) => decide(item.id, item.field, input)}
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

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--glass-border-soft)] pt-4">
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

      <ConfirmDialog
        open={confirmingReject}
        title="Reject all evidence?"
        description={`This will reject all ${pending.length} currently listed hold${
          pending.length === 1 ? "" : "s"
        }. Each one can still be re-decided individually afterward, but this cannot be undone in bulk.`}
        confirmLabel="Reject all"
        danger
        busy={bulkAction === "reject"}
        onCancel={() => setConfirmingReject(false)}
        onConfirm={async () => {
          setConfirmingReject(false);
          await runBulk("reject");
        }}
      />

      {anyDecisionPending && (
        <FullScreenLoader
          label={
            bulkAction === "approve"
              ? "Approving all holds…"
              : bulkAction === "reject"
              ? "Rejecting all holds…"
              : "Recording your decision…"
          }
          detail="This can touch sibling jobs carrying the same value — don't close this tab."
          elapsed={decisionElapsed}
        />
      )}
    </div>
  );
}
