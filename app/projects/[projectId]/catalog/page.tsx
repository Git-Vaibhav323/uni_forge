"use client";

import { useState } from "react";
import { Download, RefreshCw, Table2 } from "lucide-react";
import * as api from "@/lib/api";
import { useJob } from "@/components/job/JobProvider";
import { useCatalogPage } from "@/hooks/useProjectData";
import { CatalogRowDetail } from "@/components/catalog/CatalogRowDetail";
import { CatalogSummaryBar } from "@/components/catalog/CatalogSummaryBar";
import { CatalogTable } from "@/components/catalog/CatalogTable";
import { EmptyState } from "@/components/shared/EmptyState";
import { FullScreenLoader } from "@/components/shared/FullScreenLoader";
import { Button } from "@/components/ui/Button";
import {
  CATALOG_STATUS_LABELS,
  DELIVERY_FORMAT_OUTPUT,
  type CatalogLine,
  type CatalogLineStatus,
} from "@/lib/types";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 25;

const FILTERS: (CatalogLineStatus | "all")[] = [
  "all",
  "enriched",
  "partial",
  "needs_review",
  "unclassified",
];

/**
 * Catalog step: the feed rows and the delivery row built from each one.
 *
 * The point of this screen is not that cells are full — it is that every cell
 * either carries a source or says why it is empty. Filtering by
 * `unclassified` is how you find the work still to do.
 */
export default function CatalogStepPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { projectId } = params;
  const { refreshProject, refreshOutputs } = useJob();

  const [offset, setOffset] = useState(0);
  const [filter, setFilter] = useState<CatalogLineStatus | "all">("all");
  const [selected, setSelected] = useState<CatalogLine>();
  const [busy, setBusy] = useState<"enrich" | "export">();
  const [error, setError] = useState<string>();

  const { data, loading, refresh } = useCatalogPage(projectId, {
    offset,
    limit: PAGE_SIZE,
    status: filter === "all" ? undefined : filter,
  });

  async function handleEnrich() {
    setBusy("enrich");
    setError(undefined);
    try {
      await api.enrichCatalog(projectId);
      refresh();
      refreshProject();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(undefined);
    }
  }

  async function handleExport() {
    setBusy("export");
    setError(undefined);
    try {
      // A background prefetch may already have this ready — see JobProvider's
      // readiness effect, which starts the same generation the moment the
      // catalog step finishes processing. Join it instead of generating twice.
      const prefetched = api.peekPrefetchedOutput(projectId, DELIVERY_FORMAT_OUTPUT);
      if (prefetched) api.clearPrefetchedOutput(projectId, DELIVERY_FORMAT_OUTPUT);
      const output = await (
        prefetched ?? api.generateOutput(projectId, DELIVERY_FORMAT_OUTPUT)
      );
      refreshOutputs();
      if (output.downloadUrl) {
        await api.downloadOutput(output);
      } else {
        setError(
          output.qaNotes?.join(" ") ??
            "The export was blocked and no file was written."
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(undefined);
    }
  }

  const summary = data?.summary;
  const lines = data?.lines ?? [];
  const total = data?.total ?? 0;
  const hasRows = (summary?.total ?? 0) > 0;

  if (!loading && !hasRows) {
    return (
      <EmptyState
        icon={Table2}
        title="No catalog rows on this job"
        description="Upload a catalog CSV with the six Unilog input columns (Mfg_Part_Num, Part_Desc, E1_Brand, Unilog_Brand, DIB_Brand, Part_Manuf) on the Evidence step, then run enrichment here."
      />
    );
  }

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-lg">Catalog</h1>
          <p className="mt-0.5 text-[13px] text-muted">
            Every feed row expanded into the {summary?.columnCount ?? 252}-column
            delivery format. Blank cells carry the reason they are blank.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={handleEnrich}
            disabled={busy !== undefined}
          >
            <RefreshCw size={14} />
            {busy === "enrich" ? "Enriching…" : "Re-run enrichment"}
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={handleExport}
            disabled={busy !== undefined || !hasRows}
          >
            <Download size={14} />
            {busy === "export" ? "Building…" : "Download delivery CSV"}
          </Button>
        </div>
      </header>

      {error && (
        <p className="border border-conflict/40 bg-conflict-soft px-3 py-2 text-[12px] text-conflict">
          {error}
        </p>
      )}

      {summary && <CatalogSummaryBar summary={summary} />}

      <div className="flex flex-wrap items-center gap-1">
        {FILTERS.map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => {
              setFilter(value);
              setOffset(0);
              setSelected(undefined);
            }}
            className={cn(
              "border px-2 py-1 font-mono text-[11px] uppercase tracking-[0.04em]",
              value === filter
                ? "border-ink bg-ink text-paper"
                : "border-[var(--glass-border-soft)] text-muted hover:border-line-strong"
            )}
          >
            {value === "all" ? "All" : CATALOG_STATUS_LABELS[value]}
          </button>
        ))}
      </div>

      {loading && lines.length === 0 ? (
        <p className="font-mono text-[11px] text-faint">Loading catalog…</p>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_26rem]">
          <div className="min-w-0 space-y-2">
            <CatalogTable
              lines={lines}
              selectedId={selected?.id}
              onSelect={setSelected}
            />
            <Pager
              offset={offset}
              limit={PAGE_SIZE}
              total={total}
              onChange={(next) => {
                setOffset(next);
                setSelected(undefined);
              }}
            />
          </div>
          <div className="min-w-0">
            {selected ? (
              <CatalogRowDetail line={selected} />
            ) : (
              <div className="border border-dashed border-[var(--glass-border-soft)] px-3 py-6 text-center">
                <p className="text-[12px] text-muted">
                  Select a row to see all {summary?.columnCount ?? 252} columns,
                  their sources, and the reasons behind the blanks.
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {busy && (
        <FullScreenLoader
          label={busy === "enrich" ? "Re-running enrichment…" : "Building delivery file…"}
          detail={
            busy === "enrich"
              ? "Re-classifying and re-describing every row in this feed."
              : "Assembling the 252-column export from the enriched catalog."
          }
        />
      )}
    </div>
  );
}

function Pager({
  offset,
  limit,
  total,
  onChange,
}: {
  offset: number;
  limit: number;
  total: number;
  onChange: (offset: number) => void;
}) {
  if (total <= limit) return null;
  const from = total === 0 ? 0 : offset + 1;
  const to = Math.min(offset + limit, total);

  return (
    <div className="flex items-center justify-between">
      <span className="num font-mono text-[11px] text-faint">
        {from.toLocaleString()}–{to.toLocaleString()} of {total.toLocaleString()}
      </span>
      <div className="flex gap-1">
        <Button
          variant="secondary"
          size="sm"
          disabled={offset === 0}
          onClick={() => onChange(Math.max(offset - limit, 0))}
        >
          Previous
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={to >= total}
          onClick={() => onChange(offset + limit)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}
