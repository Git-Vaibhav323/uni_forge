import { Badge } from "@/components/ui/Badge";
import type { CatalogSummary } from "@/lib/types";

/**
 * What the enrichment run actually achieved, in the numbers the brief asks to
 * be shown: how much was classified, how much identity was resolved, and how
 * much of the 252-column format is filled.
 */
export function CatalogSummaryBar({ summary }: { summary: CatalogSummary }) {
  const pct = (part: number) =>
    summary.total ? Math.round((100 * part) / summary.total) : 0;

  return (
    <div className="glass rounded-xl">
      <div className="grid grid-cols-2 divide-[var(--glass-border-soft)] sm:grid-cols-3 lg:grid-cols-5 lg:divide-x">
        <Stat label="Rows" value={summary.total.toLocaleString()} />
        <Stat
          label="Classified"
          value={`${pct(summary.classified)}%`}
          detail={`${summary.classified.toLocaleString()} of ${summary.total.toLocaleString()}`}
          tone={pct(summary.classified) >= 80 ? "verified" : "review"}
        />
        <Stat
          label="Brand resolved"
          value={`${pct(summary.brandResolved)}%`}
          detail={`${summary.brandResolved.toLocaleString()} rows`}
          tone={pct(summary.brandResolved) >= 80 ? "verified" : "review"}
        />
        <Stat
          label="Column fill"
          value={`${Math.round(summary.meanCoverage * 100)}%`}
          detail={`mean of ${summary.columnCount} columns`}
        />
        <Stat
          label="Need a decision"
          value={summary.needsReview.toLocaleString()}
          detail="conflicting or unresolved identity"
          tone={summary.needsReview > 0 ? "review" : "verified"}
        />
      </div>

      <div className="flex flex-wrap items-center gap-2 border-t border-[var(--glass-border-soft)] px-3 py-2">
        <span className="label-caps text-faint">Row status</span>
        <Badge tone="verified">{summary.enriched.toLocaleString()} enriched</Badge>
        <Badge tone="accent">{summary.partial.toLocaleString()} partial</Badge>
        {summary.needsReview > 0 && (
          <Badge tone="review">
            {summary.needsReview.toLocaleString()} needs review
          </Badge>
        )}
        {summary.unclassified > 0 && (
          <Badge tone="missing">
            {summary.unclassified.toLocaleString()} unclassified
          </Badge>
        )}
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  detail,
  tone,
}: {
  label: string;
  value: string;
  detail?: string;
  tone?: "verified" | "review";
}) {
  const toneClass =
    tone === "verified" ? "text-verified" : tone === "review" ? "text-review" : "text-ink";
  return (
    <div className="border-b border-[var(--glass-border-soft)] px-3 py-2.5 lg:border-b-0">
      <p className="label-caps text-faint">{label}</p>
      <p className={`num font-mono text-lg leading-tight ${toneClass}`}>{value}</p>
      {detail && <p className="mt-0.5 font-mono text-[11px] text-faint">{detail}</p>}
    </div>
  );
}
