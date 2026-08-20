"use client";

import { Monitor, Moon, Sun } from "lucide-react";
import { useTheme, type ThemeChoice } from "./ThemeProvider";
import { cn } from "@/lib/utils";

const NEXT_LABEL: Record<ThemeChoice, string> = {
  light: "Switch to dark theme",
  dark: "Follow system theme",
  system: "Switch to light theme",
};

const TITLE: Record<ThemeChoice, string> = {
  light: "Light",
  dark: "Dark",
  system: "System",
};

/**
 * Light → Dark → System, in one control.
 *
 * All three icons are stacked in the same box and cross-faded with a small
 * rotation and scale, so the button never resizes and the change reads as one
 * object turning rather than three icons swapping. The label is announced for
 * screen readers as the *next* action, which is what the click will do.
 */
export function ThemeToggle({
  className,
  showLabel = false,
}: {
  className?: string;
  showLabel?: boolean;
}) {
  const { theme, cycle } = useTheme();

  return (
    <button
      type="button"
      onClick={cycle}
      aria-label={NEXT_LABEL[theme]}
      title={`Theme: ${TITLE[theme]}`}
      className={cn(
        "group inline-flex h-7 items-center gap-1.5 rounded px-1.5",
        "text-muted transition-colors duration-micro hover:bg-hover hover:text-ink",
        className
      )}
    >
      <span className="relative grid h-4 w-4 place-items-center">
        <Icon active={theme === "light"}>
          <Sun size={15} />
        </Icon>
        <Icon active={theme === "dark"}>
          <Moon size={14} />
        </Icon>
        <Icon active={theme === "system"}>
          <Monitor size={14} />
        </Icon>
      </span>
      {showLabel && (
        <span className="text-[12px] font-medium">{TITLE[theme]}</span>
      )}
    </button>
  );
}

function Icon({
  active,
  children,
}: {
  active: boolean;
  children: React.ReactNode;
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "col-start-1 row-start-1 transition-all duration-panel ease-forge",
        active
          ? "rotate-0 scale-100 opacity-100"
          : "pointer-events-none -rotate-90 scale-50 opacity-0"
      )}
    >
      {children}
    </span>
  );
}
