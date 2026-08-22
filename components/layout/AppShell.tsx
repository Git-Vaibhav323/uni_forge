"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { cn } from "@/lib/utils";

const COLLAPSE_KEY = "forgedata-sidebar-collapsed";

/**
 * The application frame: rail on the left, top bar above the stage.
 *
 * The sidebar is a persistent aside on desktop and a slide-over drawer below
 * `lg`. Both render the same `Sidebar`, so there is one navigation to keep
 * correct rather than two that drift.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawerRef = useRef<HTMLDivElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    setCollapsed(localStorage.getItem(COLLAPSE_KEY) === "1");
  }, []);

  const toggleCollapsed = useCallback(() => {
    setCollapsed((current) => {
      localStorage.setItem(COLLAPSE_KEY, current ? "0" : "1");
      return !current;
    });
  }, []);

  const openDrawer = useCallback(() => {
    openerRef.current = document.activeElement as HTMLElement | null;
    setDrawerOpen(true);
  }, []);

  const closeDrawer = useCallback(() => {
    setDrawerOpen(false);
    // Send focus back where it came from, or it lands on <body>.
    openerRef.current?.focus?.();
  }, []);

  // A navigation while the drawer is open should close it.
  useEffect(() => {
    setDrawerOpen(false);
  }, [pathname]);

  // The auth pages (login, OAuth callback) are the one place in the app with
  // no session yet — there is nothing in the nav rail or top bar that makes
  // sense to show someone who is not signed in, so they render standalone.
  const isAuthRoute = pathname?.startsWith("/auth") ?? false;

  // Escape closes; Tab is trapped inside while it is open.
  useEffect(() => {
    if (!drawerOpen) return;

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeDrawer();
        return;
      }
      if (event.key !== "Tab") return;

      const focusables = drawerRef.current?.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])'
      );
      if (!focusables || focusables.length === 0) return;
      const first = focusables[0]!;
      const last = focusables[focusables.length - 1]!;

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", onKeyDown);
    // Move focus in so the first Tab does not land back in the page behind.
    drawerRef.current?.querySelector<HTMLElement>("a[href]")?.focus();
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen, closeDrawer]);

  // Computed above (before any early return) so every hook in this component
  // still runs in the same order on every render, auth route or not.
  if (isAuthRoute) {
    return <>{children}</>;
  }

  return (
    <div className="flex min-h-screen">
      <div className="hidden lg:block">
        <Sidebar collapsed={collapsed} onToggleCollapsed={toggleCollapsed} />
      </div>

      {/* Mobile drawer */}
      <div
        className={cn(
          "fixed inset-0 z-50 lg:hidden",
          drawerOpen ? "pointer-events-auto" : "pointer-events-none"
        )}
        aria-hidden={!drawerOpen}
      >
        <button
          type="button"
          tabIndex={-1}
          aria-label="Close navigation"
          onClick={closeDrawer}
          className={cn(
            "absolute inset-0 bg-ink/30 backdrop-blur-sm transition-opacity duration-panel",
            drawerOpen ? "opacity-100" : "opacity-0"
          )}
        />
        <div
          ref={drawerRef}
          role="dialog"
          aria-modal="true"
          aria-label="Navigation"
          className={cn(
            "absolute inset-y-0 left-0",
            "transition-transform duration-panel ease-forge",
            drawerOpen ? "translate-x-0" : "-translate-x-full"
          )}
        >
          <Sidebar inDrawer onNavigate={closeDrawer} />
        </div>
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onOpenNav={openDrawer} />
        <main className="min-w-0 flex-1">{children}</main>
      </div>
    </div>
  );
}
