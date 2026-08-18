"use client";

import Link from "next/link";
import { useRef } from "react";
import { Check, Lock } from "lucide-react";
import { cn } from "@/lib/utils";
import type { StepId, WorkflowStep } from "@/lib/workflow";

/**
 * Replaces the horizontal tab bar. Steps are ordered, not equal: a step ahead
 * of the current one is announced but not clickable, and Review only appears
 * in `steps` when the backend raised a hold.
 *
 * Keyboard: arrow keys / Home / End move focus along the stepper (roving
 * tabindex), Enter or Space follows the focused step.
 */
export function JobStepper({
  steps,
  currentStep,
}: {
  steps: WorkflowStep[];
  currentStep: StepId;
}) {
  const itemRefs = useRef<(HTMLAnchorElement | HTMLSpanElement | null)[]>([]);
  const currentIndex = Math.max(
    0,
    steps.findIndex((s) => s.id === currentStep)
  );
  const currentLabel = steps[currentIndex]?.label ?? "";

  function focusItem(index: number) {
    const clamped = (index + steps.length) % steps.length;
    itemRefs.current[clamped]?.focus();
  }

  function onKeyDown(event: React.KeyboardEvent, index: number) {
    switch (event.key) {
      case "ArrowRight":
      case "ArrowDown":
        event.preventDefault();
        focusItem(index + 1);
        break;
      case "ArrowLeft":
      case "ArrowUp":
        event.preventDefault();
        focusItem(index - 1);
        break;
      case "Home":
        event.preventDefault();
        focusItem(0);
        break;
      case "End":
        event.preventDefault();
        focusItem(steps.length - 1);
        break;
      default:
        break;
    }
  }

  return (
    <nav aria-label="Job progress" className="w-full">
      {/* Compact form for narrow screens. */}
      <div className="sm:hidden">
        <p className="font-mono text-[11px] uppercase tracking-[0.1em] text-muted">
          Step {currentIndex + 1} of {steps.length} · {currentLabel}
        </p>
        <div
          className="mt-1.5 flex gap-1"
          role="progressbar"
          aria-valuemin={1}
          aria-valuemax={steps.length}
          aria-valuenow={currentIndex + 1}
          aria-valuetext={`Step ${currentIndex + 1} of ${
            steps.length
          }: ${currentLabel}`}
        >
          {steps.map((step, index) => (
            <span
              key={step.id}
              className={cn(
                "h-1 flex-1",
                index < currentIndex
                  ? "bg-verified"
                  : index === currentIndex
                  ? "bg-ink"
                  : "bg-line"
              )}
            />
          ))}
        </div>
        <p className="mt-1 text-[12px] text-muted">
          {steps[currentIndex]?.summary}
        </p>
      </div>

      {/* Full stepper. */}
      <ol className="hidden items-center gap-1 sm:flex">
        {steps.map((step, index) => {
          const isCurrent = step.id === currentStep;
          const tabIndex = index === currentIndex ? 0 : -1;

          const dot = (
            <span
              aria-hidden="true"
              className={cn(
                "flex h-4 w-4 shrink-0 items-center justify-center rounded-full border text-[9px]",
                step.state === "done" && "border-verified bg-verified text-white",
                step.state === "current" && "border-ink bg-ink text-paper",
                step.state === "blocked" &&
                  "border-conflict bg-conflict-soft text-conflict",
                step.state === "todo" && "border-line-strong bg-panel text-faint"
              )}
            >
              {step.state === "done" ? (
                <Check size={10} strokeWidth={3} />
              ) : step.state === "blocked" ? (
                <Lock size={9} strokeWidth={2.5} />
              ) : (
                index + 1
              )}
            </span>
          );

          const body = (
            <>
              {dot}
              <span className="whitespace-nowrap">{step.label}</span>
            </>
          );

          const shared = cn(
            "flex items-center gap-1.5 px-2 py-1 text-[13px]",
            isCurrent ? "font-medium text-ink" : "text-muted",
            step.state === "blocked" && !isCurrent && "text-conflict"
          );

          return (
            <li key={step.id} className="flex items-center gap-1">
              {index > 0 && (
                <span
                  aria-hidden="true"
                  className={cn(
                    "h-px w-6",
                    index <= currentIndex ? "bg-line-strong" : "bg-line"
                  )}
                />
              )}

              {step.navigable && !isCurrent ? (
                <Link
                  href={step.href}
                  ref={(el) => {
                    itemRefs.current[index] = el;
                  }}
                  tabIndex={tabIndex}
                  onKeyDown={(e) => onKeyDown(e, index)}
                  title={step.summary}
                  className={cn(shared, "hover:text-ink hover:underline")}
                >
                  {body}
                  <span className="sr-only">— {step.summary}</span>
                </Link>
              ) : (
                <span
                  ref={(el) => {
                    itemRefs.current[index] = el;
                  }}
                  tabIndex={tabIndex}
                  onKeyDown={(e) => onKeyDown(e, index)}
                  aria-current={isCurrent ? "step" : undefined}
                  aria-disabled={!step.navigable || undefined}
                  title={step.summary}
                  className={cn(shared, !step.navigable && "cursor-default")}
                >
                  {body}
                  <span className="sr-only">
                    — {step.summary}
                    {!step.navigable && ", not reachable yet"}
                  </span>
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
