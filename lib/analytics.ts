/**
 * Report analytics, derived entirely on the client.
 *
 * Every number here comes out of payloads the API already returns —
 * project, questions, attributes, review items, outputs. There is no
 * analytics endpoint and v1 does not add one. If a chart cannot be honestly
 * derived from what the backend sent, it returns an empty series and the
 * dashboard hides that card rather than inventing a shape.
 */

import type {
  Attribute,
  OutputArtifact,
  Project,
  Question,
  ReviewItem,
} from "./types";
import { isOpenReview } from "./workflow";

export interface Slice {
  name: string;
  value: number;
  /** Tailwind token name so charts stay on the existing palette. */
  tone: "verified" | "review" | "conflict" | "missing" | "accent";
}

export interface CompletenessBreakdown {
  slices: Slice[];
  cited: number;
  withheld: number;
  gaps: number;
  total: number;
  /** Percent of fields carrying at least one citation. */
  citedPercent: number;
}

/**
 * A field counts as *cited* when a source backs it, *withheld* when it claims
 * a value with nothing behind it, and a *gap* when there is no value at all.
 */
export function buildCompleteness(
  attributes: Attribute[] | undefined
): CompletenessBreakdown {
  const list = attributes ?? [];
  let cited = 0;
  let withheld = 0;
  let gaps = 0;

  for (const attr of list) {
    const hasValue =
      attr.status !== "missing" &&
      attr.status !== "not_applicable" &&
      Boolean(attr.rawValue?.trim());

    if (!hasValue) {
      gaps += 1;
    } else if (attr.evidence.length > 0 && attr.status !== "conflicting") {
      cited += 1;
    } else {
      withheld += 1;
    }
  }

  const total = list.length;
  const allSlices: Slice[] = [
    { name: "Cited", value: cited, tone: "verified" },
    { name: "Withheld", value: withheld, tone: "review" },
    { name: "Gaps", value: gaps, tone: "missing" },
  ];
  const slices = allSlices.filter((s) => s.value > 0);

  return {
    slices,
    cited,
    withheld,
    gaps,
    total,
    citedPercent: total === 0 ? 0 : Math.round((cited / total) * 100),
  };
}

/** Citation coverage from attributes — the metric the report dashboard should show. */
export function citationPercent(attributes: Attribute[] | undefined): number {
  return buildCompleteness(attributes).citedPercent;
}

export interface EstablishedBreakdown {
  rows: { name: string; established: number; notEstablished: number }[];
  established: number;
  notEstablished: number;
}

const ESTABLISHED_STATUSES = new Set(["verified", "known", "derived"]);

/**
 * Established = a publishable status *and* a citation. The two halves are
 * counted separately because a status alone is not proof.
 */
export function buildEstablished(
  attributes: Attribute[] | undefined
): EstablishedBreakdown {
  const list = attributes ?? [];
  let established = 0;
  let notEstablished = 0;

  for (const attr of list) {
    if (ESTABLISHED_STATUSES.has(attr.status) && attr.evidence.length > 0) {
      established += 1;
    } else {
      notEstablished += 1;
    }
  }

  return {
    rows: [{ name: "Fields", established, notEstablished }],
    established,
    notEstablished,
  };
}

export interface EvidenceCoverageRow {
  name: string;
  count: number;
}

/**
 * How the record was sourced: documents by kind, plus the answers the operator
 * typed, which are first-class evidence in this product.
 */
export function buildEvidenceCoverage(
  project: Project | undefined,
  questions: Question[] | undefined
): EvidenceCoverageRow[] {
  const documents = project?.documents ?? [];
  const counts = new Map<string, number>();

  for (const doc of documents) {
    const type = doc.sourceUrl || doc.type === "web" ? "Web page" : docLabel(doc.type);
    counts.set(type, (counts.get(type) ?? 0) + 1);
  }

  const answered = (questions ?? []).filter(
    (q) => q.status === "answered"
  ).length;
  if (answered > 0) counts.set("Your answers", answered);

  return [...counts.entries()]
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count);
}

function docLabel(type: string): string {
  switch (type.toLowerCase()) {
    case "pdf":
      return "PDF";
    case "image":
      return "Image";
    case "catalog":
      return "Catalog / CSV";
    case "web":
    case "html":
      return "Web page";
    default:
      return "Document";
  }
}

export interface ReviewActivityRow {
  name: string;
  resolved: number;
  pending: number;
}

/**
 * Holds grouped by the day they were raised, split into decided and still
 * waiting. Returns an empty array when the job never had a hold.
 */
export function buildReviewActivity(
  reviewItems: ReviewItem[] | undefined
): ReviewActivityRow[] {
  const list = reviewItems ?? [];
  if (list.length === 0) return [];

  const buckets = new Map<string, ReviewActivityRow>();
  for (const item of list) {
    const key = new Date(item.createdAt).toLocaleDateString("en-US", {
      day: "2-digit",
      month: "short",
    });
    const row = buckets.get(key) ?? { name: key, resolved: 0, pending: 0 };
    if (isOpenReview(item)) row.pending += 1;
    else row.resolved += 1;
    buckets.set(key, row);
  }

  return [...buckets.values()];
}

export interface GapRow {
  field: string;
  status: Attribute["status"];
  reason: string;
  /** Whether an answer would close it, or another source is needed. */
  remedy: "question" | "evidence";
}

/** Fields that will print as "not established" unless something changes. */
export function buildGapList(
  attributes: Attribute[] | undefined,
  questions: Question[] | undefined
): GapRow[] {
  const openFields = new Set(
    (questions ?? []).filter((q) => q.status === "open").map((q) => q.field)
  );

  return (attributes ?? [])
    .filter((attr) => {
      const hasValue = Boolean(attr.rawValue?.trim());
      if (!hasValue) return true;
      if (attr.status === "conflicting") return true;
      return attr.evidence.length === 0;
    })
    .map((attr) => {
      const hasValue = Boolean(attr.rawValue?.trim());
      const remedy: GapRow["remedy"] = openFields.has(attr.name)
        ? "question"
        : "evidence";
      const reason = !hasValue
        ? "No value on the record"
        : attr.status === "conflicting"
        ? "Sources disagree — held for review"
        : "Value has no source, so it is withheld from the report";
      return { field: attr.name, status: attr.status, reason, remedy };
    })
    .sort((a, b) => a.field.localeCompare(b.field));
}

export interface ComparisonRow {
  field: string;
  previous: string;
  current: string;
  /** Whether the current value carries a citation. */
  currentCited: boolean;
  changed: boolean;
}

const PRIOR_PREFIXES = [
  "existing_",
  "current_",
  "prior_",
  "previous_",
  "legacy_",
  "old_",
  "incumbent_",
];

/**
 * New vs old for upgrade / replacement jobs.
 *
 * The backend has no dedicated "old value" field, so pairs are recovered by
 * prefix: `existing_part_number` is the prior side of `part_number`. Answers
 * count as prior-side values too, since that is usually where the operator
 * types what is installed today. Only pairs where *both* sides have a value
 * are returned — a half-filled row would imply a change that was never shown.
 */
export function buildComparison(
  attributes: Attribute[] | undefined,
  questions: Question[] | undefined
): ComparisonRow[] {
  const values = new Map<string, { value: string; cited: boolean }>();

  for (const q of questions ?? []) {
    if (q.status === "answered" && q.answer?.trim()) {
      values.set(normalizeField(q.field), {
        value: q.answer.trim(),
        cited: false,
      });
    }
  }
  for (const attr of attributes ?? []) {
    if (!attr.rawValue?.trim()) continue;
    values.set(normalizeField(attr.name), {
      value: [attr.rawValue.trim(), attr.unit].filter(Boolean).join(" "),
      cited: attr.evidence.length > 0,
    });
  }

  const rows: ComparisonRow[] = [];
  for (const [key, prior] of values.entries()) {
    const prefix = PRIOR_PREFIXES.find((p) => key.startsWith(p));
    if (!prefix) continue;
    const base = key.slice(prefix.length);
    if (!base) continue;
    const current = values.get(base);
    if (!current) continue;

    rows.push({
      field: base,
      previous: prior.value,
      current: current.value,
      currentCited: current.cited,
      changed:
        prior.value.trim().toLowerCase() !== current.value.trim().toLowerCase(),
    });
  }

  return rows.sort((a, b) => a.field.localeCompare(b.field));
}

function normalizeField(name: string): string {
  return name.trim().toLowerCase().replace(/[\s-]+/g, "_");
}

/**
 * First readable paragraph of the generated report, used as the executive
 * summary card. Prefers a heading literally called "executive summary".
 */
export function extractExecutiveSummary(markdown: string): string {
  if (!markdown.trim()) return "";

  const lines = markdown.split(/\r?\n/);
  const headingIndex = lines.findIndex((line) =>
    /^#{1,6}\s*executive summary/i.test(line.trim())
  );

  const start = headingIndex >= 0 ? headingIndex + 1 : 0;
  const collected: string[] = [];

  for (let i = start; i < lines.length; i += 1) {
    const line = (lines[i] ?? "").trim();
    if (headingIndex >= 0 && /^#{1,6}\s/.test(line) && collected.length > 0) {
      break;
    }
    if (/^#{1,6}\s/.test(line)) continue;
    if (line.startsWith("|") || line.startsWith("---")) continue;
    if (!line) {
      if (collected.length > 0 && headingIndex < 0) break;
      continue;
    }
    collected.push(line);
    if (collected.join(" ").length > 700) break;
  }

  return collected.join(" ").slice(0, 900);
}

export interface InputRecord {
  label: string;
  value: string;
  origin: "setup" | "answer" | "upload" | "web";
  at?: string;
}

/**
 * Everything the operator personally put into the job — setup fields, typed
 * answers, uploaded files, pasted URLs. Fuel for the context menu.
 */
export function collectUserInputs(
  project: Project | undefined,
  questions: Question[] | undefined
): InputRecord[] {
  const records: InputRecord[] = [];
  if (!project) return records;

  records.push({ label: "Job name", value: project.name, origin: "setup" });
  records.push({
    label: "Work type",
    value: project.category.replace(/_/g, " "),
    origin: "setup",
  });
  records.push({
    label: "Deliverable",
    value: project.goal.replace(/_/g, " "),
    origin: "setup",
  });

  for (const q of questions ?? []) {
    if (q.status === "answered" && q.answer) {
      records.push({
        label: q.field.replace(/_/g, " "),
        value: q.answer,
        origin: "answer",
        at: q.answeredAt,
      });
    }
  }

  for (const doc of project.documents) {
    records.push({
      label: doc.sourceUrl ? "Web source" : "File",
      value: doc.sourceUrl || doc.filename,
      origin: doc.sourceUrl ? "web" : "upload",
      at: doc.uploadedAt,
    });
  }

  return records;
}

/** Human label for a download button, from the artifact's extension. */
export function outputFormatLabel(filename: string): string {
  // A catalog job's artifact is the 252-column Unilog delivery file, not a
  // generic export — naming it plainly is how the report step stops looking
  // like it produced the wrong thing.
  if (filename.startsWith("delivery_format")) return "delivery CSV";

  const ext = filename.split(".").pop()?.toLowerCase();
  switch (ext) {
    case "pdf":
      return "PDF report";
    case "csv":
      return "CSV export";
    case "md":
      return "Markdown report";
    case "json":
      return "JSON export";
    case "xlsx":
    case "xls":
      return "Spreadsheet";
    default:
      return "Report";
  }
}
