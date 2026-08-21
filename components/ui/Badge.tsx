import { cn } from "@/lib/utils";

type Tone = "verified" | "review" | "conflict" | "missing" | "accent" | "neutral";

// A tinted soft fill + a matching-colour border — semantic, not neon. Same
// tone→colour mapping app-wide: verified/success = green, review/warning =
// amber, conflict/danger = red.
const tones: Record<Tone, string> = {
  verified: "bg-verified-soft text-verified border-verified/30",
  review: "bg-review-soft text-review border-review/30",
  conflict: "bg-conflict-soft text-conflict border-conflict/30",
  missing: "bg-line/60 text-muted border-line-strong/50",
  accent: "bg-accent-soft text-accent border-accent/30",
  neutral: "bg-panel text-ink border-line",
};

export function Badge({
  children,
  tone = "neutral",
  className,
}: {
  children: React.ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium uppercase tracking-[0.04em]",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
