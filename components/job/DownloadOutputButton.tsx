"use client";

import { useState } from "react";
import { Download } from "lucide-react";
import * as api from "@/lib/api";
import type { OutputArtifact } from "@/lib/types";
import { outputFormatLabel } from "@/lib/analytics";
import { Button } from "@/components/ui/Button";

/**
 * Downloads an artifact and names the format it is about to hand over, so the
 * button never says just "Download" without saying of what.
 */
export function DownloadOutputButton({
  output,
  size = "sm",
  variant = "primary",
  labelPrefix = "Download",
}: {
  output: OutputArtifact | undefined;
  size?: "sm" | "md";
  variant?: "primary" | "secondary";
  labelPrefix?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  if (!output?.downloadUrl) return null;

  const label = outputFormatLabel(output.filename);

  async function handleClick() {
    if (!output) return;
    setBusy(true);
    setError(undefined);
    try {
      await api.downloadOutput(output);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-end">
      <Button
        variant={variant}
        size={size}
        disabled={busy}
        onClick={handleClick}
        aria-label={`${labelPrefix} ${label}: ${output.filename}`}
      >
        <Download size={14} />
        {busy ? "Downloading…" : `${labelPrefix} ${label}`}
      </Button>
      {error && (
        <p className="mt-1 max-w-xs text-right text-[11px] text-conflict">
          {error}
        </p>
      )}
    </div>
  );
}
