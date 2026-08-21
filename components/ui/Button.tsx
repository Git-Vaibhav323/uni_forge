"use client";

import { cn } from "@/lib/utils";
import { ButtonHTMLAttributes, forwardRef } from "react";
import { Check, Loader2 } from "lucide-react";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  /** Shows a spinner, blocks the click, and swaps in `loadingLabel`. */
  loading?: boolean;
  /** What the button is doing right now — "Printing report…", not "Loading". */
  loadingLabel?: React.ReactNode;
  /** Briefly confirms the action landed. Driven by `useAsyncAction`. */
  success?: boolean;
  successLabel?: React.ReactNode;
  /** Leading icon. Replaced by the spinner while loading. */
  icon?: React.ReactNode;
}

const variants: Record<Variant, string> = {
  // Solid accent fill — the one genuinely primary action on a screen. Flat,
  // not glowing; the only motion is a slightly darker hover fill.
  primary:
    "rounded-md bg-accent text-accent-contrast " +
    "hover:bg-accent-hover active:brightness-95 " +
    "disabled:bg-line-strong disabled:text-faint",
  // A bordered surface, restrained hover — no translucency effect.
  secondary:
    "rounded-md border border-line bg-panel text-ink hover:border-line-strong hover:bg-hover " +
    "active:bg-line/40 disabled:text-faint",
  ghost:
    "rounded-md text-ink hover:bg-hover active:bg-line/60 " +
    "disabled:text-faint disabled:hover:bg-transparent",
  // A tinted surface in the danger tone — a clear destructive affordance
  // without a solid alarm-red fill.
  danger:
    "rounded-md border border-conflict/30 bg-conflict-soft text-conflict " +
    "hover:border-conflict/50 hover:bg-conflict/15 active:bg-conflict/20 " +
    "disabled:border-line-strong disabled:bg-line-strong disabled:text-faint",
};

const sizes: Record<Size, string> = {
  sm: "h-7 px-2.5 text-[13px]",
  md: "h-9 px-3.5 text-sm",
};

/**
 * The one button.
 *
 * Two things it does that the old one didn't:
 *
 * **It owns its pending state.** Call sites used to swap the label themselves
 * (`{busy ? "Downloading…" : "Download"}`), which meant every async action
 * re-invented the pattern and the button changed width mid-click.
 *
 * **It never jumps.** Idle, loading and success labels are stacked in the same
 * grid cell, so the button is always as wide as its widest state and the row
 * around it does not reflow when the state changes.
 */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = "secondary",
      size = "md",
      loading = false,
      loadingLabel,
      success = false,
      successLabel,
      icon,
      children,
      disabled,
      type = "button",
      ...props
    },
    ref
  ) => {
    const showLoading = loading;
    const showSuccess = success && !loading;
    // Only swap the text when the caller actually supplied alternate wording;
    // otherwise the label stays put and just gains a spinner.
    const hasBusyLabel = loadingLabel !== undefined && loadingLabel !== children;
    const hasDoneLabel = successLabel !== undefined && successLabel !== children;
    const hideIdle =
      (showLoading && hasBusyLabel) || (showSuccess && hasDoneLabel);

    const leading = showLoading ? (
      <Loader2 size={size === "sm" ? 13 : 14} className="shrink-0 animate-spin" />
    ) : showSuccess ? (
      <Check size={size === "sm" ? 13 : 14} className="shrink-0" />
    ) : (
      icon
    );

    return (
      <button
        ref={ref}
        type={type}
        disabled={disabled || loading}
        aria-busy={loading || undefined}
        data-state={showLoading ? "loading" : showSuccess ? "success" : "idle"}
        className={cn(
          "inline-flex items-center justify-center gap-1.5 font-medium",
          "cursor-pointer select-none",
          "transition-[background-color,border-color,color,filter,box-shadow,transform]",
          "duration-micro ease-forge",
          // A 1px press. Enough to feel mechanical, not enough to shift the row.
          "active:translate-y-px",
          "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
          "disabled:cursor-not-allowed disabled:active:translate-y-0",
          variants[variant],
          sizes[size],
          className
        )}
        {...props}
      >
        {leading}
        {/* All three labels share one grid cell: the button is sized by the
            widest, so switching state never reflows the row. */}
        <span className="grid items-center">
          <span
            aria-hidden={hideIdle || undefined}
            className={cn(
              "col-start-1 row-start-1 inline-flex items-center gap-1.5 whitespace-nowrap",
              hideIdle && "invisible"
            )}
          >
            {children}
          </span>
          {hasBusyLabel && (
            <span
              aria-hidden={!showLoading || undefined}
              className={cn(
                "col-start-1 row-start-1 inline-flex items-center gap-1.5 whitespace-nowrap",
                !showLoading && "invisible"
              )}
            >
              {loadingLabel}
            </span>
          )}
          {hasDoneLabel && (
            <span
              aria-hidden={!showSuccess || undefined}
              className={cn(
                "col-start-1 row-start-1 inline-flex items-center gap-1.5 whitespace-nowrap",
                !showSuccess && "invisible"
              )}
            >
              {successLabel}
            </span>
          )}
        </span>
      </button>
    );
  }
);
Button.displayName = "Button";
