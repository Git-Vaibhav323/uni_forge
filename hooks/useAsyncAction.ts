"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api";

export type AsyncStatus = "idle" | "pending" | "success" | "error";

export interface AsyncAction<Args extends unknown[], Result> {
  run: (...args: Args) => Promise<Result | undefined>;
  status: AsyncStatus;
  pending: boolean;
  /** True for a short window after success, for a button's confirm state. */
  success: boolean;
  error: string | undefined;
  errorDetail: ApiError | undefined;
  /** Seconds the current run has been going, once it stops being quick. */
  elapsed: number;
  reset: () => void;
}

/**
 * One async operation with a state machine attached.
 *
 * Every mutation in the app used to hand-roll `const [busy, setBusy]` plus a
 * `try/catch/finally` and its own error string. That produced inconsistent
 * feedback and — worse — nothing stopped a second click landing while the
 * first was still in flight, so `generateOutput` could run twice.
 *
 * This guards re-entry, tracks elapsed time so a long backend call can say how
 * long it has been waiting instead of looking dead, and never leaves state
 * behind on an unmounted component.
 *
 * It deliberately does not retry. These are creates, uploads, answers, review
 * decisions and report generation — running one twice is not free.
 */
export function useAsyncAction<Args extends unknown[], Result>(
  fn: (...args: Args) => Promise<Result>,
  options: {
    /** How long the success state shows before falling back to idle. 0 keeps it. */
    successMs?: number;
    onSuccess?: (result: Result) => void;
    onError?: (error: unknown) => void;
  } = {}
): AsyncAction<Args, Result> {
  const { successMs = 2000, onSuccess, onError } = options;

  const [status, setStatus] = useState<AsyncStatus>("idle");
  const [error, setError] = useState<string>();
  const [errorDetail, setErrorDetail] = useState<ApiError>();
  const [elapsed, setElapsed] = useState(0);

  const mounted = useRef(true);
  const inFlight = useRef(false);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const onSuccessRef = useRef(onSuccess);
  onSuccessRef.current = onSuccess;
  const onErrorRef = useRef(onError);
  onErrorRef.current = onError;

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  // Only ticks while pending, so an idle screen schedules no timers at all.
  useEffect(() => {
    if (status !== "pending") {
      setElapsed(0);
      return;
    }
    const started = Date.now();
    const timer = setInterval(() => {
      if (mounted.current) setElapsed(Math.floor((Date.now() - started) / 1000));
    }, 1000);
    return () => clearInterval(timer);
  }, [status]);

  useEffect(() => {
    if (status !== "success" || successMs <= 0) return;
    const timer = setTimeout(() => {
      if (mounted.current) setStatus("idle");
    }, successMs);
    return () => clearTimeout(timer);
  }, [status, successMs]);

  const run = useCallback(async (...args: Args) => {
    // A second click while the first is still running is almost always the
    // user thinking nothing happened. Swallow it rather than firing again.
    if (inFlight.current) return undefined;
    inFlight.current = true;

    setStatus("pending");
    setError(undefined);
    setErrorDetail(undefined);

    try {
      const result = await fnRef.current(...args);
      if (mounted.current) setStatus("success");
      onSuccessRef.current?.(result);
      return result;
    } catch (err) {
      if (mounted.current) {
        setStatus("error");
        setError(
          err instanceof ApiError
            ? err.message
            : err instanceof Error
            ? err.message
            : String(err)
        );
        setErrorDetail(err instanceof ApiError ? err : undefined);
      }
      onErrorRef.current?.(err);
      if (process.env.NODE_ENV !== "production") {
        // The readable message goes on screen; the raw failure goes here so a
        // developer can still tell frontend from backend.
        console.error("[ForgeData] action failed", err);
      }
      return undefined;
    } finally {
      inFlight.current = false;
    }
  }, []);

  const reset = useCallback(() => {
    setStatus("idle");
    setError(undefined);
    setErrorDetail(undefined);
  }, []);

  return {
    run,
    status,
    pending: status === "pending",
    success: status === "success",
    error,
    errorDetail,
    elapsed,
    reset,
  };
}
