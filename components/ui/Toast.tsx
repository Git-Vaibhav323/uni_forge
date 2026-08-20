"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { AlertTriangle, Check, Info, X } from "lucide-react";
import { cn } from "@/lib/utils";

type ToastTone = "success" | "error" | "info";

interface Toast {
  id: number;
  tone: ToastTone;
  title: string;
  /** Optional second line — the reason, not a restatement of the title. */
  body?: string;
  /** A single recovery action, e.g. "Try again". */
  action?: { label: string; onClick: () => void };
}

interface ToastApi {
  success: (title: string, body?: string) => void;
  error: (title: string, body?: string, action?: Toast["action"]) => void;
  info: (title: string, body?: string) => void;
  dismiss: (id: number) => void;
}

const ToastContext = createContext<ToastApi | undefined>(undefined);

const TONE: Record<ToastTone, { icon: typeof Check; className: string }> = {
  success: { icon: Check, className: "text-verified" },
  error: { icon: AlertTriangle, className: "text-conflict" },
  info: { icon: Info, className: "text-accent" },
};

// Errors stay until dismissed — a failure the user missed is a failure they
// think never happened. Confirmations get out of the way on their own.
const DURATION: Record<ToastTone, number> = {
  success: 3500,
  info: 4500,
  error: 0,
};

/**
 * A restrained notification shelf.
 *
 * Used for things that finish somewhere other than where the user is looking:
 * an upload completing, a report becoming ready, a decision being recorded. In
 * place, inline state on the control itself is still the primary feedback —
 * this is the receipt, not the progress bar.
 */
export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((t) => t.id !== id));
  }, []);

  const push = useCallback(
    (tone: ToastTone, title: string, body?: string, action?: Toast["action"]) => {
      const id = nextId.current++;
      // Three at a time. A stack taller than that is a log, and nobody reads it.
      setToasts((current) => [...current.slice(-2), { id, tone, title, body, action }]);
    },
    []
  );

  const api = useMemo<ToastApi>(
    () => ({
      success: (title, body) => push("success", title, body),
      error: (title, body, action) => push("error", title, body, action),
      info: (title, body) => push("info", title, body),
      dismiss,
    }),
    [push, dismiss]
  );

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        // `polite` so a confirmation never interrupts what is being read, and
        // the region stays mounted so additions are actually announced.
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[min(22rem,calc(100vw-2rem))] flex-col gap-2"
      >
        {toasts.map((toast) => (
          <ToastRow key={toast.id} toast={toast} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

function ToastRow({
  toast,
  onDismiss,
}: {
  toast: Toast;
  onDismiss: (id: number) => void;
}) {
  const { icon: Icon, className } = TONE[toast.tone];

  useEffect(() => {
    const ms = DURATION[toast.tone];
    if (ms <= 0) return;
    const timer = setTimeout(() => onDismiss(toast.id), ms);
    return () => clearTimeout(timer);
  }, [toast.id, toast.tone, onDismiss]);

  return (
    <div
      className={cn(
        "pointer-events-auto flex items-start gap-2.5 border border-line bg-panel px-3 py-2.5",
        "shadow-overlay animate-toast-in motion-reduce:animate-none"
      )}
    >
      <Icon size={14} className={cn("mt-0.5 shrink-0", className)} />
      <div className="min-w-0 flex-1">
        <p className="text-[13px] font-medium text-ink">{toast.title}</p>
        {toast.body && (
          <p className="mt-0.5 text-[12px] leading-relaxed text-muted">
            {toast.body}
          </p>
        )}
        {toast.action && (
          <button
            type="button"
            onClick={() => {
              toast.action?.onClick();
              onDismiss(toast.id);
            }}
            className="mt-1.5 text-[12px] font-medium text-accent underline underline-offset-2 hover:no-underline"
          >
            {toast.action.label}
          </button>
        )}
      </div>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        aria-label="Dismiss notification"
        className="-mr-1 -mt-1 shrink-0 p-1 text-faint transition-colors duration-micro hover:text-ink"
      >
        <X size={13} />
      </button>
    </div>
  );
}

/**
 * Notifications. Safe to call from anywhere under `ToastProvider`; outside one
 * it no-ops rather than throwing, so a component can be rendered in isolation.
 */
export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  return ctx ?? NOOP;
}

const NOOP: ToastApi = {
  success: () => {},
  error: () => {},
  info: () => {},
  dismiss: () => {},
};
