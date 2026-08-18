"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, FileText, Globe, UploadCloud } from "lucide-react";
import * as api from "@/lib/api";
import { useJobStep } from "@/components/job/JobProvider";
import { AddWebSourceCard } from "@/components/evidence/AddWebSourceCard";
import { AttributeTable } from "@/components/evidence/AttributeTable";
import { EvidencePanel } from "@/components/evidence/EvidencePanel";
import { UploadDropzone } from "@/components/projects/UploadDropzone";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/shared/EmptyState";
import { hasUsableOutput, stepAfterEvidence, stepHref } from "@/lib/workflow";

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
  const {
    project,
    attributes,
    reviewItems,
    outputs,
    refreshProject,
    refreshAttributes,
    refreshReviewItems,
    refreshOutputs,
  } = useJobStep("evidence");

  const [selectedId, setSelectedId] = useState<string>();
  const [scanning, setScanning] = useState(false);
  const [scanError, setScanError] = useState<string>();
  const [files, setFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string>();
  const [advancing, setAdvancing] = useState(false);
  const [advanceError, setAdvanceError] = useState<string>();
  const autoTried = useRef(false);

  const loading = attributes === undefined;
  const documents = project?.documents ?? [];
  const docCount = documents.length;
  const webDocs = documents.filter((d) => d.type === "web" || Boolean(d.sourceUrl));
  const fileDocs = documents.filter((d) => d.type !== "web" && !d.sourceUrl);

  async function runScan() {
    setScanning(true);
    setScanError(undefined);
    try {
      await api.extractAttributes(projectId);
      refreshAttributes();
      refreshProject();
      refreshReviewItems();
    } catch (err) {
      setScanError(err instanceof Error ? err.message : String(err));
    } finally {
      setScanning(false);
    }
  }

  async function handleUpload() {
    if (files.length === 0) return;
    setUploading(true);
    setUploadError(undefined);
    try {
      for (const file of files) {
        await api.uploadDocument(projectId, file);
      }
      setFiles([]);
      refreshProject();
      await runScan();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : String(err));
    } finally {
      setUploading(false);
    }
  }

  async function handleWebAdded() {
    refreshProject();
    await runScan();
  }

  /**
   * Continue: hold → Review, otherwise make sure a report exists and open the
   * dashboard. A failed print still moves on; the dashboard explains why.
   */
  async function handleContinue() {
    const next = stepAfterEvidence(project, reviewItems);
    if (next === "review") {
      router.push(stepHref(projectId, "review"));
      return;
    }

    setAdvancing(true);
    setAdvanceError(undefined);
    try {
      if (project && !hasUsableOutput(outputs)) {
        await api.generateOutput(projectId, project.goal);
        refreshOutputs();
        refreshProject();
      }
    } catch (err) {
      setAdvanceError(err instanceof Error ? err.message : String(err));
    } finally {
      setAdvancing(false);
      router.push(stepHref(projectId, "report"));
    }
  }

  // First visit with files but no extraction yet: read the sources once so the
  // step is not blank for no reason.
  useEffect(() => {
    if (autoTried.current) return;
    if (loading || scanning) return;
    if (!attributes) return;
    if (attributes.length === 0 && docCount > 0) {
      autoTried.current = true;
      runScan();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attributes, loading, docCount]);

  useEffect(() => {
    if (attributes && attributes.length > 0 && !selectedId) {
      setSelectedId(attributes[0]!.id);
    }
  }, [attributes, selectedId]);

  const selected = attributes?.find((a) => a.id === selectedId);
  const busy = scanning || (loading && !attributes);

  return (
    <div className="space-y-4">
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
            {uploadError && (
              <p className="text-[12px] text-conflict">{uploadError}</p>
            )}
            {files.length > 0 && (
              <Button
                variant="secondary"
                size="sm"
                disabled={uploading || scanning}
                onClick={handleUpload}
              >
                {uploading
                  ? "Uploading…"
                  : `Upload ${files.length} file${
                      files.length === 1 ? "" : "s"
                    } and re-scan`}
              </Button>
            )}
          </CardBody>
        </Card>

        <AddWebSourceCard
          projectId={projectId}
          onAdded={handleWebAdded}
          disabled={scanning}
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
              disabled={scanning || docCount === 0}
              onClick={runScan}
            >
              {scanning ? "Reading sources…" : "Re-scan documents"}
            </Button>
          </CardHeader>

          {docCount > 0 && (
            <div className="flex flex-wrap gap-x-4 gap-y-1 border-b border-line px-4 py-2 text-[11px] text-muted">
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

          {scanError && (
            <p className="px-4 py-3 text-[13px] text-conflict">
              Could not read the documents. {scanError}
            </p>
          )}

          {busy && (
            <p className="px-4 py-6 font-mono text-[11px] text-faint">
              {scanning
                ? "Reading documents and web pages, citing fields…"
                : "Reading fields…"}
            </p>
          )}

          {!busy && attributes && attributes.length === 0 && (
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

          {!busy && attributes && attributes.length > 0 && (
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

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-[12px] text-muted">
          {stepAfterEvidence(project, reviewItems) === "review"
            ? "Conflicts are waiting — continuing takes you to review first."
            : "Continuing prints the report and opens the dashboard."}
        </p>
        <div className="flex flex-col items-end">
          <Button
            variant="primary"
            disabled={advancing || scanning}
            onClick={handleContinue}
          >
            {advancing ? "Printing…" : "Continue"}
            <ArrowRight size={14} />
          </Button>
          {advanceError && (
            <p className="mt-1 max-w-sm text-right text-[11px] text-conflict">
              {advanceError}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
