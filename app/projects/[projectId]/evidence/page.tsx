"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, FileText, Globe, RefreshCw, UploadCloud } from "lucide-react";
import * as api from "@/lib/api";
import { useJobStep } from "@/components/job/JobProvider";
import { useAsyncAction } from "@/hooks/useAsyncAction";
import { AddWebSourceCard } from "@/components/evidence/AddWebSourceCard";
import { AttributeTable } from "@/components/evidence/AttributeTable";
import { EvidencePanel } from "@/components/evidence/EvidencePanel";
import { UploadDropzone } from "@/components/projects/UploadDropzone";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorState } from "@/components/shared/ErrorState";
import { RunningOperation } from "@/components/shared/RunningOperation";
import { UploadLoader, type UploadProgress } from "@/components/shared/UploadLoader";
import { SkeletonTableRows } from "@/components/ui/Skeleton";
import { hasUsableOutput, stepAfterEvidence, stepHref } from "@/lib/workflow";

/**
 * Jobs whose sources have already been read once in this browser session.
 *
 * This lived in a `useRef` before, which meant it reset every time the step
 * unmounted: navigating Evidence → Questions → Evidence re-ran a full
 * server-side re-read of every PDF on the job. On a feed that is minutes of
 * work, fired by a navigation the user did not connect to it. Session scope is
 * the honest scope — the guard is about "have we already offered to do this",
 * which outlives any one mount.
 */
const autoScanned = new Set<string>();

/**
 * Step 3: sources in, cited fields out.
 *
 * "Continue" is the branch point of the whole workflow — a hold sends the job
 * to Review, anything else prints the report (if it has not been printed yet)
 * and lands on the dashboard.
 */
export default function EvidenceStepPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { projectId } = params;
  const router = useRouter();
  const toast = useToast();
  const {
    project,
    attributes,
    reviewItems,
    outputs,
    loadingAny,
    refreshProject,
    refreshAttributes,
    refreshReviewItems,
    refreshOutputs,
  } = useJobStep("evidence");

  const [selectedId, setSelectedId] = useState<string>();
  const [files, setFiles] = useState<File[]>([]);
  const [progress, setProgress] = useState<UploadProgress[]>([]);

  const loading = attributes === undefined;
  const documents = project?.documents ?? [];
  const docCount = documents.length;
  const webDocs = documents.filter((d) => d.type === "web" || Boolean(d.sourceUrl));
  const fileDocs = documents.filter((d) => d.type !== "web" && !d.sourceUrl);

  // --- reading the sources -------------------------------------------------

  const scan = useAsyncAction(
    async () => {
      autoScanned.add(projectId);
      return api.extractAttributes(projectId);
    },
    {
      successMs: 0,
      onSuccess: () => {
        refreshAttributes();
        refreshProject();
        refreshReviewItems();
      },
    }
  );

  const runScan = scan.run;

  // First visit with files but nothing read yet: read them once, so the step is
  // not blank for no reason. Guarded at session scope, not mount scope.
  useEffect(() => {
    if (loading || scan.pending) return;
    if (!attributes) return;
    if (attributes.length > 0) return;
    if (docCount === 0) return;
    if (autoScanned.has(projectId)) return;
    runScan();
  }, [attributes, loading, docCount, projectId, scan.pending, runScan]);

  useEffect(() => {
    if (attributes && attributes.length > 0 && !selectedId) {
      setSelectedId(attributes[0]!.id);
    }
  }, [attributes, selectedId]);

  // --- uploading -----------------------------------------------------------

  const upload = useAsyncAction(
    async (pending: File[]) => {
      setProgress(
        pending.map((f) => ({
          name: f.name,
          percent: 0,
          state: "uploading" as const,
        }))
      );

      const mark = (name: string, patch: Partial<UploadProgress>) =>
        setProgress((rows) =>
          rows.map((row) => (row.name === name ? { ...row, ...patch } : row))
        );

      // Uploaded together rather than one after another: the old sequential
      // loop made three files take three round trips end to end.
      const results = await Promise.allSettled(
        pending.map((file) =>
          api
            .uploadDocument(projectId, file, undefined, (percent) =>
              mark(file.name, {
                percent,
                state: percent === 100 ? "processing" : "uploading",
              })
            )
            .then((res) => {
              mark(file.name, { state: "done", percent: 100 });
              return res;
            })
            .catch((err) => {
              mark(file.name, {
                state: "error",
                error: err instanceof Error ? err.message : String(err),
              });
              throw err;
            })
        )
      );
      const failed = results.flatMap((r, i) =>
        r.status === "rejected" ? [{ file: pending[i]!, reason: r.reason }] : []
      );
      // Keep whatever failed in the tray so it can be retried; drop the rest.
      setFiles(failed.map((f) => f.file));
      refreshProject();
      if (failed.length === results.length) {
        throw failed[0]!.reason;
      }
      return { uploaded: results.length - failed.length, failed };
    },
    {
      successMs: 0,
      onSuccess: (result) => {
        if (!result) return;
        if (result.failed.length > 0) {
          toast.error(
            `${result.failed.length} of ${
              result.uploaded + result.failed.length
            } files failed`,
            "They are still listed above — try them again."
          );
        } else {
          toast.success(
            `${result.uploaded} source${result.uploaded === 1 ? "" : "s"} added`,
            "Reading them now."
          );
          // The rows have served their purpose; the field table below is the
          // record now. Failures stay so they can be read and retried.
          setTimeout(() => setProgress([]), 1600);
        }
        runScan();
      },
    }
  );

  const handleWebAdded = useCallback(() => {
    refreshProject();
    runScan();
  }, [refreshProject, runScan]);

  // --- continuing ----------------------------------------------------------

  const goToReport = useCallback(() => {
    router.push(stepHref(projectId, "report"));
  }, [router, projectId]);

  const advance = useAsyncAction(
    async () => {
      if (!project) return undefined;
      return api.generateOutput(projectId, project.goal);
    },
    {
      successMs: 0,
      onSuccess: () => {
        refreshOutputs();
        refreshProject();
        goToReport();
      },
      onError: () => {
        // The dashboard explains what went wrong; stalling here would strand
        // the user on a step they have finished.
        goToReport();
      },
    }
  );

  function handleContinue() {
    const next = stepAfterEvidence(project, reviewItems);
    if (next === "review") {
      router.push(stepHref(projectId, "review"));
      return;
    }
    if (!project || hasUsableOutput(outputs)) {
      goToReport();
      return;
    }
    advance.run();
  }

  const selected = attributes?.find((a) => a.id === selectedId);
  const showTableSkeleton = loading && !attributes;

  return (
    <div className="space-y-4">
      {scan.pending && (
        <RunningOperation
          label={`Reading ${docCount} source${docCount === 1 ? "" : "s"}`}
          elapsed={scan.elapsed}
          hint="Every page is read and quoted rather than summarised, so this scales with how much you uploaded. The rest of the step stays usable."
        />
      )}

      {scan.error && (
        <ErrorState
          title="The sources could not be read"
          error={scan.errorDetail ?? new Error(scan.error)}
          onRetry={() => runScan()}
          retryLabel="Read again"
        />
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <UploadCloud size={14} className="text-muted" />
              <div>
                <p className="text-[13px] font-medium">Upload sources</p>
                <p className="mt-0.5 text-[12px] text-muted">
                  PDFs, nameplate photos, spreadsheets. Each one is read and
                  quoted, never summarised into a guess.
                </p>
              </div>
            </div>
          </CardHeader>
          <CardBody className="space-y-3">
            <UploadDropzone files={files} onFilesChange={setFiles} />
            {progress.length > 0 && <UploadLoader files={progress} />}
            {upload.error && (
              <ErrorState
                compact
                title="Upload failed"
                error={upload.errorDetail ?? new Error(upload.error)}
                onRetry={() => upload.run(files)}
              />
            )}
            {files.length > 0 && (
              <Button
                variant="secondary"
                size="sm"
                loading={upload.pending}
                loadingLabel={`Uploading ${files.length} file${
                  files.length === 1 ? "" : "s"
                }…`}
                disabled={scan.pending}
                onClick={() => upload.run(files)}
              >
                {`Upload ${files.length} file${
                  files.length === 1 ? "" : "s"
                } and re-scan`}
              </Button>
            )}
          </CardBody>
        </Card>

        <AddWebSourceCard
          projectId={projectId}
          onAdded={handleWebAdded}
          disabled={scan.pending}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="overflow-hidden lg:col-span-2">
          <CardHeader className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-[13px] font-medium">Fields on the record</p>
              <p className="mt-0.5 text-[12px] text-muted">
                A value without a source is not shown as fact. Where two sources
                disagree, the field becomes a hold instead of a winner.
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              icon={<RefreshCw size={13} />}
              loading={scan.pending}
              loadingLabel="Reading sources…"
              disabled={docCount === 0}
              onClick={() => runScan()}
            >
              Re-scan documents
            </Button>
          </CardHeader>

          {docCount > 0 && (
            <div className="flex flex-wrap gap-x-4 gap-y-1 border-b border-[var(--glass-border-soft)] px-4 py-2 text-[11px] text-muted">
              <span className="inline-flex items-center gap-1">
                <FileText size={11} /> {fileDocs.length} file
                {fileDocs.length === 1 ? "" : "s"}
              </span>
              <span className="inline-flex items-center gap-1">
                <Globe size={11} /> {webDocs.length} web
                {webDocs.length === 1 ? "" : " sources"}
              </span>
            </div>
          )}

          {showTableSkeleton && <SkeletonTableRows rows={6} cols={4} />}

          {!showTableSkeleton && attributes && attributes.length === 0 && (
            <EmptyState
              icon={FileText}
              title={docCount === 0 ? "No sources yet" : "Nothing could be read"}
              description={
                docCount === 0
                  ? "Upload a datasheet or paste a catalog URL above, then re-scan. You can also continue without evidence — the report will say what is missing."
                  : "The current sources produced no labelled facts. Try a different page, or paste the HTML for a JS-heavy site."
              }
            />
          )}

          {!showTableSkeleton && attributes && attributes.length > 0 && (
            <div className="overflow-x-auto">
              <AttributeTable
                attributes={attributes}
                selectedId={selectedId}
                onSelect={setSelectedId}
              />
            </div>
          )}
        </Card>

        <Card className="h-fit">
          <CardBody>
            <EvidencePanel attribute={selected} />
          </CardBody>
        </Card>
      </div>

      {advance.pending && (
        <RunningOperation
          label="Printing the report"
          elapsed={advance.elapsed}
          hint="The desk is re-deriving the record and building the file. You do not have to wait here."
        >
          <Button variant="secondary" size="sm" onClick={goToReport}>
            Open report anyway
          </Button>
        </RunningOperation>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-[12px] text-muted">
          {stepAfterEvidence(project, reviewItems) === "review"
            ? "Conflicts are waiting — continuing takes you to review first."
            : "Continuing prints the report and opens the dashboard."}
        </p>
        <Button
          variant="primary"
          loading={advance.pending}
          loadingLabel="Printing…"
          disabled={scan.pending || loadingAny}
          onClick={handleContinue}
        >
          Continue
          <ArrowRight size={14} />
        </Button>
      </div>
    </div>
  );
}
