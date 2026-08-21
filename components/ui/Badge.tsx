import { cn } from "@/lib/utils";

type Tone = "verified" | "review" | "conflict" | "missing" | "accent" | "neutral";

// Low-alpha glass fill + a matching-colour border, so status chips read as
// small glass pills instead of flat colour blocks — same tone→colour mapping
// as before, only the surface treatment changed.
const tones: Record<Tone, string> = {
  verified: "bg-[rgb(var(--glow-verified)/0.12)] text-verified border-[rgb(var(--glow-verified)/0.3)]",
  review: "bg-[rgb(var(--glow-review)/0.12)] text-review border-[rgb(var(--glow-review)/0.3)]",
  conflict: "bg-[rgb(var(--glow-conflict)/0.12)] text-conflict border-[rgb(var(--glow-conflict)/0.3)]",
  missing: "bg-[rgb(var(--missing)/0.1)] text-muted border-[rgb(var(--missing)/0.25)]",
  accent: "bg-[rgb(var(--glow-accent)/0.12)] text-accent border-[rgb(var(--glow-accent)/0.3)]",
  neutral: "bg-[var(--glass-bg-2)] text-ink border-[var(--glass-border-soft)]",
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
        "inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 font-mono text-[11px] font-medium uppercase tracking-[0.04em] backdrop-blur-sm",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
