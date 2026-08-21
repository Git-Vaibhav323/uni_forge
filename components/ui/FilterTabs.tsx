"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { gsap, prefersReducedMotion } from "@/lib/motion";

export interface FilterTab<T extends string> {
  id: T;
  label: string;
  count?: number;
}

/**
 * A glass segmented control whose translucent pill glides between options.
 *
 * The measurement (offsetLeft/offsetWidth of the active button, re-measured
 * on resize via ResizeObserver) is unchanged from the original — it's already
 * exactly the "moving translucent highlight" a glass tab strip needs. Only
 * the indicator's rendering changed: a GSAP tween instead of a CSS
 * `transition` class, so its easing/duration can be tuned independently of
 * Tailwind's transition utilities, and a floating glass pill instead of a
 * flat underline.
 *
 * Measured in `useLayoutEffect` so the indicator is in position on the very
 * first paint — in `useEffect` it visibly slides in from the left on mount.
 */
export function FilterTabs<T extends string>({
  tabs,
  value,
  onChange,
  label,
}: {
  tabs: readonly FilterTab<T>[];
  value: T;
  onChange: (next: T) => void;
  label: string;
}) {
  const listRef = useRef<HTMLDivElement>(null);
  const indicatorRef = useRef<HTMLSpanElement>(null);
  const buttonRefs = useRef(new Map<T, HTMLButtonElement>());
  const firstMeasure = useRef(true);

  useLayoutEffect(() => {
    function measure() {
      const button = buttonRefs.current.get(value);
      const list = listRef.current;
      const indicator = indicatorRef.current;
      if (!button || !list || !indicator) return;

      const geometry = { left: button.offsetLeft, width: button.offsetWidth };

      if (firstMeasure.current || prefersReducedMotion()) {
        gsap.set(indicator, { x: geometry.left, width: geometry.width });
        firstMeasure.current = false;
      } else {
        gsap.to(indicator, {
          x: geometry.left,
          width: geometry.width,
          duration: 0.32,
          ease: "power2.out",
        });
      }
    }
    measure();

    // Labels reflow on resize, and the counts can change width when data lands.
    const observer = new ResizeObserver(measure);
    if (listRef.current) observer.observe(listRef.current);
    return () => observer.disconnect();
  }, [value, tabs]);

  function onKeyDown(event: React.KeyboardEvent, index: number) {
    const last = tabs.length - 1;
    let next: number | undefined;
    if (event.key === "ArrowRight") next = index === last ? 0 : index + 1;
    else if (event.key === "ArrowLeft") next = index === 0 ? last : index - 1;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = last;
    if (next === undefined) return;

    event.preventDefault();
    const target = tabs[next]!;
    onChange(target.id);
    buttonRefs.current.get(target.id)?.focus();
  }

  return (
    <div
      ref={listRef}
      role="tablist"
      aria-label={label}
      className="glass relative flex flex-wrap gap-1 rounded-xl p-1"
    >
      <span
        ref={indicatorRef}
        aria-hidden
        className="glass absolute inset-y-1 left-0 rounded-lg !border-[rgb(var(--accent)/0.25)] !bg-[rgb(var(--accent)/0.12)] !shadow-[0_0_12px_0_rgb(var(--glow-accent)/0.25)]"
      />
      {tabs.map((tab, index) => {
        const active = tab.id === value;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              if (el) buttonRefs.current.set(tab.id, el);
              else buttonRefs.current.delete(tab.id);
            }}
            role="tab"
            type="button"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => onKeyDown(e, index)}
            className={cn(
              "relative z-10 px-3 py-1.5 text-[13px] transition-colors duration-micro",
              active ? "font-medium text-ink" : "text-muted hover:text-ink"
            )}
          >
            {tab.label}
            {tab.count !== undefined && (
              <span
                className={cn(
                  "num ml-1.5 font-mono text-[11px] transition-colors duration-micro",
                  active ? "text-accent" : "text-faint"
                )}
              >
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
