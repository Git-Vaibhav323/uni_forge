"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Check,
  FileText,
  Globe,
  Menu,
  MessageSquare,
  SkipForward,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { collectUserInputs, type InputRecord } from "@/lib/analytics";
import type { Project, Question } from "@/lib/types";
import type { WorkflowStep } from "@/lib/workflow";
import { RemoveJobButton } from "@/components/projects/RemoveJobButton";

/**
 * The three-line menu. Available on every job step so context never has to be
 * hunted across tabs: what you typed, what you were asked, and where you have
 * already been.
 *
 * Focus is trapped while open and returned to the trigger on close.
 */
export function JobContextMenu({
  project,
  questions,
  steps,
}: {
  project: Project | undefined;
  questions: Question[] | undefined;
  steps: WorkflowStep[];
}) {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  const close = useCallback(() => {
    setOpen(false);
    triggerRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!open) return;

    // Move focus into the panel once it mounts.
    const focusables = () =>
      Array.from(
        panelRef.current?.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])'
        ) ?? []
      );
    focusables()[0]?.focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        close();
        return;
      }
      if (event.key !== "Tab") return;

      const items = focusables();
      if (items.length === 0) return;
      const first = items[0]!;
      const last = items[items.length - 1]!;
      const active = document.activeElement;

      if (event.shiftKey && active === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && active === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, close]);

  const inputs = collectUserInputs(project, questions);
  const history = (questions ?? []).filter((q) => q.status !== "open");

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label="Open job context: your inputs, question history, previous steps"
        className={
          "inline-flex h-8 items-center gap-1.5 border bg-panel px-2.5 text-[13px] " +
          "transition-colors duration-micro " +
          (open
            ? "border-accent/50 bg-accent-soft text-ink"
            : "border-line text-ink hover:border-line-strong hover:bg-hover")
        }
      >
        <Menu
          size={15}
          className={
            "transition-transform duration-panel ease-forge " +
            (open ? "rotate-90" : "")
          }
        />
        <span className="hidden sm:inline">Context</span>
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div
            className="absolute inset-0 animate-fade-in bg-ink/40"
            onClick={close}
            aria-hidden="true"
          />

          <div
            ref={panelRef}
            role="dialog"
            aria-modal="true"
            aria-label="Job context"
            className="relative flex h-full w-full animate-slide-in-right flex-col border-l border-line bg-panel shadow-overlay sm:w-[26rem]"
          >
            <div className="flex items-center justify-between border-b border-line px-4 py-3">
              <div className="min-w-0">
                <p className="label-caps">Job context</p>
                <p className="truncate text-[13px] font-medium">
                  {project?.name ?? "Job"}
                </p>
              </div>
              <button
                type="button"
                onClick={close}
                aria-label="Close job context"
                className="p-1 text-muted hover:text-ink"
              >
                <X size={16} />
              </button>
            </div>

            <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto">
              <Section title="Your inputs" count={inputs.length}>
                {inputs.length === 0 ? (
                  <Blank>Nothing entered on this job yet.</Blank>
                ) : (
                  <ul className="divide-y divide-line">
                    {inputs.map((record, i) => (
                      <InputRow key={`${record.label}-${i}`} record={record} />
                    ))}
                  </ul>
                )}
              </Section>

              <Section title="Question history" count={history.length}>
                {history.length === 0 ? (
                  <Blank>
                    No questions answered yet. They appear here with the time
                    each one was settled.
                  </Blank>
                ) : (
                  <ul className="divide-y divide-line">
                    {history.map((q) => (
                      <li key={q.id} className="flex gap-2.5 px-4 py-2.5">
                        {q.status === "answered" ? (
                          <Check
                            size={14}
                            className="mt-0.5 shrink-0 text-verified"
                          />
                        ) : (
                          <SkipForward
                            size={14}
                            className="mt-0.5 shrink-0 text-faint"
                          />
                        )}
                        <div className="min-w-0 flex-1">
                          <p className="text-[13px] leading-snug text-ink">
                            {q.text}
                          </p>
                          {q.answer && (
                            <p className="mt-0.5 font-mono text-[12px] text-muted">
                              → {q.answer}
                            </p>
                          )}
                          {q.answeredAt && (
                            <p className="mt-0.5 font-mono text-[11px] text-faint">
                              {new Date(q.answeredAt).toLocaleString()}
                            </p>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Section>

              <Section title="Previous steps">
                <ul className="divide-y divide-line">
                  {steps.map((step) => (
                    <li key={step.id}>
                      {step.navigable ? (
                        <Link
                          href={step.href}
                          onClick={close}
                          className="flex items-center justify-between gap-3 px-4 py-2.5 hover:bg-paper"
                        >
                          <StepRow step={step} />
                        </Link>
                      ) : (
                        <div className="flex items-center justify-between gap-3 px-4 py-2.5 opacity-60">
                          <StepRow step={step} />
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              </Section>
            </div>

            {project && (
              <div className="border-t border-line px-4 py-3">
                <RemoveJobButton
                  projectId={project.id}
                  projectName={project.name}
                  redirectTo="/"
                />
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}

function StepRow({ step }: { step: WorkflowStep }) {
  return (
    <>
      <span className="min-w-0">
        <span className="block text-[13px] font-medium text-ink">
          {step.label}
        </span>
        <span className="block text-[12px] text-muted">{step.summary}</span>
      </span>
      <span
        className={cn(
          "shrink-0 font-mono text-[11px] uppercase",
          step.state === "done" && "text-verified",
          step.state === "current" && "text-ink",
          step.state === "blocked" && "text-conflict",
          step.state === "todo" && "text-faint"
        )}
      >
        {step.state === "blocked" ? "needs you" : step.state}
      </span>
    </>
  );
}

function InputRow({ record }: { record: InputRecord }) {
  const icon =
    record.origin === "web" ? (
      <Globe size={13} className="mt-0.5 shrink-0 text-faint" />
    ) : record.origin === "upload" ? (
      <FileText size={13} className="mt-0.5 shrink-0 text-faint" />
    ) : record.origin === "answer" ? (
      <MessageSquare size={13} className="mt-0.5 shrink-0 text-faint" />
    ) : null;

  return (
    <li className="flex gap-2.5 px-4 py-2.5">
      {icon ?? <span className="w-[13px] shrink-0" aria-hidden="true" />}
      <div className="min-w-0 flex-1">
        <p className="label-caps capitalize">{record.label}</p>
        <p className="break-words text-[13px] text-ink">{record.value}</p>
        {record.at && (
          <p className="mt-0.5 font-mono text-[11px] text-faint">
            {new Date(record.at).toLocaleString()}
          </p>
        )}
      </div>
    </li>
  );
}

function Section({
  title,
  count,
  children,
}: {
  title: string;
  count?: number;
  children: React.ReactNode;
}) {
  return (
    <section className="border-b border-line last:border-b-0">
      <h2 className="label-caps sticky top-0 z-10 bg-paper/95 px-4 py-2">
        {title}
        {typeof count === "number" && ` (${count})`}
      </h2>
      {children}
    </section>
  );
}

function Blank({ children }: { children: React.ReactNode }) {
  return (
    <p className="px-4 py-4 text-[12px] leading-relaxed text-muted">
      {children}
    </p>
  );
}
