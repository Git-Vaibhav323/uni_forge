"use client";

import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { ConfidenceMeter } from "@/components/shared/Meters";
import { CATALOG_STATUS_LABELS, type CatalogLine } from "@/lib/types";
import { cn } from "@/lib/utils";

/**
 * Everything one row produced, grouped the way the delivery format is
 * organised, with the source behind every value and the reason behind every
 * deliberate blank.
 */
const GROUPS: { title: string; match: (column: string) => boolean }[] = [
  {
    title: "Identity",
    match: (c) =>
      [
        "PART_NUMBER",
        "SKU - MY_PART_NUMBER",
        "Mfg_Part_Num",
        "MANUFACTURER_PART_NUMBER",
        "ALTERNATE_PART_NUMBER",
        "MANUFACTURER_NAME",
        "BRAND_NAME",
        "TRADE_NAME",
        "Part_Manuf",
        "E1_Brand",
        "Unilog_Brand",
        "DIB_Brand",
        "Part_Desc",
      ].includes(c),
  },
  {
    title: "Classification",
    match: (c) => ["Dept", "Class", "Fine", "Classpath", "Product Name"].includes(c),
  },
  {
    title: "Descriptions",
    match: (c) =>
      c.endsWith("_DESC") ||
      c === "LONG_DESC1" ||
      c === "MARKETING_DESCRIPTION" ||
      c.startsWith("ITEM_FEATURES_"),
  },
  { title: "Attributes", match: (c) => c.startsWith("ATTRIBUTE_") },
  {
    title: "Sources",
    match: (c) => c === "MFR URL" || c.startsWith("Ref URL"),
  },
  {
    title: "Identifiers & packaging",
    match: (c) =>
      ["UPC", "EAN", "GTIN", "UNSPSC", "Warranty", "List Price"].includes(c) ||
      c.startsWith("Selling ") ||
      ["LENGTH", "HEIGHT", "WIDTH", "WEIGHT", "VOLUME"].some((d) => c.startsWith(d)),
  },
];

export function CatalogRowDetail({ line }: { line: CatalogLine }) {
  const [showWithheld, setShowWithheld] = useState(false);

  const grouped = useMemo(() => {
    const columns = Object.keys(line.values);
    const seen = new Set<string>();
    const groups = GROUPS.map((group) => {
      const members = columns.filter((column) => {
        if (seen.has(column) || !group.match(column)) return false;
        seen.add(column);
        return true;
      });
      return { title: group.title, members };
    });
    const rest = columns.filter((column) => !seen.has(column));
    if (rest.length) groups.push({ title: "Other", members: rest });
    return groups;
  }, [line]);

  const withheldCount = Object.keys(line.withheld).length;

  return (
    <div className="glass rounded-xl">
      <header className="border-b border-[var(--glass-border-soft)] px-3 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-[13px]">{line.mfgPartNum}</span>
          <Badge
            tone={
              line.status === "enriched"
                ? "verified"
                : line.status === "partial"
                  ? "accent"
                  : line.status === "needs_review"
                    ? "review"
                    : "missing"
            }
          >
            {CATALOG_STATUS_LABELS[line.status]}
          </Badge>
          <span className="num ml-auto font-mono text-[11px] text-faint">
            {Math.round(line.coverage * 100)}% filled
          </span>
        </div>
        <p className="mt-1 text-[12px] text-muted">{line.partDesc}</p>
      </header>

      {line.notes.length > 0 && (
        <div className="border-b border-[var(--glass-border-soft)] bg-review-soft/40 px-3 py-2">
          <p className="label-caps text-faint">What the pipeline noticed</p>
          <ul className="mt-1 space-y-0.5">
            {line.notes.map((note) => (
              <li key={note} className="text-[12px] text-ink">
                {note}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex items-center justify-between border-b border-[var(--glass-border-soft)] px-3 py-2">
        <span className="label-caps text-faint">Delivery columns</span>
        <button
          type="button"
          onClick={() => setShowWithheld((v) => !v)}
          className="font-mono text-[11px] text-accent underline-offset-2 hover:underline"
        >
          {showWithheld ? "Hide" : "Show"} {withheldCount} withheld
        </button>
      </div>

      <div className="max-h-[28rem] overflow-y-auto">
        {grouped.map((group) => {
          const visible = group.members.filter(
            (column) => line.values[column] || (showWithheld && line.withheld[column])
          );
          if (!visible.length) return null;
          return (
            <section key={group.title} className="border-b border-[var(--glass-border-soft)] last:border-b-0">
              <h3 className="label-caps bg-line/20 px-3 py-1 text-faint">{group.title}</h3>
              <dl>
                {visible.map((column) => (
                  <ColumnRow
                    key={column}
                    column={column}
                    value={line.values[column] ?? ""}
                    reason={line.withheld[column]}
                    confidence={line.provenance[column]?.confidence}
                    source={line.provenance[column]?.source}
                  />
                ))}
              </dl>
            </section>
          );
        })}
      </div>
    </div>
  );
}

function ColumnRow({
  column,
  value,
  reason,
  confidence,
  source,
}: {
  column: string;
  value: string;
  reason?: string;
  confidence?: number;
  source?: string;
}) {
  const withheld = !value && Boolean(reason);
  return (
    <div
      className={cn(
        "grid grid-cols-[11rem_1fr] gap-3 border-b border-[var(--glass-border-soft)]/60 px-3 py-1.5 last:border-b-0",
        withheld && "bg-missing-soft/30"
      )}
    >
      <dt className="font-mono text-[11px] text-muted">{column}</dt>
      <dd className="min-w-0">
        {value ? (
          <>
            <p className="break-words text-[12px]">{value}</p>
            {source && (
              <div className="mt-0.5 flex flex-wrap items-center gap-2">
                <span className="font-mono text-[10px] text-faint">{source}</span>
                {confidence !== undefined && <ConfidenceMeter value={confidence} />}
              </div>
            )}
          </>
        ) : (
          <p className="text-[11px] italic text-faint">withheld — {reason}</p>
        )}
      </dd>
    </div>
  );
}
