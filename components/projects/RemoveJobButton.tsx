"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type MouseEvent } from "react";
import * as api from "@/lib/api";
import { Button } from "@/components/ui/Button";

const CONFIRM_WINDOW_MS = 4500;

/**
 * Two-step inline confirm instead of a native `window.confirm()` popup — a
 * browser dialog reads as a bug against a glass UI. First click morphs the
 * label to "Confirm remove?"; a second click within `CONFIRM_WINDOW_MS`
 * commits the same `api.deleteProject` call as before. Left alone, it reverts
 * to idle on its own — nothing sits "armed" indefinitely.
 */
export function RemoveJobButton({
  projectId,
  projectName,
  redirectTo,
  onRemoved,
  size = "sm",
}: {
  projectId: string;
  projectName: string;
  redirectTo?: string;
  onRemoved?: () => void;
  size?: "sm" | "md";
}) {
  const router = useRouter();
  const [state, setState] = useState<"idle" | "confirming" | "busy">("idle");
  const revertTimer = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => () => clearTimeout(revertTimer.current), []);

  async function onClick(event: MouseEvent) {
    event.preventDefault();
    event.stopPropagation();

    if (state === "idle") {
      setState("confirming");
      revertTimer.current = setTimeout(() => setState("idle"), CONFIRM_WINDOW_MS);
      return;
    }
    if (state !== "confirming") return;

    clearTimeout(revertTimer.current);
    setState("busy");
    try {
      await api.deleteProject(projectId);
      onRemoved?.();
      if (redirectTo) {
        router.push(redirectTo);
      }
    } catch (err) {
      setState("idle");
      window.alert(
        err instanceof Error ? err.message : "Could not remove this job."
      );
    }
  }

  return (
    <Button
      type="button"
      variant="danger"
      size={size}
      disabled={state === "busy"}
      onClick={onClick}
      aria-label={
        state === "confirming"
          ? `Confirm removing “${projectName}”`
          : `Remove “${projectName}”`
      }
      title={
        state === "confirming"
          ? "This deletes the job, its questions, and stored PDFs. This cannot be undone."
          : undefined
      }
    >
      {state === "busy" ? "Removing…" : state === "confirming" ? "Confirm remove?" : "Remove job"}
    </Button>
  );
}
