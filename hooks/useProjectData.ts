"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "@/lib/api";
import { ApiError } from "@/lib/api";
import type {
  Attribute,
  CatalogPage,
  OutputArtifact,
  Project,
  Question,
  ReviewItem,
} from "@/lib/types";

/**
 * One resource, loaded once per job and refreshable after a mutation.
 *
 * Two things here are load-bearing for how the app feels:
 *
 * **`refresh` is stable.** It used to be a fresh arrow function on every
 * render, which meant the object this hook returns changed identity every
 * render, which meant `JobProvider`'s `useMemo` never held and every consumer
 * of `useJob()` re-rendered constantly. `useCallback` with an empty dependency
 * list fixes that at the source.
 *
 * **A refresh keeps the old data on screen.** `loading` is only true for the
 * very first read; a refresh after answering a question sets `refreshing`
 * instead, so the step shows the previous answer list with a quiet activity
 * hint rather than collapsing to a skeleton and jumping the layout.
 */
export interface Loadable<T> {
  data: T | undefined;
  /** First read for this key — there is nothing to show yet. */
  loading: boolean;
  /** A later read while `data` is still on screen. */
  refreshing: boolean;
  error: string | undefined;
  /** The raw failure, for callers that branch on a status code. */
  errorDetail: ApiError | undefined;
  refresh: () => void;
}

function messageFor(err: unknown): { message: string; detail: ApiError | undefined } {
  if (err instanceof ApiError) return { message: err.message, detail: err };
  return { message: err instanceof Error ? err.message : String(err), detail: undefined };
}

/**
 * Shared machinery for the five per-job resources.
 *
 * `identity` is what the data on screen *belongs to* — change it and the old
 * data is wrong, so it is cleared and this counts as a first load. `params`
 * are things that only re-shape the same request, like a catalog page offset;
 * changing those keeps the current rows visible while the next page lands, so
 * paging does not blink.
 */
function useResource<T>(
  load: () => Promise<T>,
  identity: unknown[],
  params: unknown[] = []
): Loadable<T> {
  const [data, setData] = useState<T>();
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string>();
  const [errorDetail, setErrorDetail] = useState<ApiError>();
  const [tick, setTick] = useState(0);

  // Held in a ref so the effect does not re-run when the caller passes a new
  // closure — the dependency list below is the real identity of the request.
  const loadRef = useRef(load);
  loadRef.current = load;

  // Distinguishes "the data on screen is now for a different thing" from
  // "read the same thing again".
  const identityRef = useRef<string>();
  const identityKey = JSON.stringify(identity);
  const paramsKey = JSON.stringify(params);

  useEffect(() => {
    let cancelled = false;
    const identityChanged = identityRef.current !== identityKey;
    identityRef.current = identityKey;

    if (identityChanged) {
      setLoading(true);
      setData(undefined);
    } else {
      setRefreshing(true);
    }
    setError(undefined);
    setErrorDetail(undefined);

    loadRef
      .current()
      .then((value) => {
        if (cancelled) return;
        setData(value);
      })
      .catch((err) => {
        if (cancelled) return;
        const { message, detail } = messageFor(err);
        setError(message);
        setErrorDetail(detail);
      })
      .finally(() => {
        if (cancelled) return;
        setLoading(false);
        setRefreshing(false);
      });

    return () => {
      cancelled = true;
    };
  }, [identityKey, paramsKey, tick]);

  const refresh = useCallback(() => setTick((t) => t + 1), []);
  return { data, loading, refreshing, error, errorDetail, refresh };
}

export function useProject(projectId: string): Loadable<Project> {
  // `getProject` resolves undefined for a job that no longer exists, which is
  // the same shape as "not loaded yet" — the shell tells them apart by asking
  // whether the read has finished.
  return useResource<Project>(
    () => api.getProject(projectId) as Promise<Project>,
    [projectId]
  );
}

export function useAttributes(projectId: string): Loadable<Attribute[]> {
  return useResource(() => api.listAttributes(projectId), [projectId]);
}

export function useQuestions(projectId: string): Loadable<Question[]> {
  return useResource(() => api.listQuestions(projectId), [projectId]);
}

export function useReviewItems(projectId: string): Loadable<ReviewItem[]> {
  return useResource(() => api.listReviewItems(projectId), [projectId]);
}

export function useOutputs(projectId: string): Loadable<OutputArtifact[]> {
  return useResource(() => api.listOutputs(projectId), [projectId]);
}

/**
 * A page of enriched catalog rows.
 *
 * Unlike the other hooks this one takes paging and filter arguments, because a
 * feed is a thousand rows wide and the table pages through it rather than
 * holding it all. Changing page keeps the current rows visible until the next
 * page lands, so the table does not blink on every click.
 */
export function useCatalogPage(
  projectId: string,
  options: { offset?: number; limit?: number; status?: string } = {}
): Loadable<CatalogPage> {
  const { offset = 0, limit = 50, status } = options;
  return useResource(
    () => api.listCatalogLines(projectId, { offset, limit, status }),
    [projectId],
    [offset, limit, status]
  );
}
