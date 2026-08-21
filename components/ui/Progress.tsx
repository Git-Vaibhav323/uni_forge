"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { animateProgressFill } from "@/lib/motion";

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
        style={{ transform: "scaleX(0)" }}
      />
    </div>
  );
}
