"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, FileText, Globe, UploadCloud } from "lucide-react";
import * as api from "@/lib/api";
import { useJobStep } from "@/components/job/JobProvider";
import { UploadDropzone } from "@/components/projects/UploadDropzone";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/shared/EmptyState";
import { PROJECT_GOAL_LABELS } from "@/lib/types";
import { formatDate } from "@/lib/utils";
import { stepHref } from "@/lib/workflow";

/**
 * Step 1 of the workflow: what the job was opened as.
 *
 * Reached by stepping back rather than by creating a job — creation now
 * forwards straight to Questions. Files can still be added here because that
 * is where a user expects "what I already have" to live.
 */
export default function SetupStepPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { projectId } = params;
  const { project, workflow, refreshProject, refreshAttributes } =
    useJobStep("setup");
  const [files, setFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string>();

  if (!project) return null;

  async function upload() {
    if (files.length === 0) return;
    setUploading(true);
    setError(undefined);
    try {
      for (const file of files) {
        await api.uploadDocument(projectId, file);
      }
      setFiles([]);
      refreshProject();
      refreshAttributes();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setUploading(false);
    }
  }

  const nextHref = stepHref(
    projectId,
    workflow.openQuestionCount > 0 ? "questions" : "evidence"
  );

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Card>
        <CardHeader>
          <p className="text-[13px] font-medium">How this job was opened</p>
        </CardHeader>
        <CardBody className="grid gap-3 sm:grid-cols-2">
          <Detail label="Job name" value={project.name} />
          <Detail
            label="Work type"
            value={project.category.replace(/_/g, " ")}
          />
          <Detail
            label="Deliverable"
            value={PROJECT_GOAL_LABELS[project.goal]}
          />
          <Detail label="Opened" value={formatDate(project.createdAt)} />
        </CardBody>
      </Card>

      <Card>
        <CardHeader>
          <p className="text-[13px] font-medium">
            Files on the job ({project.documents.length})
          </p>
          <p className="mt-0.5 text-[12px] text-muted">
            Anything here is read on the Evidence step and cited field by field.
          </p>
        </CardHeader>
        <CardBody className="p-0">
          {project.documents.length === 0 ? (
            <EmptyState
              icon={UploadCloud}
              title="Nothing uploaded yet"
              description="A datasheet, a nameplate photo, or a half-finished CSV all work. You can also add a web URL on the Evidence step."
            />
          ) : (
            <ul className="divide-y divide-[var(--glass-border-soft)]">
              {project.documents.map((doc) => (
                <li
                  key={doc.id}
                  className="flex items-center gap-3 px-4 py-2.5 text-[13px]"
                >
                  {doc.sourceUrl ? (
                    <Globe size={14} className="shrink-0 text-faint" />
                  ) : (
                    <FileText size={14} className="shrink-0 text-faint" />
                  )}
                  <span className="min-w-0 flex-1 truncate">
                    {doc.sourceUrl || doc.filename}
                  </span>
                  <span className="font-mono text-[11px] uppercase text-faint">
                    {doc.type.replace(/_/g, " ")}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader>
          <p className="text-[13px] font-medium">Add more files</p>
        </CardHeader>
        <CardBody className="space-y-3">
          <UploadDropzone files={files} onFilesChange={setFiles} />
          {error && <p className="text-[12px] text-conflict">{error}</p>}
          {files.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              disabled={uploading}
              onClick={upload}
            >
              {uploading
                ? "Uploading…"
                : `Upload ${files.length} file${files.length === 1 ? "" : "s"}`}
            </Button>
          )}
        </CardBody>
      </Card>

      <div className="flex justify-end">
        <Link href={nextHref}>
          <Button variant="primary">
            {workflow.openQuestionCount > 0
              ? "Continue to questions"
              : "Continue to evidence"}
            <ArrowRight size={14} />
          </Button>
        </Link>
      </div>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="label-caps">{label}</p>
      <p className="mt-0.5 text-[13px] capitalize text-ink">{value}</p>
    </div>
  );
}
