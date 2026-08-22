"use client";

import Link from "next/link";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  FileOutput,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import * as api from "@/lib/api";
import { useJobStep } from "@/components/job/JobProvider";
import { useAsyncAction } from "@/hooks/useAsyncAction";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorState } from "@/components/shared/ErrorState";
import { GenerationLoader } from "@/components/shared/GenerationLoader";
import { FullScreenLoader } from "@/components/shared/FullScreenLoader";
import { CompletenessGauge } from "@/components/shared/Meters";
import { FieldStatusBadge } from "@/components/shared/StatusBadge";
import { DownloadOutputButton } from "@/components/job/DownloadOutputButton";
import { OutputCard } from "@/components/outputs/OutputCard";
import {
  buildComparison,
  buildCompleteness,
  buildEstablished,
  buildEvidenceCoverage,
  buildGapList,
  buildReviewActivity,
  extractExecutiveSummary,
  outputFormatLabel,
} from "@/lib/analytics";
import { outputTypeForProject, readyToGenerate, stepHref } from "@/lib/workflow";
import { countUp, gsapReveal } from "@/lib/motion";
import {
  CompletenessDonut,
  EstablishedBar,
  EvidenceCoverageChart,
  ReviewActivityChart,
} from "./LazyCharts";

/**
 * The report hub. This is where a finished job lives — the old Outputs list
 * is folded into it as a download action rather than being a destination.
 *
 * Everything on this screen is derived client-side from project, questions,
 * attributes, reviews and outputs. No analytics endpoint is called.
 */
export function ReportDashboard({ projectId }: { projectId: string }) {
  const toast = useToast();
  const {
    project,
    questions,
    attributes,
    reviewItems,
    outputs,
    workflow,
    refreshOutputs,
    refreshProject,
    refreshAttributes,
  } = useJobStep("report");

  const [summary, setSummary] = useState<string>();
  const [summaryLoading, setSummaryLoading] = useState(false);

  const output = workflow.latestOutput;
  const deliveryOutput = useMemo(
    () =>
      (outputs ?? []).find(
        (artifact) =>
          artifact.type === "delivery_format" && Boolean(artifact.downloadUrl)
      ),
    [outputs]
  );

  const completeness = useMemo(
    () => buildCompleteness(attributes),
    [attributes]
  );
  const established = useMemo(() => buildEstablished(attributes), [attributes]);
  const coverage = useMemo(
    () => buildEvidenceCoverage(project, questions),
    [project, questions]
  );
  const reviewActivity = useMemo(
    () => buildReviewActivity(reviewItems),
    [reviewItems]
  );
  const gaps = useMemo(
    () => buildGapList(attributes, questions),
    [attributes, questions]
  );
  const comparison = useMemo(
    () => buildComparison(attributes, questions),
    [attributes, questions]
  );

  // Pull the narrative out of the generated file rather than restating it.
  useEffect(() => {
    let cancelled = false;
    if (!output?.downloadUrl) {
      setSummary(undefined);
      return;
    }
    setSummaryLoading(true);
    api
      .fetchOutputPreview(output)
      .then((body) => {
        if (!cancelled) setSummary(extractExecutiveSummary(body.content));
      })
      .catch(() => {
        if (!cancelled) setSummary(undefined);
      })
      .finally(() => {
        if (!cancelled) setSummaryLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [output]);

  /**
   * Printing re-derives the whole record server-side and can legitimately run
   * for minutes on a catalog job. Three things matter here: the click is
   * acknowledged instantly, a second click cannot fire a second generation
   * (`useAsyncAction` guards re-entry — the old handler could), and the wait
   * reports elapsed time rather than sitting on a disabled button.
   *
   * When the job reached "ready to generate" earlier — on the Catalog step,
   * or just by loading this page with no holds open — `JobProvider` already
   * kicked off this exact generation in the background. The first Print click
   * joins that instead of starting a second one; any click after (there is
   * already an `output`, so the button reads "Print again") always starts
   * fresh, because the whole point of clicking it again is that the record
   * may have changed since.
   */
  const print = useAsyncAction(
    async () => {
      if (!project) return undefined;
      const type = outputTypeForProject(project);
      if (!output) {
        const prefetched = api.peekPrefetchedOutput(project.id, type);
        if (prefetched) {
          api.clearPrefetchedOutput(project.id, type);
          return prefetched;
        }
      }
      api.clearPrefetchedOutput(project.id, type);
      return api.generateOutput(project.id, type);
    },
    {
      onSuccess: (result) => {
        refreshOutputs();
        refreshProject();
        refreshAttributes();
        // The request succeeding is not the same as a file existing: the QA
        // gate can reject an artifact and still return 200, recording why on
        // the row with no `downloadUrl` attached (see `OutputArtifact`).
        // Reporting "ready" there sends the user to a download that is not
        // there — surface the gate's own reason instead.
        if (result && !result.downloadUrl) {
          toast.error(
            "Report blocked by the QA gate",
            result.qaNotes?.[0] ??
              "Nothing was written for this job. See the QA notes below."
          );
          return;
        }
        toast.success("Report ready", "The new file is available to download.");
      },
    }
  );

  const rootRef = useRef<HTMLDivElement>(null);
  const revealedFor = useRef<string>();

  // Reveal the dashboard's sections once, the moment the data they're built
  // from actually exists — not on every re-render (a poll, an answer
  // elsewhere) and not before `project` resolves.
  useLayoutEffect(() => {
    if (!project || !rootRef.current) return;
    if (revealedFor.current === project.id) return;
    revealedFor.current = project.id;
    gsapReveal(rootRef.current.children, { stagger: 0.06, y: 12 });
  }, [project]);

  if (!project) return null;

  const blocked = workflow.needsReview;
  /**
   * A catalog job cannot print until its feed has actually been enriched:
   * `outputTypeForProject` sends it to the delivery format, and generating
   * that against an unprocessed feed produces an artifact the QA gate fails
   * ("No catalog rows on this job"), leaving nothing to download. Background
   * pre-generation already refuses to start in that state (`JobProvider` ->
   * `readyToGenerate`); gating the visible button on the same predicate keeps
   * the two in agreement, as `readyToGenerate`'s own contract promises.
   *
   * Kept separate from `blocked` so each state explains itself — an open hold
   * and an unprocessed feed need different wording and a different next step.
   */
  const notReady = !blocked && !readyToGenerate(project, reviewItems);
  const cannotPrint = blocked || notReady;
  const showComparison = comparison.length > 0;
  const hasCaveats =
    gaps.length > 0 ||
    output?.status === "generated" ||
    (output?.qaNotes?.length ?? 0) > 0;
  const citationScore = completeness.citedPercent;

  return (
    <div ref={rootRef} className="space-y-4">
      {output && hasCaveats && !blocked && (
        <div className="flex flex-wrap items-start gap-2.5 rounded-md border border-review/30 bg-review-soft px-4 py-3">
          <AlertTriangle size={16} className="mt-0.5 shrink-0 text-review" />
          <div>
            <p className="text-[13px] font-medium text-ink">
              Printed with {gaps.length} documented gap
              {gaps.length === 1 ? "" : "s"}
            </p>
            <p className="mt-0.5 text-[12px] text-muted">
              {citationScore}% of fields carry a citation ({completeness.cited}{" "}
              of {completeness.total}). Gaps are listed in the report rather
              than invented — close them below to strengthen the record.
            </p>
          </div>
        </div>
      )}

      {blocked && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-conflict/30 bg-conflict-soft px-4 py-3">
          <div className="flex items-start gap-2.5">
            <ShieldAlert size={16} className="mt-0.5 shrink-0 text-conflict" />
            <div>
              <p className="text-[13px] font-medium text-ink">
                Needs review — {workflow.pendingReviewCount} field
                {workflow.pendingReviewCount === 1 ? "" : "s"} held
              </p>
              <p className="mt-0.5 text-[12px] text-muted">
                Held values are excluded from the report until you decide. The
                desk will not guess them.
              </p>
            </div>
          </div>
          <Link href={stepHref(projectId, "review")}>
            <Button variant="secondary" size="sm">
              Open review <ArrowRight size={13} />
            </Button>
          </Link>
        </div>
      )}

      {notReady && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-review/30 bg-review-soft px-4 py-3">
          <div className="flex items-start gap-2.5">
            <AlertTriangle size={16} className="mt-0.5 shrink-0 text-review" />
            <div>
              <p className="text-[13px] font-medium text-ink">
                Catalog feed not processed yet
              </p>
              <p className="mt-0.5 text-[12px] text-muted">
                This job&rsquo;s deliverable is the delivery format, which is
                built from the enriched feed. Run enrichment on the Catalog
                step first — printing now would produce an empty file.
              </p>
            </div>
          </div>
          <Link href={stepHref(projectId, "catalog")}>
            <Button variant="secondary" size="sm">
              Open catalog <ArrowRight size={13} />
            </Button>
          </Link>
        </div>
      )}

      {/* Executive summary + actions — the final stage of the workflow, so it
          gets the elevated surface tier rather than the ordinary card tier. */}
      <Card className="glass-panel">
        <CardHeader className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="text-[13px] font-medium">Executive summary</p>
              {print.pending ? (
                <span className="inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-[0.08em] text-conflict">
                  ● Processing
                </span>
              ) : output ? (
                <span className="inline-flex items-center gap-1 font-mono text-[10px] uppercase tracking-[0.08em] text-verified">
                  ● Generated
                </span>
              ) : null}
            </div>
            <p className="mt-0.5 text-[12px] text-muted">
              {output
                ? `${outputFormatLabel(output.filename)} · ${output.filename}`
                : "Nothing has been printed for this job yet."}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <Button
              variant={output ? "secondary" : "primary"}
              size="sm"
              icon={
                output ? <FileOutput size={13} /> : <RefreshCw size={13} />
              }
              loading={print.pending}
              loadingLabel="Printing…"
              success={print.success}
              successLabel="Report ready"
              disabled={cannotPrint}
              onClick={() => print.run()}
            >
              {output ? "Print again" : "Print report"}
            </Button>
            <DownloadOutputButton output={output} />
            {deliveryOutput && (
              <DownloadOutputButton
                output={deliveryOutput}
                variant="secondary"
                labelPrefix="Download"
              />
            )}
          </div>
        </CardHeader>
        <CardBody>
          {deliveryOutput && project.goal === "replacement_recommendation" && (
            <div className="glass mb-3 flex flex-wrap items-center justify-between gap-2 rounded-md px-3 py-2.5">
              <div className="min-w-0">
                <p className="text-[13px] font-medium text-ink">
                  Delivery format ready
                </p>
                <p className="mt-0.5 text-[12px] text-muted">
                  {deliveryOutput.filename} — enriched replacement product
                  records in the 252-column schema.
                </p>
              </div>
              <DownloadOutputButton output={deliveryOutput} variant="primary" />
            </div>
          )}
          {blocked && (
            <p className="mb-2 text-[12px] text-review">
              Printing is disabled while holds are open.
            </p>
          )}
          {notReady && (
            <p className="mb-2 text-[12px] text-review">
              Printing is disabled until the catalog feed is enriched.
            </p>
          )}

          {print.pending && (
            <>
              <GenerationLoader className="mb-3" elapsed={print.elapsed} />
              <FullScreenLoader
                label={output ? "Printing again…" : "Generating your report…"}
                detail="ForgeData is re-deriving every publishable field and checking each one carries a citation."
                elapsed={print.elapsed}
              />
            </>
          )}

          {print.error && (
            <div className="mb-3">
              <ErrorState
                compact
                title="The report was not printed"
                error={print.errorDetail ?? new Error(print.error)}
                onRetry={() => print.run()}
                retryLabel="Print again"
              />
            </div>
          )}

          {!output && !print.error && !print.pending && (
            <p className="text-[13px] text-muted">
              Print the package when you are ready. It is built only from values
              that are both publishable and cited — anything else is written up
              as a gap instead of being invented.
            </p>
          )}

          {output && summaryLoading && (
            <p className="font-mono text-[11px] text-faint">
              Reading the report…
            </p>
          )}

          {output && !summaryLoading && summary && (
            <p className="max-w-3xl whitespace-pre-line text-[13px] leading-relaxed text-ink">
              {summary}
            </p>
          )}

          {output && !summaryLoading && !summary && (
            <p className="text-[13px] text-muted">
              The report is ready to download. A preview is not available for
              this artifact.
            </p>
          )}

          {output?.qaNotes && output.qaNotes.length > 0 && (
            <div className="mt-3 border-t border-[var(--glass-border-soft)] pt-3">
              <p className="label-caps mb-1.5">QA notes</p>
              <ul className="space-y-1">
                {output.qaNotes.map((note, i) => (
                  <li
                    key={i}
                    className="flex items-start gap-1.5 text-[12px] text-muted"
                  >
                    <AlertTriangle
                      size={12}
                      className={
                        output.status === "qa_failed"
                          ? "mt-0.5 shrink-0 text-conflict"
                          : "mt-0.5 shrink-0 text-review"
                      }
                    />
                    {note}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </CardBody>
      </Card>

      {/* Headline numbers */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        <Card>
          <CardBody className="flex items-center gap-3">
            <CompletenessGauge value={citationScore} />
            <div>
              <p className="text-[13px] font-medium">Cited</p>
              <p className="text-[12px] text-muted">
                {completeness.cited} of {completeness.total} fields
              </p>
            </div>
          </CardBody>
        </Card>
        <StatCard
          label="Questions answered"
          value={project.completionScore}
          suffix="%"
          hint="setup progress"
        />
        <StatCard
          label="Established"
          value={established.established}
          hint="status + citation"
        />
        <StatCard
          label="Gaps & withheld"
          value={completeness.gaps + completeness.withheld}
          hint="excluded from the report"
          tone={completeness.gaps + completeness.withheld > 0 ? "review" : undefined}
        />
        <StatCard
          label="Open holds"
          value={workflow.pendingReviewCount}
          hint="waiting on a person"
          tone={workflow.pendingReviewCount > 0 ? "conflict" : undefined}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Completeness">
          {completeness.total > 0 ? (
            <CompletenessDonut data={completeness} />
          ) : (
            <EmptyState
              icon={FileOutput}
              title="No fields on the record"
              description="Add a datasheet or a web source on the Evidence step, then re-scan."
            />
          )}
        </ChartCard>

        <ChartCard title="Established vs not established">
          {completeness.total > 0 ? (
            <EstablishedBar data={established} />
          ) : (
            <EmptyState
              icon={FileOutput}
              title="Nothing to compare yet"
              description="Fields appear here once sources have been read."
            />
          )}
        </ChartCard>

        <ChartCard title="Evidence coverage">
          {coverage.length > 0 ? (
            <EvidenceCoverageChart data={coverage} />
          ) : (
            <EmptyState
              icon={FileOutput}
              title="No sources yet"
              description="Uploads, web pages and your own answers all count here."
            />
          )}
        </ChartCard>

        {reviewActivity.length > 0 && (
          <ChartCard title="Review activity">
            <ReviewActivityChart data={reviewActivity} />
          </ChartCard>
        )}
      </div>

      {/* New vs old — upgrade / replacement jobs only */}
      {showComparison && (
        <Card>
          <CardHeader>
            <p className="text-[13px] font-medium">New vs old</p>
            <p className="mt-0.5 text-[12px] text-muted">
              What is installed today against what this job sourced. Rows only
              appear when both sides have a value.
            </p>
          </CardHeader>
          <CardBody className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-left text-[13px]">
                <thead>
                  <tr className="border-b border-[var(--glass-border-soft)]">
                    <th className="label-caps px-4 py-2 font-normal">Field</th>
                    <th className="label-caps px-4 py-2 font-normal">
                      Existing
                    </th>
                    <th className="label-caps px-4 py-2 font-normal">
                      Sourced now
                    </th>
                    <th className="label-caps px-4 py-2 font-normal">Change</th>
                  </tr>
                </thead>
                <tbody>
                  {comparison.map((row) => (
                    <tr
                      key={row.field}
                      className="border-b border-[var(--glass-border-soft)] last:border-b-0"
                    >
                      <td className="px-4 py-2.5 font-medium capitalize">
                        {row.field.replace(/_/g, " ")}
                      </td>
                      <td className="num px-4 py-2.5 font-mono text-muted">
                        {row.previous}
                      </td>
                      <td className="num px-4 py-2.5 font-mono">
                        {row.current}
                        {!row.currentCited && (
                          <span className="ml-1.5 font-sans text-[11px] text-review">
                            uncited
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className={
                            row.changed
                              ? "font-mono text-[11px] uppercase text-accent"
                              : "font-mono text-[11px] uppercase text-faint"
                          }
                        >
                          {row.changed ? "changed" : "same"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardBody>
        </Card>
      )}

      {/* Gaps */}
      <Card>
        <CardHeader>
          <p className="text-[13px] font-medium">
            Gaps and withheld fields ({gaps.length})
          </p>
          <p className="mt-0.5 text-[12px] text-muted">
            These print as &ldquo;not established&rdquo;. Close one by answering
            a question or by adding a source that says it out loud.
          </p>
        </CardHeader>
        <CardBody className="p-0">
          {gaps.length === 0 ? (
            <EmptyState
              icon={FileOutput}
              title="No gaps on the record"
              description="Every field carries a value and a source."
            />
          ) : (
            <ul className="divide-y divide-[var(--glass-border-soft)]">
              {gaps.map((gap) => (
                <li
                  key={gap.field}
                  className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3"
                >
                  <div className="min-w-0">
                    <p className="text-[13px] font-medium capitalize">
                      {gap.field.replace(/_/g, " ")}
                    </p>
                    <p className="mt-0.5 text-[12px] text-muted">{gap.reason}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <FieldStatusBadge
                      status={gap.status}
                      label={gap.status === "missing" ? "Gap" : undefined}
                    />
                    <Link
                      href={stepHref(
                        projectId,
                        gap.remedy === "question" ? "questions" : "evidence"
                      )}
                    >
                      <Button variant="secondary" size="sm">
                        {gap.remedy === "question"
                          ? "Answer question"
                          : "Add evidence"}
                        <ArrowRight size={13} />
                      </Button>
                    </Link>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>

      {/* Other artifacts */}
      {(outputs?.length ?? 0) > 1 && (
        <Card>
          <CardHeader>
            <p className="text-[13px] font-medium">Earlier prints</p>
          </CardHeader>
          <CardBody className="space-y-2.5">
            {outputs
              ?.filter((artifact) => artifact.id !== output?.id)
              .map((artifact) => (
                <OutputCard key={artifact.id} output={artifact} />
              ))}
          </CardBody>
        </Card>
      )}
    </div>
  );
}

function ChartCard({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <Card>
      <CardHeader>
        <p className="text-[13px] font-medium">{title}</p>
      </CardHeader>
      <CardBody>{children}</CardBody>
    </Card>
  );
}

function StatCard({
  label,
  value,
  suffix = "",
  hint,
  tone,
}: {
  label: string;
  value: number;
  suffix?: string;
  hint: string;
  tone?: "review" | "conflict";
}) {
  const numRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    const el = numRef.current;
    if (!el) return;
    const { kill } = countUp((v) => (el.textContent = `${v}${suffix}`), { to: value });
    return kill;
  }, [value, suffix]);

  return (
    <Card>
      <CardBody>
        <p className="label-caps">{label}</p>
        <p
          ref={numRef}
          className={
            "num mt-1 font-mono text-[22px] font-semibold " +
            (tone === "conflict"
              ? "text-conflict"
              : tone === "review"
              ? "text-review"
              : "text-ink")
          }
        >
          0{suffix}
        </p>
        <p className="mt-0.5 text-[12px] text-muted">{hint}</p>
      </CardBody>
    </Card>
  );
}
