"use client";

import { useState } from "react";
import { AlertTriangle, GitMerge, ShieldAlert, Copy, Unlink } from "lucide-react";
import type { IssueType, ReviewItem, Severity } from "@/lib/types";
import { useAsyncAction } from "@/hooks/useAsyncAction";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { ReviewStatusBadge } from "@/components/shared/StatusBadge";
import { ErrorState } from "@/components/shared/ErrorState";
import { cn } from "@/lib/utils";

const issueIcon: Record<IssueType, typeof AlertTriangle> = {
  conflict: GitMerge,
  high_risk: ShieldAlert,
  duplicate: Copy,
  bulk_propagation: AlertTriangle,
  incompatible: Unlink,
};

const issueLabel: Record<IssueType, string> = {
  conflict: "Conflicting sources",
  high_risk: "High-risk field",
  duplicate: "Possible duplicate",
  bulk_propagation: "Bulk correction",
  incompatible: "Does not meet requirement",
};

const severityTone: Record<Severity, string> = {
  low: "text-muted",
  medium: "text-accent",
  high: "text-review",
  critical: "text-conflict",
};

export function ReviewItemCard({
  item,
  onDecide,
  disabled = false,
}: {
  item: ReviewItem;
  onDecide: (decision: {
    action: "approve" | "edit" | "reject" | "unresolved";
    value?: string;
    propagate?: boolean;
  }) => Promise<void> | void;
  /** True while a bulk action elsewhere on the page is running, so this
   * card's own buttons can't fire a conflicting decision on the same item. */
  disabled?: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [editValue, setEditValue] = useState(item.proposedValue ?? "");
  const Icon = issueIcon[item.issueType];
  // A conflict can also be a bulk fix: the backend sets affectedProducts when
  // sibling jobs carry the same wrong value, without mislabelling the issue.
  const affected = item.affectedProducts ?? 0;
  const isBulk = item.issueType === "bulk_propagation" || affected > 1;
  // "Mark unresolved" parks an item; it still needs a decision, so it keeps
  // its action buttons (the Review page also lists it under pending).
  const decided = item.status !== "pending" && item.status !== "unresolved";

  /**
   * A decision is the most consequential write in the app — it can rewrite a
   * value across sibling jobs when `propagate` is set. It used to run inside a
   * `try/finally` with no `catch`, so a rejected decision cleared the busy flag
   * and left no trace: the card looked untouched and the hold silently stayed
   * open. Now a failure is stated on the card and the action can be retried.
   */
  const decision = useAsyncAction(
    async (
      action: "approve" | "edit" | "reject" | "unresolved",
      value?: string
    ) => onDecide({ action, value, propagate: isBulk }),
    { successMs: 0 }
  );

  // `submitting` disables every button on this card; `decision.pending` alone
  // decides whether it also shows a spinner — a card sitting idle while a
  // bulk action runs elsewhere should look disabled, not like it is itself
  // mid-request.
  const submitting = decision.pending || disabled;

  function decide(
    action: "approve" | "edit" | "reject" | "unresolved",
    value?: string
  ) {
    decision.run(action, value);
  }

  return (
    <div
      className={cn(
        "rounded border p-4",
        item.severity === "critical" ? "border-conflict/30" : "border-[var(--glass-border-soft)]"
      )}
    >
      <div className="mb-2.5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Icon size={15} className={severityTone[item.severity]} />
          <span className="text-[13px] font-medium">{issueLabel[item.issueType]}</span>
          <span className={cn("font-mono text-[10px] uppercase", severityTone[item.severity])}>
            {item.severity}
          </span>
        </div>
        <ReviewStatusBadge status={item.status} />
      </div>

      <p className="mb-1 font-mono text-[12px] text-faint">
        field: {item.field}
        {item.productId && ` · ${item.productId}`}
      </p>

      {item.values && item.values.length > 0 && (
        <div className="mb-3 space-y-1.5">
          {item.values.map((v, i) => (
            <div
              key={i}
              className="flex items-center justify-between rounded bg-paper px-2.5 py-1.5 text-[13px]"
            >
              <span className="font-mono">{v.value}</span>
              <span className="text-[12px] text-muted">{v.source}</span>
            </div>
          ))}
        </div>
      )}

      {!item.values && (item.currentValue || item.proposedValue) && (
        <div className="mb-3 flex items-center gap-2 text-[13px]">
          <span className="font-mono text-faint line-through">
            {item.currentValue ?? "—"}
          </span>
          <span className="text-faint">→</span>
          <span className="font-mono font-medium">{item.proposedValue}</span>
        </div>
      )}

      <p className="mb-3 text-[13px] leading-snug text-muted">{item.reason}</p>

      {isBulk && affected > 1 && (
        <div className="mb-3 rounded border border-review/30 bg-review-soft/40 px-3 py-2 text-[12px] text-review">
          <strong>{affected}</strong> jobs in this category carry the same
          value. Approving applies your correction to all of them.
        </div>
      )}

      {decision.error && (
        <div className="mb-3">
          <ErrorState
            compact
            title="That decision was not recorded"
            error={decision.errorDetail ?? new Error(decision.error)}
            onRetry={decision.reset}
            retryLabel="Dismiss"
          />
        </div>
      )}

      {!decided && (
        <>
          {editing ? (
            <div className="flex items-center gap-2">
              <Input
                value={editValue}
                onChange={(e) => setEditValue(e.target.value)}
                className="flex-1"
              />
              <Button
                size="sm"
                variant="primary"
                disabled={submitting}
                loading={decision.pending}
                loadingLabel="Saving…"
                onClick={() => decide("edit", editValue)}
              >
                Save value
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={submitting}
                onClick={() => setEditing(false)}
              >
                Cancel
              </Button>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="primary"
                disabled={submitting}
                loading={decision.pending}
                loadingLabel={isBulk ? "Propagating…" : "Recording…"}
                onClick={() => decide("approve", item.proposedValue)}
              >
                {isBulk ? "Approve & propagate" : "Approve"}
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={submitting}
                onClick={() => setEditing(true)}
              >
                Edit value
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={submitting}
                onClick={() => decide("reject")}
              >
                Reject
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={submitting}
                onClick={() => decide("unresolved")}
              >
                Mark unresolved
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
