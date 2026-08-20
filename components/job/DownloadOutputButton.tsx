"use client";

import { Download } from "lucide-react";
import * as api from "@/lib/api";
import type { OutputArtifact } from "@/lib/types";
import { outputFormatLabel } from "@/lib/analytics";
import { useAsyncAction } from "@/hooks/useAsyncAction";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";

/**
 * Downloads an artifact and names the format it is about to hand over, so the
 * button never says just "Download" without saying of what.
 *
 * The fetch pulls the whole file into a blob before the browser save dialog
 * appears, which on a 250-column delivery CSV is a real wait. The button
 * therefore reports its own pending state and refuses a second click — two
 * clicks used to mean two full downloads of the same file.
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
  const toast = useToast();
  const download = useAsyncAction(
    async () => {
      if (!output) return;
      await api.downloadOutput(output);
    },
    {
      onError: (err) => {
        toast.error(
          "Download failed",
          err instanceof Error ? err.message : String(err)
        );
      },
    }
  );

  if (!output?.downloadUrl) return null;

  const label = outputFormatLabel(output.filename);

  return (
    <Button
      variant={variant}
      size={size}
      icon={<Download size={14} />}
      loading={download.pending}
      loadingLabel={
        download.elapsed >= 3 ? `Preparing… ${download.elapsed}s` : "Preparing…"
      }
      success={download.success}
      successLabel="Saved"
      onClick={() => download.run()}
      aria-label={`${labelPrefix} ${label}: ${output.filename}`}
    >
      {`${labelPrefix} ${label}`}
    </Button>
  );
}
