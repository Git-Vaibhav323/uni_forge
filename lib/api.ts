import type {
  Attribute,
  CatalogPage,
  CatalogSummary,
  OutputArtifact,
  Project,
  ProjectGoal,
  Question,
  ReviewItem,
  ReviewStatus,
} from "./types";
import {
  mockAttributes,
  mockCatalogPage,
  mockOutputs,
  mockProjects,
  mockQuestions,
  mockReviewItems,
} from "./mock-data";
import { simulateLatency } from "./utils";

/**
 * The Supabase access token for the current session, or undefined when
 * signed out / auth is unconfigured / running server-side (there is no
 * session to read there).
 *
 * Every write this app makes is user-scoped now — the gateway checks project
 * ownership against this same token (see backend/gateway/auth.py) — so every
 * request needs it, not just the ones a component thinks of as "protected".
 */
async function getAccessToken(): Promise<string | undefined> {
  if (typeof window === "undefined") return undefined;
  try {
    const { createClient } = await import("./supabase/client");
    const supabase = createClient();
    const { data } = await supabase.auth.getSession();
    return data.session?.access_token;
  } catch {
    return undefined;
  }
}

/**
 * Thin API client.
 *
 * If NEXT_PUBLIC_API_BASE_URL is set, every function below calls the real
 * backend at the documented REST path (see backend/README.md and
 * context.md → "API contract"). If it's unset, functions read/write an
 * in-memory copy of lib/mock-data.ts so the UI is fully clickable without
 * a backend running.
 *
 * Swap-over plan: once the backend implements a route, nothing in the
 * components needs to change — only the fetch call inside the matching
 * function here.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL;
const USE_MOCK = !API_BASE;

// Lightweight request layer: dedupe concurrent identical GETs and serve a
// very short-lived cache so switching tabs (Overview ↔ Questions ↔ Evidence)
// feels instant instead of re-hitting a remote DB each time.
const inflight = new Map<string, Promise<unknown>>();
const cache = new Map<string, { value: unknown; ts: number }>();
const requestGen = new Map<string, number>();
const DEFAULT_TTL = 15000;
const HEAVY_READ_TTL = 30000;

function cachedGet<T>(key: string, fn: () => Promise<T>, ttl = DEFAULT_TTL): Promise<T> {
  const hit = cache.get(key);
  if (hit && Date.now() - hit.ts < ttl) {
    return Promise.resolve(hit.value as T);
  }
  const existing = inflight.get(key);
  if (existing) return existing as Promise<T>;

  const gen = (requestGen.get(key) ?? 0) + 1;
  requestGen.set(key, gen);

  const pending = fn()
    .then((value) => {
      if (requestGen.get(key) === gen) {
        cache.set(key, { value, ts: Date.now() });
      }
      return value;
    })
    .finally(() => {
      if (requestGen.get(key) === gen) {
        inflight.delete(key);
      }
    });
  inflight.set(key, pending);
  return pending;
}

function dedupe<T>(key: string, fn: () => Promise<T>, ttl = DEFAULT_TTL): Promise<T> {
  return cachedGet(key, fn, ttl);
}

function invalidateApi(prefix: string) {
  for (const key of [...cache.keys()]) {
    if (key.startsWith(prefix)) cache.delete(key);
  }
  for (const key of [...inflight.keys(), ...requestGen.keys()]) {
    if (key.startsWith(prefix)) {
      inflight.delete(key);
      requestGen.set(key, (requestGen.get(key) ?? 0) + 1);
    }
  }
}

// ---------------------------------------------------------------------------
// Report pre-generation (M8-adjacent: start Print's work before Print is
// clicked, once the job has everything it needs).
//
// Keyed by `${projectId}:${type}` so the Catalog step (which always asks for
// the delivery format) and the Report screen (which asks for the job's own
// goal type — `outputTypeForProject` in lib/workflow.ts normalizes the two)
// land on the same in-flight entry instead of starting two generations.
// ---------------------------------------------------------------------------

const prefetchedOutputs = new Map<string, Promise<OutputArtifact>>();

function prefetchKey(projectId: string, type: string): string {
  return `${projectId}:${type}`;
}

/**
 * Start generating a report before the user asks for it. Safe to call more
 * than once for the same job/type — later calls join the one already running
 * rather than starting a second generation (the backend's own `find_active`
 * job guard would catch a genuine race anyway; this avoids even making the
 * second request).
 */
export function prefetchOutput(projectId: string, type: string): Promise<OutputArtifact> {
  const key = prefetchKey(projectId, type);
  const existing = prefetchedOutputs.get(key);
  if (existing) return existing;

  const promise = generateOutput(projectId, type).catch((err) => {
    // A failed prefetch must not poison a later, explicit Print click — drop
    // it so the next attempt (background retry or the user's own click)
    // starts clean instead of replaying the same failure forever.
    if (prefetchedOutputs.get(key) === promise) prefetchedOutputs.delete(key);
    throw err;
  });
  prefetchedOutputs.set(key, promise);
  return promise;
}

/** The in-flight or finished prefetch for this job/type, if one was started. */
export function peekPrefetchedOutput(
  projectId: string,
  type: string
): Promise<OutputArtifact> | undefined {
  return prefetchedOutputs.get(prefetchKey(projectId, type));
}

/**
 * Hand the prefetch to whoever asked for it and forget it — once consumed
 * (or explicitly discarded because the record changed underneath it), the
 * next Print click should start a fresh generation rather than replaying a
 * stale one.
 */
export function clearPrefetchedOutput(projectId: string, type: string): void {
  prefetchedOutputs.delete(prefetchKey(projectId, type));
}

/** The record changed under a job — any report already prepared is stale. */
function clearPrefetchesForProject(projectId: string): void {
  const prefix = `${projectId}:`;
  for (const key of [...prefetchedOutputs.keys()]) {
    if (key.startsWith(prefix)) prefetchedOutputs.delete(key);
  }
}

// In-memory mutable copies so mock-mode actions (answer, approve, etc.)
// visibly persist across navigation within a session.
const state = {
  projects: [...mockProjects],
  attributes: structuredClone(mockAttributes),
  reviewItems: structuredClone(mockReviewItems),
  questions: structuredClone(mockQuestions),
  outputs: structuredClone(mockOutputs),
};

/**
 * A long operation the backend accepted but has not finished.
 *
 * `POST /attributes/extract` and `POST /outputs` answer 202 with one of these
 * instead of holding the connection open for minutes. `state` is the whole
 * contract — there is deliberately no percentage, because neither operation
 * can measure one honestly.
 */
export interface TaskJob<T = unknown> {
  id: string;
  projectId: string;
  kind: "extract" | "generate" | string;
  state: "queued" | "running" | "succeeded" | "failed";
  note: string | null;
  error: string | null;
  result: T | null;
  createdAt: string | null;
  startedAt: string | null;
  finishedAt: string | null;
}

/** How often to ask. Fast enough to feel live, slow enough to be free. */
const POLL_INTERVAL_MS = 1200;

export async function getJob<T>(jobId: string): Promise<TaskJob<T>> {
  return http<TaskJob<T>>(`/api/jobs/${jobId}`, { what: "check on that job" });
}

/**
 * Poll a queued job until it settles, reporting each state change.
 *
 * Deliberately not a fixed number of retries: the whole point is that these
 * operations have no known duration. It stops when the server says so, or when
 * the caller aborts — never on a guess about how long is too long. The server
 * fails a job abandoned by a dead worker, so this cannot wait forever on one.
 */
export async function waitForJob<T>(
  jobId: string,
  options: {
    onUpdate?: (job: TaskJob<T>) => void;
    signal?: AbortSignal;
  } = {}
): Promise<TaskJob<T>> {
  const { onUpdate, signal } = options;

  for (;;) {
    if (signal?.aborted) {
      throw new ApiError({ message: "Stopped watching this job." });
    }
    const job = await getJob<T>(jobId);
    onUpdate?.(job);

    if (job.state === "succeeded") return job;
    if (job.state === "failed") {
      throw new ApiError({
        message: job.error || "That operation failed.",
        detail: `job ${job.id} (${job.kind})`,
      });
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
  }
}

/**
 * A failed request, with enough structure for the UI to say something useful.
 *
 * `ApiError.message` is written for a person — "We couldn't reach the
 * workspace API", not "TypeError: Failed to fetch". The status and the raw
 * server body stay attached for the console and for callers that branch on a
 * specific code (409 duplicate, 404 expired artifact).
 */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly timedOut: boolean;
  readonly offline: boolean;

  constructor(opts: {
    message: string;
    status?: number;
    detail?: string;
    timedOut?: boolean;
    offline?: boolean;
  }) {
    super(opts.message);
    this.name = "ApiError";
    this.status = opts.status ?? 0;
    this.detail = opts.detail ?? "";
    this.timedOut = opts.timedOut ?? false;
    this.offline = opts.offline ?? false;
  }
}

// Reads finish fast or something is wrong. Writes that re-derive a record —
// extraction, enrichment, report generation — legitimately run for minutes on
// a thousand-row feed, so they get their own ceiling rather than none at all.
// A request without any ceiling is what turns backend latency into a UI that
// looks dead forever.
export const READ_TIMEOUT_MS = 30_000;
export const WRITE_TIMEOUT_MS = 180_000;

function timeoutSignal(ms: number): { signal: AbortSignal; done: () => void } {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort("timeout"), ms);
  return { signal: controller.signal, done: () => clearTimeout(timer) };
}

/** Turn any thrown value from `fetch` into an `ApiError` that reads well. */
function asApiError(err: unknown, what: string, timedOut: boolean): ApiError {
  if (err instanceof ApiError) return err;
  if (timedOut) {
    return new ApiError({
      message: `${what} took too long and was stopped.`,
      timedOut: true,
      detail: String(err),
    });
  }
  const offline = typeof navigator !== "undefined" && navigator.onLine === false;
  return new ApiError({
    message: offline
      ? "You appear to be offline."
      : `We couldn't reach the workspace API to ${what.toLowerCase()}.`,
    offline,
    detail: String(err),
  });
}

async function readError(res: Response): Promise<string> {
  try {
    const text = await res.text();
    try {
      const body = JSON.parse(text) as { detail?: unknown };
      if (typeof body.detail === "string" && body.detail.trim()) {
        return body.detail;
      }
    } catch {
      // Not JSON — the raw text is the best detail we have.
    }
    return text;
  } catch {
    return "";
  }
}

async function http<T>(
  path: string,
  init?: RequestInit & { timeoutMs?: number; what?: string }
): Promise<T> {
  const { timeoutMs, what = "complete that request", ...rest } = init ?? {};
  const isWrite = Boolean(rest.method && rest.method !== "GET");
  const ms = timeoutMs ?? (isWrite ? WRITE_TIMEOUT_MS : READ_TIMEOUT_MS);
  const { signal, done } = timeoutSignal(ms);
  const token = await getAccessToken();

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      signal,
      ...rest,
    });
  } catch (err) {
    throw asApiError(err, what, signal.aborted);
  } finally {
    done();
  }

  if (!res.ok) {
    const detail = await readError(res);
    throw new ApiError({
      message:
        res.status >= 500
          ? `The workspace API failed while trying to ${what.toLowerCase()}.`
          : detail || `Request failed (${res.status}).`,
      status: res.status,
      detail,
    });
  }
  return res.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------

export async function listProjects(): Promise<Project[]> {
  if (USE_MOCK) {
    await simulateLatency();
    return state.projects;
  }
  return cachedGet("GET:/api/projects", () =>
    http<Project[]>("/api/projects", { what: "load your jobs" })
  );
}

export async function getProject(id: string): Promise<Project | undefined> {
  if (USE_MOCK) {
    await simulateLatency();
    return state.projects.find((p) => p.id === id);
  }
  return dedupe(`GET:/api/projects/${id}`, () =>
    http<Project>(`/api/projects/${id}`, { what: "load this job" })
  );
}

export async function createProject(input: {
  name: string;
  goal: ProjectGoal;
  category: string;
}): Promise<Project> {
  if (USE_MOCK) {
    await simulateLatency(500);
    const project: Project = {
      id: `prj-${Math.floor(Math.random() * 9000 + 1000)}`,
      name: input.name,
      goal: input.goal,
      category: input.category,
      status: "draft",
      completionScore: 0,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      documents: [],
      blockingFieldsCount: 0,
      conflictsCount: 0,
      pendingApprovalsCount: 0,
    };
    state.projects.unshift(project);
    state.attributes[project.id] = [];
    state.reviewItems[project.id] = [];
    state.questions[project.id] = [];
    state.outputs[project.id] = [];
    return project;
  }
  const created = await http<Project>("/api/projects", {
    method: "POST",
    body: JSON.stringify(input),
    what: "create this job",
  });
  invalidateApi("GET:/api/projects");
  return created;
}

export async function deleteProject(id: string): Promise<void> {
  if (USE_MOCK) {
    await simulateLatency(300);
    state.projects = state.projects.filter((p) => p.id !== id);
    delete state.attributes[id];
    delete state.reviewItems[id];
    delete state.questions[id];
    delete state.outputs[id];
    return;
  }
  invalidateApi("GET:/api/projects");
  const { signal, done } = timeoutSignal(READ_TIMEOUT_MS);
  const token = await getAccessToken();

  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/projects/${id}`, {
      method: "DELETE",
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      signal,
    });
  } catch (err) {
    throw asApiError(err, "remove this job", signal.aborted);
  } finally {
    done();
  }

  if (res.status === 404) {
    throw new ApiError({ message: "That job no longer exists.", status: 404 });
  }
  if (!res.ok) {
    throw new ApiError({
      message: "The job could not be removed.",
      status: res.status,
      detail: await readError(res),
    });
  }
}

export type UploadIntent = "reupload" | "replace";

export interface DuplicateDocumentDetail {
  code: "duplicate_file";
  message: string;
  existingDocumentId: string;
  existingFilename: string;
  contentHash: string;
}

export class DuplicateDocumentError extends Error {
  detail: DuplicateDocumentDetail;

  constructor(detail: DuplicateDocumentDetail) {
    super(detail.message);
    this.name = "DuplicateDocumentError";
    this.detail = detail;
  }
}

/**
 * Real upload progress, straight from the browser.
 *
 * `fetch` cannot report request-body progress, so a percentage next to a
 * `fetch` upload would have to be invented. `XMLHttpRequest` exposes
 * `upload.onprogress` with actual byte counts, which is the only reason this
 * one call does not go through `http`. When the server does not send a length
 * the event is not `lengthComputable` and no percentage is reported at all —
 * the caller falls back to an indeterminate state rather than guessing.
 */
function xhrUpload(
  url: string,
  form: FormData,
  onProgress?: (percent: number | undefined) => void,
  timeoutMs = WRITE_TIMEOUT_MS,
  token?: string
): Promise<{ status: number; body: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.timeout = timeoutMs;
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);

    xhr.upload.onprogress = (event) => {
      if (!onProgress) return;
      onProgress(
        event.lengthComputable
          ? Math.round((event.loaded / event.total) * 100)
          : undefined
      );
    };
    // Bytes are on the wire; what happens next is server-side and unmeasurable.
    xhr.upload.onload = () => onProgress?.(100);

    xhr.onload = () => resolve({ status: xhr.status, body: xhr.responseText });
    xhr.onerror = () =>
      reject(new ApiError({ message: "The upload connection failed." }));
    xhr.ontimeout = () =>
      reject(
        new ApiError({ message: "The upload took too long.", timedOut: true })
      );
    xhr.send(form);
  });
}

export async function uploadDocument(
  projectId: string,
  file: File,
  intent?: UploadIntent,
  onProgress?: (percent: number | undefined) => void
): Promise<{ documentId: string; status: string; filename?: string }> {
  if (USE_MOCK) {
    await simulateLatency(600);
    const project = state.projects.find((p) => p.id === projectId);
    const documentId = `doc-${Math.floor(Math.random() * 9000 + 1000)}`;
    project?.documents.push({
      id: documentId,
      filename: file.name,
      type: guessDocType(file.name),
      status: "processing",
      uploadedAt: new Date().toISOString(),
    });
    return { documentId, status: "processing" };
  }
  const form = new FormData();
  form.append("file", file);
  const query = intent ? `?intent=${intent}` : "";
  const token = await getAccessToken();

  const { status, body } = await xhrUpload(
    `${API_BASE}/api/projects/${projectId}/files${query}`,
    form,
    onProgress,
    WRITE_TIMEOUT_MS,
    token
  );

  if (status === 409) {
    const parsed = JSON.parse(body) as { detail: DuplicateDocumentDetail };
    throw new DuplicateDocumentError(parsed.detail);
  }
  if (status < 200 || status >= 300) {
    let detail = body;
    try {
      const parsed = JSON.parse(body) as { detail?: unknown };
      if (typeof parsed.detail === "string") detail = parsed.detail;
    } catch {
      // Not JSON — the raw body is the best detail we have.
    }
    throw new ApiError({
      message: `${file.name} could not be uploaded.`,
      status,
      detail,
    });
  }

  invalidateApi(`GET:/api/projects/${projectId}`);
  invalidateApi("GET:/api/projects");
  clearPrefetchesForProject(projectId);
  return JSON.parse(body);
}

function guessDocType(filename: string): string {
  const ext = filename.split(".").pop()?.toLowerCase();
  if (ext === "pdf") return "pdf";
  if (["png", "jpg", "jpeg", "webp"].includes(ext ?? "")) return "image";
  if (["csv", "xlsx", "xls"].includes(ext ?? "")) return "catalog";
  return "document";
}

// ---------------------------------------------------------------------------
// Attributes / evidence
// ---------------------------------------------------------------------------

export async function listAttributes(projectId: string): Promise<Attribute[]> {
  if (USE_MOCK) {
    await simulateLatency();
    return state.attributes[projectId] ?? [];
  }
  return cachedGet(
    `GET:/api/projects/${projectId}/attributes`,
    () =>
      http<Attribute[]>(`/api/projects/${projectId}/attributes`, {
        what: "load the evidence record",
      }),
    HEAVY_READ_TTL
  );
}

/** Re-read every PDF/web source on the job and rebuild cited attributes (M4). */
export async function extractAttributes(
  projectId: string,
  onProgress?: (job: TaskJob) => void
): Promise<Attribute[]> {
  if (USE_MOCK) {
    await simulateLatency(600);
    return state.attributes[projectId] ?? [];
  }
  invalidateApi(`GET:/api/projects/${projectId}`);
  invalidateApi(`GET:/api/projects/${projectId}/questions`);
  invalidateApi(`GET:/api/projects/${projectId}/attributes`);
  clearPrefetchesForProject(projectId);

  // The server accepts the work and returns a job; the OCR, the LLM call and
  // the per-source web fetches all happen behind that response. Callers get
  // the same `Attribute[]` they always did — the polling is an implementation
  // detail of how long the work takes, not of what it produces.
  const job = await http<TaskJob>(
    `/api/projects/${projectId}/attributes/extract`,
    { method: "POST", what: "read the sources on this job" }
  );
  await waitForJob(job.id, { onUpdate: onProgress });
  invalidateApi(`GET:/api/projects/${projectId}/attributes`);
  return listAttributes(projectId);
}

/** Add a web page as a citeable document (fetch URL or paste HTML). */
export async function addWebSource(
  projectId: string,
  input: { url: string; html?: string },
  intent?: UploadIntent
): Promise<{
  documentId: string;
  status: string;
  filename?: string;
  type?: string;
  sourceUrl?: string;
}> {
  if (USE_MOCK) {
    await simulateLatency(500);
    const project = state.projects.find((p) => p.id === projectId);
    const documentId = `doc-${Math.floor(Math.random() * 9000 + 1000)}`;
    project?.documents.push({
      id: documentId,
      filename: input.url,
      type: "web",
      status: "processing",
      uploadedAt: new Date().toISOString(),
      sourceUrl: input.url,
    });
    return { documentId, status: "processing", type: "web", sourceUrl: input.url };
  }
  const query = intent ? `?intent=${intent}` : "";
  const { signal, done } = timeoutSignal(WRITE_TIMEOUT_MS);
  const token = await getAccessToken();

  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/projects/${projectId}/sources${query}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ url: input.url, html: input.html || undefined }),
      signal,
    });
  } catch (err) {
    throw asApiError(err, "add that web source", signal.aborted);
  } finally {
    done();
  }

  if (res.status === 409) {
    const body = (await res.json()) as { detail: DuplicateDocumentDetail };
    throw new DuplicateDocumentError(body.detail);
  }
  if (!res.ok) {
    const detail = await readError(res);
    throw new ApiError({
      message:
        res.status === 422
          ? detail || "That URL could not be read."
          : "The page could not be added as a source.",
      status: res.status,
      detail,
    });
  }
  invalidateApi(`GET:/api/projects/${projectId}`);
  invalidateApi("GET:/api/projects");
  clearPrefetchesForProject(projectId);
  return res.json();
}

// ---------------------------------------------------------------------------
// Questions (completeness loop)
// ---------------------------------------------------------------------------

export async function listQuestions(projectId: string): Promise<Question[]> {
  if (USE_MOCK) {
    await simulateLatency();
    return state.questions[projectId] ?? [];
  }
  return dedupe(
    `GET:/api/projects/${projectId}/questions`,
    () =>
      http<Question[]>(`/api/projects/${projectId}/questions`, {
        what: "load the questions",
      }),
    HEAVY_READ_TTL
  );
}

export async function answerQuestion(
  projectId: string,
  questionId: string,
  answer: string
): Promise<Question> {
  if (USE_MOCK) {
    await simulateLatency(400);
    const q = (state.questions[projectId] ?? []).find(
      (item) => item.id === questionId
    );
    if (!q) throw new Error("Question not found");
    q.status = "answered";
    q.answer = answer;
    q.answeredAt = new Date().toISOString();
    return q;
  }
  invalidateApi(`GET:/api/projects/${projectId}`);
  // An answer can change what a report says, so a report prepared ahead of
  // this one is no longer trustworthy — the next Print must regenerate.
  clearPrefetchesForProject(projectId);
  try {
    return await http<Question>(
      `/api/projects/${projectId}/questions/${questionId}/answer`,
      {
        method: "POST",
        body: JSON.stringify({ answer }),
        what: "save your answer",
      }
    );
  } catch (err) {
    const status = err instanceof ApiError ? err.status : 0;
    const detail = err instanceof ApiError ? err.detail : "";

    // Already answered by an earlier attempt — read the stored one back.
    if (status === 409 && detail.includes("not open")) {
      const questions = await listQuestions(projectId);
      const answered = questions.find((item) => item.id === questionId);
      if (answered) return answered;
    }

    // Gateway timeout or a dropped connection: the write is not idempotent, so
    // it is never retried. Re-reading is safe and settles which side won.
    const mayHaveLanded =
      status === 502 ||
      status === 503 ||
      status === 504 ||
      (err instanceof ApiError && (err.timedOut || err.status === 0));
    if (mayHaveLanded) {
      invalidateApi(`GET:/api/projects/${projectId}/questions`);
      const questions = await listQuestions(projectId);
      const answered = questions.find((item) => item.id === questionId);
      if (answered?.status === "answered") return answered;
    }
    throw err;
  }
}

// ---------------------------------------------------------------------------
// Review / human approval
// ---------------------------------------------------------------------------

export async function listReviewItems(projectId: string): Promise<ReviewItem[]> {
  if (USE_MOCK) {
    await simulateLatency();
    return state.reviewItems[projectId] ?? [];
  }
  return cachedGet(
    `GET:/api/projects/${projectId}/reviews`,
    () =>
      http<ReviewItem[]>(`/api/projects/${projectId}/reviews`, {
        what: "load the review holds",
      }),
    HEAVY_READ_TTL
  );
}

export async function submitReviewDecision(
  projectId: string,
  reviewId: string,
  decision: {
    action: "approve" | "edit" | "reject" | "unresolved";
    value?: string;
    propagate?: boolean;
  }
): Promise<ReviewItem> {
  if (USE_MOCK) {
    await simulateLatency(450);
    const item = (state.reviewItems[projectId] ?? []).find(
      (r) => r.id === reviewId
    );
    if (!item) throw new Error("Review item not found");
    const statusMap: Record<typeof decision.action, ReviewStatus> = {
      approve: "approved",
      edit: "edited",
      reject: "rejected",
      unresolved: "unresolved",
    };
    item.status = statusMap[decision.action];
    if (decision.action === "edit" && decision.value) {
      item.proposedValue = decision.value;
    }
    return item;
  }
  // A decision changes attribute status, conflict/approval counts, and can
  // touch sibling jobs — drop every cached view of this project and the list.
  invalidateApi(`GET:/api/projects/${projectId}`);
  invalidateApi("GET:/api/projects");
  // Whatever the record looked like when a report was prepared ahead of time,
  // this decision just changed it — never hand back that stale prefetch.
  clearPrefetchesForProject(projectId);
  return http<ReviewItem>(`/api/reviews/${reviewId}/decision`, {
    method: "POST",
    body: JSON.stringify({ projectId, ...decision }),
    what: "record that decision",
  });
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------

export async function listOutputs(projectId: string): Promise<OutputArtifact[]> {
  if (USE_MOCK) {
    await simulateLatency();
    return state.outputs[projectId] ?? [];
  }
  return cachedGet(
    `GET:/api/projects/${projectId}/outputs`,
    () =>
      http<OutputArtifact[]>(`/api/projects/${projectId}/outputs`, {
        what: "load the printed reports",
      }),
    HEAVY_READ_TTL
  );
}

/**
 * Absolute URL for an artifact's bytes, or undefined when the QA gate blocked
 * generation and no file exists.
 */
export function outputDownloadUrl(output: OutputArtifact): string | undefined {
  if (!output.downloadUrl) return undefined;
  return USE_MOCK ? undefined : `${API_BASE}${output.downloadUrl}`;
}

export function outputPreviewUrl(output: OutputArtifact): string | undefined {
  if (!output.downloadUrl) return undefined;
  return USE_MOCK ? undefined : `${API_BASE}${output.downloadUrl.replace("/download", "/preview")}`;
}

export async function fetchOutputPreview(
  output: OutputArtifact
): Promise<{ content: string; filename: string }> {
  if (USE_MOCK || !output.downloadUrl) {
    return { content: "", filename: output.filename };
  }
  return http<{ content: string; filename: string }>(
    output.downloadUrl.replace("/download", "/preview"),
    { what: "read the report" }
  );
}

export async function downloadOutput(output: OutputArtifact): Promise<void> {
  if (USE_MOCK || !output.downloadUrl) return;

  const { signal, done } = timeoutSignal(WRITE_TIMEOUT_MS);
  const token = await getAccessToken();
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${output.downloadUrl}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      signal,
    });
  } catch (err) {
    throw asApiError(err, `download ${output.filename}`, signal.aborted);
  } finally {
    done();
  }

  if (!res.ok) {
    const detail = await readError(res);
    throw new ApiError({
      message:
        res.status === 404
          ? "This file is no longer on the server. Print the report again to rebuild it."
          : detail || `The download failed (${res.status}).`,
      status: res.status,
      detail,
    });
  }

  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = output.filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  // Revoking synchronously can cancel the download in Firefox before the blob
  // is read, so the handle is released on the next frame instead.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

export async function generateOutput(
  projectId: string,
  type: string,
  onProgress?: (job: TaskJob<OutputArtifact>) => void
): Promise<OutputArtifact> {
  if (USE_MOCK) {
    await simulateLatency(900);
    const output: OutputArtifact = {
      id: `out-${Math.floor(Math.random() * 9000 + 1000)}`,
      projectId,
      type,
      filename: `${type}_${projectId}.json`,
      status: "generated",
      generatedAt: new Date().toISOString(),
    };
    state.outputs[projectId] = [...(state.outputs[projectId] ?? []), output];
    return output;
  }
  // Generating re-derives the record and can flip the job's status, so drop
  // every cached view of it.
  invalidateApi(`GET:/api/projects/${projectId}`);
  invalidateApi(`GET:/api/projects/${projectId}/outputs`);
  invalidateApi("GET:/api/projects");

  // The finished artifact rides back on the job, so there is no follow-up
  // request to find out what was produced.
  const job = await http<TaskJob<OutputArtifact>>(
    `/api/projects/${projectId}/outputs`,
    { method: "POST", body: JSON.stringify({ type }), what: "print the report" }
  );
  const finished = await waitForJob<OutputArtifact>(job.id, {
    onUpdate: onProgress,
  });
  invalidateApi(`GET:/api/projects/${projectId}/outputs`);
  if (!finished.result) {
    throw new ApiError({ message: "The report finished but produced no file." });
  }
  return finished.result;
}

// ---------------------------------------------------------------------------
// Catalog enrichment (delivery format)
// ---------------------------------------------------------------------------

/**
 * One page of enriched catalog rows. Paged deliberately — a feed is a thousand
 * rows of 252 columns and the whole thing in one response helps nobody.
 */
export async function listCatalogLines(
  projectId: string,
  options: { offset?: number; limit?: number; status?: string } = {}
): Promise<CatalogPage> {
  const { offset = 0, limit = 50, status } = options;
  if (USE_MOCK) {
    await simulateLatency();
    const all = mockCatalogPage.lines;
    const filtered = status ? all.filter((line) => line.status === status) : all;
    return {
      ...mockCatalogPage,
      lines: filtered.slice(offset, offset + limit),
      offset,
      limit,
      total: filtered.length,
    };
  }

  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  if (status) params.set("status", status);
  const path = `/api/projects/${projectId}/catalog/lines?${params}`;
  return cachedGet(
    `GET:${path}`,
    () => http<CatalogPage>(path, { what: "load the catalog rows" }),
    HEAVY_READ_TTL
  );
}

/** Re-run classification, extraction and description building over the feed. */
export async function enrichCatalog(projectId: string): Promise<CatalogSummary> {
  if (USE_MOCK) {
    await simulateLatency(900);
    return mockCatalogPage.summary;
  }
  // Enrichment rewrites every line, so no cached page survives it — and any
  // delivery-format report prepared ahead of this run described the old rows.
  invalidateApi(`GET:/api/projects/${projectId}/catalog/lines`);
  invalidateApi(`GET:/api/projects/${projectId}`);
  clearPrefetchesForProject(projectId);
  return http<CatalogSummary>(`/api/projects/${projectId}/catalog/enrich`, {
    method: "POST",
    what: "enrich the catalog",
  });
}

export const apiMode = USE_MOCK ? "mock" : "live";
