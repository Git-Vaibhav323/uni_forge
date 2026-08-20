"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

export type ThemeChoice = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";

export const THEME_STORAGE_KEY = "forgedata-theme";

interface ThemeApi {
  /** What the user picked, including "system". */
  theme: ThemeChoice;
  /** What that actually resolves to right now. */
  resolved: ResolvedTheme;
  setTheme: (next: ThemeChoice) => void;
  /** Light → dark → system → light. */
  cycle: () => void;
}

const ThemeContext = createContext<ThemeApi | undefined>(undefined);

/**
 * The script that runs before first paint.
 *
 * Without this the page renders light, then the provider mounts and flips to
 * dark — a white flash on every load for dark-mode users. It is inlined in
 * <head> and blocking on purpose: it is three lines and it has to win the race
 * against the first paint.
 */
export const THEME_INIT_SCRIPT = `
(function () {
  try {
    var stored = localStorage.getItem('${THEME_STORAGE_KEY}');
    var choice = stored === 'light' || stored === 'dark' || stored === 'system' ? stored : 'system';
    var dark = choice === 'dark' || (choice === 'system' &&
      window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.classList.toggle('dark', dark);
  } catch (e) {}
})();
`;

function systemPrefersDark(): boolean {
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

function applyTheme(choice: ThemeChoice): ResolvedTheme {
  const dark = choice === "dark" || (choice === "system" && systemPrefersDark());
  document.documentElement.classList.toggle("dark", dark);
  return dark ? "dark" : "light";
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  // Starts as "system" on both server and client so hydration matches; the
  // real stored choice is read in the effect below. The blocking script has
  // already put the right class on <html>, so nothing flashes in between.
  const [theme, setThemeState] = useState<ThemeChoice>("system");
  const [resolved, setResolved] = useState<ResolvedTheme>("light");

  useEffect(() => {
    const stored = localStorage.getItem(THEME_STORAGE_KEY) as ThemeChoice | null;
    const initial: ThemeChoice =
      stored === "light" || stored === "dark" || stored === "system"
        ? stored
        : "system";
    setThemeState(initial);
    setResolved(applyTheme(initial));
  }, []);

  // Only "system" follows the OS. An explicit choice stays put.
  useEffect(() => {
    if (theme !== "system") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => setResolved(applyTheme("system"));
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [theme]);

  const setTheme = useCallback((next: ThemeChoice) => {
    setThemeState(next);
    localStorage.setItem(THEME_STORAGE_KEY, next);
    setResolved(applyTheme(next));
  }, []);

  const cycle = useCallback(() => {
    setThemeState((current) => {
      const next: ThemeChoice =
        current === "light" ? "dark" : current === "dark" ? "system" : "light";
      localStorage.setItem(THEME_STORAGE_KEY, next);
      setResolved(applyTheme(next));
      return next;
    });
  }, []);

  const value = useMemo<ThemeApi>(
    () => ({ theme, resolved, setTheme, cycle }),
    [theme, resolved, setTheme, cycle]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeApi {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error("useTheme must be used inside a ThemeProvider");
  }
  return ctx;
}
