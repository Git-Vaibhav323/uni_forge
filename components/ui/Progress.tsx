"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { animateProgressFill } from "@/lib/motion";

/** Tone → glow colour, so the fill's box-shadow matches its fill colour. */
const GLOW: Record<string, string> = {
  "bg-verified": "rgb(var(--glow-verified) / 0.5)",
  "bg-accent": "rgb(var(--glow-accent) / 0.5)",
  "bg-review": "rgb(var(--glow-review) / 0.5)",
  "bg-ink": "rgb(var(--ink) / 0.25)",
};

export function Progress({
  value,
  className,
  toneClassName = "bg-ink",
}: {
  value: number;
  className?: string;
  toneClassName?: string;
}) {
  const fillRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    animateProgressFill(fillRef.current, value);
  }, [value]);

  const glow = GLOW[toneClassName] ?? GLOW["bg-ink"];

  return (
    <div
      className={cn(
        "glass-input h-1.5 w-full overflow-hidden rounded-full",
        className
      )}
      role="progressbar"
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        ref={fillRef}
        className={cn("h-full origin-left rounded-full", toneClassName)}
        style={{
          transform: "scaleX(0)",
          boxShadow: `inset 0 1px 0 rgb(255 255 255 / 0.35), 0 0 8px 0 ${glow}`,
        }}
      />
    </div>
  );
}
