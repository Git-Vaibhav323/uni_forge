/** Work types — same list as backend/shared/category_catalog.py */

export interface WorkCategory {
  id: string;
  label: string;
  description: string;
}

export const WORK_CATEGORIES: WorkCategory[] = [
  {
    id: "physical_product",
    label: "Physical product",
    description: "Hardware, equipment, or anything you can hold or ship.",
  },
  {
    id: "software_app",
    label: "Software or app",
    description: "Applications, platforms, integrations, or internal tools.",
  },
  {
    id: "service_process",
    label: "Service or process",
    description: "A workflow, offering, or repeatable way work gets done.",
  },
  {
    id: "content_documents",
    label: "Content or documents",
    description: "Reports, guides, marketing packs, or document bundles.",
  },
  {
    id: "customer_request",
    label: "Customer request",
    description: "Something a client or stakeholder asked for.",
  },
  {
    id: "upgrade_replacement",
    label: "Upgrade or replacement",
    description: "Swapping, modernizing, or retiring something that exists today.",
  },
  {
    id: "kit_bundle",
    label: "Kit or bundle",
    description: "Multiple items sold or delivered together.",
  },
  {
    id: "industrial_equipment",
    label: "Industrial equipment",
    description: "Plant gear — valves, pumps, sensors, motors, and similar.",
  },
  {
    id: "other",
    label: "Other",
    description: "Doesn't fit above — describe it in the job name.",
  },
];

/** @deprecated use WORK_CATEGORIES */
export const PRODUCT_CATEGORIES = WORK_CATEGORIES;

export function categoryLabel(id: string): string {
  return WORK_CATEGORIES.find((item) => item.id === id)?.label ?? id;
}

export type CategoryTone = "teal" | "ochre" | "moss" | "brick" | "neutral";

/** Icon name is a lucide-react export name, resolved by the caller — keeps
 * this file free of a React/JSX dependency for a plain data lookup. */
export interface CategoryVisual {
  icon: "Package" | "Code2" | "Workflow" | "FileText" | "Users" | "RefreshCw" | "Boxes" | "Cog" | "Tag";
  tone: CategoryTone;
}

/**
 * `project.category` is free text, not a validated enum — real jobs on this
 * desk carry values like "SOLENOID", "TECH", or plain garbage ("asdfghjk")
 * alongside the canonical labels from `WORK_CATEGORIES`. This matches on
 * keywords rather than exact id/label equality, so genuine variations of a
 * known category still get their icon; anything unrecognised gets the
 * neutral fallback rather than a guessed category.
 */
const RULES: { test: RegExp; visual: CategoryVisual }[] = [
  { test: /customer|client|stakeholder|request/i, visual: { icon: "Users", tone: "ochre" } },
  { test: /kit|bundle/i, visual: { icon: "Boxes", tone: "moss" } },
  { test: /service|process|workflow/i, visual: { icon: "Workflow", tone: "teal" } },
  { test: /content|document|report|guide/i, visual: { icon: "FileText", tone: "ochre" } },
  { test: /upgrade|replace|retire|migrat/i, visual: { icon: "RefreshCw", tone: "brick" } },
  {
    test: /industrial|equipment|valve|pump|motor|sensor|solenoid|plant/i,
    visual: { icon: "Cog", tone: "brick" },
  },
  { test: /software|app|platform|tool|tech/i, visual: { icon: "Code2", tone: "teal" } },
  { test: /physical|hardware|product/i, visual: { icon: "Package", tone: "moss" } },
];

const NEUTRAL: CategoryVisual = { icon: "Tag", tone: "neutral" };

export function categoryVisual(category: string): CategoryVisual {
  const match = RULES.find((rule) => rule.test.test(category));
  return match?.visual ?? NEUTRAL;
}
