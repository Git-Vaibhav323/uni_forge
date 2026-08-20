import { FileText, Globe, ImageIcon } from "lucide-react";
import type { Attribute, Evidence } from "@/lib/types";
import { FieldStatusBadge } from "@/components/shared/StatusBadge";
import { ConfidenceMeter } from "@/components/shared/Meters";
import { EmptyState } from "@/components/shared/EmptyState";

function isWebEvidence(ev: Evidence): boolean {
  const t = (ev.documentType || "").toLowerCase();
  return t === "web" || t === "html" || t === "webpage";
}

function SourceIcon({ ev }: { ev: Evidence }) {
  if (isWebEvidence(ev)) return <Globe size={12} />;
  if (ev.documentType === "image") return <ImageIcon size={12} />;
  return <FileText size={12} />;
}

export function EvidencePanel({ attribute }: { attribute: Attribute | undefined }) {
  if (!attribute) {
    return (
      <EmptyState
        icon={FileText}
        title="No field selected"
        description="Click any row to see exactly where its value came from."
      />
    );
  }

  const cited = attribute.evidence.length > 0;
  const value = attribute.normalizedValue ?? attribute.rawValue;

  return (
    <div key={attribute.id} className="animate-fade-rise">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="text-[13px] font-semibold capitalize">
          {attribute.name.replace(/_/g, " ")}
        </h3>
        <FieldStatusBadge status={attribute.status} />
      </div>

      {/* The claim, stated once and large. Everything under it is the working:
          where it came from and how far to trust it. A field with no source
          says "Not established" rather than showing a bare number that would
          read as fact. */}
      <div
        className={
          "mb-4 border-l-2 py-1.5 pl-3 " +
          (!cited
            ? "border-l-missing"
            : attribute.status === "conflicting"
            ? "border-l-conflict"
            : attribute.status === "verified"
            ? "border-l-verified"
            : "border-l-review")
        }
      >
        {value ? (
          <p className="num font-mono text-[19px] font-semibold leading-tight text-ink">
            {value}
            {attribute.unit && (
              <span className="ml-1 text-[13px] font-normal text-muted">
                {attribute.unit}
              </span>
            )}
          </p>
        ) : (
          <p className="text-[15px] font-medium text-muted">Not established</p>
        )}
        <p className="mt-0.5 text-[12px] text-muted">
          {!cited
            ? "No supporting evidence"
            : attribute.status === "conflicting"
            ? `${attribute.evidence.length} sources disagree`
            : `Cited by ${attribute.evidence.length} source${
                attribute.evidence.length === 1 ? "" : "s"
              }`}
        </p>
      </div>

      <dl className="mb-4 space-y-2 text-[13px]">
        <Row label="Raw value">{attribute.rawValue || "—"}</Row>
        {attribute.normalizedValue !== undefined && (
          <Row label="Normalized">
            {attribute.normalizedValue} {attribute.unit}
          </Row>
        )}
        <Row label="Confidence">
          <ConfidenceMeter value={attribute.confidence} />
        </Row>
        <Row label="Risk level">
          <span className="capitalize">{attribute.riskLevel}</span>
        </Row>
      </dl>

      <p className="label-caps mb-2">
        Evidence ({attribute.evidence.length})
      </p>

      {attribute.evidence.length === 0 && (
        <p className="rounded border border-dashed border-line-strong px-3 py-4 text-center text-[12px] text-muted">
          No source found for this field. It cannot be published until
          evidence exists or a reviewer confirms it manually.
        </p>
      )}

      <div className="space-y-2.5">
        {attribute.evidence.map((ev) => (
          <div
            key={ev.id}
            className="rounded border-l-2 border-l-accent bg-surface-soft px-3 py-2.5 transition-colors duration-micro hover:bg-hover"
          >
            <div className="mb-1 flex flex-wrap items-center gap-1.5 font-mono text-[11px] text-muted">
              <SourceIcon ev={ev} />
              {isWebEvidence(ev) ? (
                <a
                  href={ev.documentName}
                  target="_blank"
                  rel="noreferrer"
                  className="max-w-full truncate text-accent hover:underline"
                  title={ev.documentName}
                >
                  {ev.documentName}
                </a>
              ) : (
                <span className="truncate">{ev.documentName}</span>
              )}
              {isWebEvidence(ev) ? (
                <span className="uppercase text-faint">· web</span>
              ) : ev.page ? (
                <span>· p.{ev.page}</span>
              ) : null}
            </div>
            <p className="text-[13px] italic leading-snug text-ink">
              &ldquo;{ev.quote}&rdquo;
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted">{label}</dt>
      <dd className="font-mono text-[12px]">{children}</dd>
    </div>
  );
}
