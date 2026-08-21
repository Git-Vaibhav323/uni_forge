"use client";

import { Badge } from "@/components/ui/Badge";
import { CATALOG_STATUS_LABELS, type CatalogLine, type CatalogLineStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const statusTone: Record<
  CatalogLineStatus,
  "verified" | "accent" | "review" | "missing"
> = {
  enriched: "verified",
  partial: "accent",
  needs_review: "review",
  unclassified: "missing",
};

/**
 * The columns worth scanning across a thousand rows. The other ~240 live in
 * the row detail panel — a table showing all 252 is a spreadsheet, not a view.
 */
const COLUMNS: { key: string; label: string; className?: string }[] = [
  { key: "Mfg_Part_Num", label: "Part number", className: "w-[9rem]" },
  { key: "Part_Desc", label: "Input description", className: "min-w-[16rem]" },
  { key: "Classpath", label: "Classpath", className: "min-w-[14rem]" },
  { key: "BRAND_NAME", label: "Brand", className: "w-[9rem]" },
  { key: "SHORT_DESC", label: "Product title", className: "min-w-[20rem]" },
  { key: "INVOICE_DESC", label: "Invoice desc", className: "min-w-[12rem]" },
];

export function CatalogTable({
  lines,
  selectedId,
  onSelect,
}: {
  lines: CatalogLine[];
  selectedId?: string;
  onSelect: (line: CatalogLine) => void;
}) {
  return (
    <div className="glass overflow-x-auto rounded-xl">
      <table className="w-full border-collapse text-left text-[13px]">
        <thead>
          <tr className="border-b border-[var(--glass-border-soft)]">
            <th className="label-caps px-3 py-2 text-faint">Status</th>
            {COLUMNS.map((column) => (
              <th
                key={column.key}
                className={cn("label-caps px-3 py-2 text-faint", column.className)}
              >
                {column.label}
              </th>
            ))}
            <th className="label-caps px-3 py-2 text-right text-faint">Fill</th>
          </tr>
        </thead>
        <tbody>
          {lines.map((line) => (
            <tr
              key={line.id}
              onClick={() => onSelect(line)}
              tabIndex={0}
              role="button"
              aria-pressed={line.id === selectedId}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onSelect(line);
                }
              }}
              className={cn(
                "cursor-pointer border-b border-[var(--glass-border-soft)] align-top last:border-b-0 hover:bg-line/20",
                line.id === selectedId && "bg-accent-soft/40"
              )}
            >
              <td className="px-3 py-2">
                <Badge tone={statusTone[line.status]}>
                  {CATALOG_STATUS_LABELS[line.status]}
                </Badge>
              </td>
              {COLUMNS.map((column) => (
                <td key={column.key} className={cn("px-3 py-2", column.className)}>
                  <Cell
                    value={line.values[column.key] ?? ""}
                    reason={line.withheld[column.key]}
                    mono={column.key === "Mfg_Part_Num"}
                  />
                </td>
              ))}
              <td className="num px-3 py-2 text-right font-mono text-[11px] text-muted">
                {Math.round(line.coverage * 100)}%
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * A value, or — when there isn't one — why not. An unexplained blank and a
 * deliberate abstention must not look the same.
 */
function Cell({
  value,
  reason,
  mono,
}: {
  value: string;
  reason?: string;
  mono?: boolean;
}) {
  if (value) {
    return <span className={cn(mono && "font-mono text-[12px]")}>{value}</span>;
  }
  if (reason) {
    return (
      <span className="font-mono text-[11px] italic text-faint" title={reason}>
        withheld — {reason}
      </span>
    );
  }
  return <span className="text-faint">—</span>;
}
