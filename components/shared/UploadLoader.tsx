"use client";

import { Check, FileText, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export interface UploadProgress {
  name: string;
  /** Real byte percentage, or undefined when the browser can't measure it. */
  percent: number | undefined;
  state: "uploading" | "processing" | "done" | "error";
  error?: string;
}

/**
 * Per-file upload state.
 *
 * The percentage comes from `XMLHttpRequest.upload.onprogress` — actual bytes
 * on the wire — so the bar is real. Once the last byte is sent the number stops
 * being meaningful (the server is now reading the file, and that has no
 * progress channel), so the row switches to an indeterminate "Processing"
 * rather than parking at 100% pretending to still be measuring something.
 */
export function UploadLoader({ files }: { files: UploadProgress[] }) {
  if (files.length === 0) return null;

  return (
    <ul
      role="status"
      aria-live="polite"
      className="divide-y divide-[var(--glass-border-soft)] border border-[var(--glass-border-soft)]"
    >
      {files.map((file) => (
        <li key={file.name} className="px-3 py-2.5">
          <div className="flex items-center gap-2">
            <StateIcon state={file.state} />
            <span className="min-w-0 flex-1 truncate text-[13px]">
              {file.name}
            </span>
            <span
              className={cn(
                "num shrink-0 font-mono text-[11px]",
                file.state === "processing" ? "text-conflict" : "text-faint"
              )}
            >
              {file.state === "done"
                ? "Added"
                : file.state === "error"
                ? "Failed"
                : file.state === "processing"
                ? "● Processing"
                : file.percent !== undefined
                ? `${file.percent}%`
                : "Uploading"}
            </span>
          </div>

          {(file.state === "uploading" || file.state === "processing") && (
            <div className="relative mt-1.5 h-0.5 overflow-hidden bg-line">
              {file.state === "uploading" && file.percent !== undefined ? (
                <div
                  className="h-full origin-left bg-accent transition-transform duration-200 ease-out"
                  style={{ transform: `scaleX(${file.percent / 100})` }}
                />
              ) : (
                <div className="absolute inset-y-0 w-1/3 animate-indeterminate-bar bg-conflict" />
              )}
            </div>
          )}

          {file.state === "error" && file.error && (
            <p className="mt-1 text-[11px] text-conflict">{file.error}</p>
          )}
        </li>
      ))}
    </ul>
  );
}

function StateIcon({ state }: { state: UploadProgress["state"] }) {
  if (state === "done") {
    return (
      <span className="grid h-4 w-4 shrink-0 animate-scale-in place-items-center rounded-full bg-verified text-accent-contrast">
        <Check size={10} strokeWidth={3} />
      </span>
    );
  }
  if (state === "error") {
    return <FileText size={14} className="shrink-0 text-conflict" />;
  }
  return (
    <Loader2
      size={14}
      className={cn(
        "shrink-0 animate-spin",
        state === "processing" ? "text-conflict" : "text-muted"
      )}
    />
  );
}
