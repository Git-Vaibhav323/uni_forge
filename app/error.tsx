"use client";

import { useEffect } from "react";
import { ErrorState } from "@/components/shared/ErrorState";

/**
 * Last line of defence: a render-time crash anywhere in the app.
 *
 * Next.js remounts the segment when `reset()` is called, so the user gets a
 * real way out instead of a blank page and a console trace they cannot see.
 */
export default function AppError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("[ForgeData] render error", error);
  }, [error]);

  return (
    <div className="px-4 py-6 sm:px-6">
      <ErrorState
        title="This screen stopped responding"
        error={error}
        onRetry={reset}
        retryLabel="Reload this screen"
      />
    </div>
  );
}
