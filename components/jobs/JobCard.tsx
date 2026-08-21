"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Boxes,
  Cog,
  Code2,
  FileText,
  Package,
  RefreshCw,
  Tag,
  Users,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import type { Project, ProjectStatus } from "@/lib/types";
import { PROJECT_GOAL_LABELS, PROJECT_STATUS_LABELS } from "@/lib/types";
import { categoryVisual, type CategoryTone, type CategoryVisual } from "@/lib/categories";
import { RemoveJobButton } from "@/components/projects/RemoveJobButton";
import { timeAgo } from "@/lib/utils";
import { hubResumeHref, hubResumeStep, stepLabel } from "@/lib/workflow";
import { cn } from "@/lib/utils";
import { countUp, gsapReveal } from "@/lib/motion";

const CATEGORY_ICONS: Record<CategoryVisual["icon"], LucideIcon> = {
  Package,
  Code2,
  Workflow,
  FileText,
  Users,
  RefreshCw,
  Boxes,
  Cog,
  Tag,
};

/** Tone → CSS var pair, so one lookup drives text, dot, bar and left edge. */
const TONE: Record<CategoryTone, string> = {
  teal: "doc-teal",
  ochre: "doc-ochre",
  moss: "doc-moss",
  brick: "doc-brick",
  neutral: "doc-ink",
};

function isGenerated(status: ProjectStatus): boolean {
  return status === "generated" || status === "completed";
}

/** Status → documentary tone. Attention overrides the status-derived tone —
 * an open conflict matters more than which lifecycle stage raised it. */
function statusTone(status: ProjectStatus, needsAttention: boolean): CategoryTone {
  if (needsAttention) return "brick";
  if (isGenerated(status)) return "moss";
  if (status === "waiting_for_user" || status === "waiting_for_approval") return "ochre";
  return "teal";
}

/**
 * One job in the hub, redesigned around a documentary/archival visual
 * language instead of SaaS-default pills and a saturated brand accent: a
 * left-edge tone bar + dot-and-label for status (no filled chip, no caps), a
 * category icon resolved from the free-text `category` field, and a 3-segment
 * pipeline bar (sourced → setup → ready) built entirely from fields already on
 * `Project` — no new requests, no invented citation numbers.
 *
 * All data access, routing and removal logic is identical to before this
 * pass; only the surface changed.
 */
export function JobCard({
  project,
  onRemoved,
  index = 0,
}: {
  project: Project;
  onRemoved: () => void;
  /** Position in the grid, for the entry stagger. */
  index?: number;
}) {
  const issues = project.conflictsCount + project.pendingApprovalsCount;
  const resume = hubResumeStep(project);
  const percent = project.completionScore;
  const needsAttention = issues > 0;
  const generated = isGenerated(project.status);
  const compact = generated && !needsAttention;

  const tone = statusTone(project.status, needsAttention);
  const toneVar = TONE[tone];
  const category = categoryVisual(project.category);
  const CategoryIcon = CATEGORY_ICONS[category.icon];
  const categoryToneVar = TONE[category.tone];

  const sourced = project.documents.length > 0;
  const ready = project.status === "ready_to_generate" || generated;

  const rootRef = useRef<HTMLDivElement>(null);
  const percentRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (rootRef.current) {
      gsapReveal(rootRef.current, { delay: Math.min(index, 8) * 0.04 });
    }
  }, [index]);

  useEffect(() => {
    const el = percentRef.current;
    if (!el) return;
    const { kill } = countUp((v) => (el.textContent = `${v}%`), {
      to: Math.max(0, Math.min(100, percent)),
      delay: Math.min(index, 8) * 0.04,
    });
    return kill;
  }, [percent, index]);

  return (
    <div ref={rootRef} className="h-full opacity-0">
      <div
        className={cn(
          "group relative flex h-full flex-col overflow-hidden rounded-lg pl-4 pr-4",
          "bg-doc-surface shadow-doc dark:border dark:border-[rgb(var(--doc-ink)/0.12)] dark:shadow-none",
          "transition-[transform,box-shadow] duration-150 ease-forge",
          "hover:-translate-y-0.5 hover:shadow-doc-lift active:translate-y-0",
          compact ? "py-3" : "py-4"
        )}
      >
        {/* Left-edge tone bar — the status signal, in place of a filled pill. */}
        <span
          aria-hidden
          className="absolute inset-y-0 left-0 w-[3px]"
          style={{ backgroundColor: `rgb(var(--${toneVar}))` }}
        />

        <header className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="truncate text-[15px] font-semibold leading-snug tracking-[-0.01em] text-doc-ink">
              <Link
                href={hubResumeHref(project)}
                prefetch
                className="outline-none after:absolute after:inset-0 after:content-[''] group-focus-within:underline"
              >
                {project.name}
              </Link>
            </h2>
            <p className="mt-1 flex min-w-0 items-center gap-1.5 text-[12px] text-doc-ink/60">
              <CategoryIcon
                size={12}
                className="shrink-0"
                style={{ color: `rgb(var(--${categoryToneVar}))` }}
              />
              <span className="truncate capitalize">
                {project.category.replace(/_/g, " ")}
              </span>
              <span aria-hidden className="text-doc-ink/30">
                /
              </span>
              <span className="truncate font-mono text-[11px] uppercase tracking-[0.04em] text-doc-ink/45">
                {PROJECT_GOAL_LABELS[project.goal]}
              </span>
            </p>
          </div>

          {/* Status: a dot + sentence-case label, not a filled all-caps chip. */}
          <span className="flex shrink-0 items-center gap-1.5 text-[11px] font-medium text-doc-ink/70">
            <span
              aria-hidden
              className="h-1.5 w-1.5 shrink-0 rounded-full"
              style={{ backgroundColor: `rgb(var(--${toneVar}))` }}
            />
            {PROJECT_STATUS_LABELS[project.status]}
          </span>
        </header>

        {!compact && (
          <div className="mt-4">
            <div className="flex items-baseline justify-between">
              <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-doc-ink/45">
                Pipeline
              </span>
              <span className="font-mono text-[12px] font-medium text-doc-ink">
                <span ref={percentRef}>0%</span>
              </span>
            </div>
            <PipelineBar sourced={sourced} percent={percent} ready={ready} tone={toneVar} />
          </div>
        )}

        <div
          className={cn(
            "flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-doc-ink/55",
            compact ? "mb-3 mt-2.5" : "mb-3.5 mt-3.5"
          )}
        >
          <span className="inline-flex items-center gap-1">
            <FileText size={11} className="text-doc-ink/35" />
            <span className="num">{project.documents.length}</span>
            <span>source{project.documents.length === 1 ? "" : "s"}</span>
          </span>
          {needsAttention && (
            <span
              className="inline-flex items-center gap-1 font-medium"
              style={{ color: `rgb(var(--doc-brick))` }}
            >
              <AlertTriangle size={11} />
              <span className="num">{issues}</span>
              <span>to decide</span>
            </span>
          )}
          <span className="num ml-auto font-mono text-doc-ink/40">
            {timeAgo(project.updatedAt)}
          </span>
        </div>

        <footer
          className={cn(
            "mt-auto flex items-center justify-between gap-2 border-t pt-3",
            "border-[rgb(var(--doc-ink)/0.08)]"
          )}
        >
          <span
            className={cn(
              "inline-flex items-center gap-1.5 text-[12px] font-medium text-doc-ink/60",
              "transition-colors duration-micro group-hover:text-doc-teal"
            )}
          >
            {resume === "report" ? "Open report" : `Resume ${stepLabel(resume).toLowerCase()}`}
            <ArrowRight
              size={13}
              className="transition-transform duration-micro ease-forge group-hover:translate-x-1"
            />
          </span>
          {/* Raised above the card-wide link overlay so it stays clickable. */}
          <span className="relative z-10">
            <RemoveJobButton
              projectId={project.id}
              projectName={project.name}
              onRemoved={onRemoved}
            />
          </span>
        </footer>
      </div>
    </div>
  );
}

/**
 * Three honest segments built from fields already on `Project` — sourced (has
 * at least one document), setup (the real `completionScore`), ready (status
 * has reached `ready_to_generate` or beyond). Not a stand-in for citation
 * coverage, which isn't loaded on the hub — see the design note in the plan.
 */
function PipelineBar({
  sourced,
  percent,
  ready,
  tone,
}: {
  sourced: boolean;
  percent: number;
  ready: boolean;
  tone: string;
}) {
  const setupRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = setupRef.current;
    if (!el) return;
    el.style.setProperty("--fill", `${Math.max(0, Math.min(100, percent))}%`);
  }, [percent]);

  return (
    <div className="mt-1.5 flex items-center gap-1" role="img" aria-label={`Sourced: ${sourced ? "yes" : "no"}. Setup: ${percent}%. Ready: ${ready ? "yes" : "no"}.`}>
      <span
        className={cn(
          "h-1.5 flex-1 rounded-full transition-colors duration-300",
          sourced ? "" : "bg-[rgb(var(--doc-ink)/0.1)]"
        )}
        style={sourced ? { backgroundColor: `rgb(var(--${tone}))` } : undefined}
      />
      <span
        ref={setupRef}
        className="relative h-1.5 flex-[2] overflow-hidden rounded-full bg-[rgb(var(--doc-ink)/0.1)]"
      >
        <span
          className="absolute inset-y-0 left-0 rounded-full transition-[width] duration-700 ease-out"
          style={{ width: "var(--fill, 0%)", backgroundColor: `rgb(var(--${tone}))` }}
        />
      </span>
      <span
        className={cn(
          "h-1.5 flex-1 rounded-full transition-colors duration-300",
          ready ? "" : "bg-[rgb(var(--doc-ink)/0.1)]"
        )}
        style={ready ? { backgroundColor: `rgb(var(--doc-moss))` } : undefined}
      />
    </div>
  );
}
