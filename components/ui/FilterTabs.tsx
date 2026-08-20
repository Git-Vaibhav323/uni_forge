"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

export interface FilterTab<T extends string> {
  id: T;
  label: string;
  count?: number;
}

/**
 * A tab strip whose underline slides between options instead of jumping.
 *
 * The indicator is one absolutely-positioned element moved with `transform`
 * and sized with `scaleX`, measured from the active button. That keeps the
 * motion on the compositor and means the strip works with any number of tabs
 * and any label widths without hard-coded geometry.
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
  const buttonRefs = useRef(new Map<T, HTMLButtonElement>());
  const [indicator, setIndicator] = useState({ left: 0, width: 0 });

  useLayoutEffect(() => {
    function measure() {
      const button = buttonRefs.current.get(value);
      const list = listRef.current;
      if (!button || !list) return;
      setIndicator({
        left: button.offsetLeft,
        width: button.offsetWidth,
      });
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
      className="relative flex flex-wrap gap-1 border-b border-line"
    >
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
              "relative px-3 py-1.5 text-[13px] transition-colors duration-micro",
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

      <span
        aria-hidden
        className="absolute bottom-0 left-0 h-0.5 origin-left bg-accent transition-transform duration-panel ease-forge"
        style={{
          width: 1,
          transform: `translateX(${indicator.left}px) scaleX(${indicator.width})`,
        }}
      />
    </div>
  );
}
