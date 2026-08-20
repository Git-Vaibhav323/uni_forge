"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { cn } from "@/lib/utils";

/**
 * The 2px accent bar across the top of the app.
 *
 * It answers exactly one question — "did my click register?" — in the window
 * before the next route paints, which is where the app previously looked dead.
 *
 * Honest by construction: the creep animation approaches ~86% and stops. It
 * never reaches the end on its own, because we do not know how long the route
 * will take. Completion is the only thing that fills it, and that is real.
 *
 * A click on any internal link starts it; the pathname changing finishes it.
 * That is more reliable than patching the router, and it means every
 * navigation — link, back button, programmatic push — is covered.
 */
export function GlobalProgressBar() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [state, setState] = useState<"idle" | "running" | "done">("idle");
  const doneTimer = useRef<ReturnType<typeof setTimeout>>();

  // A same-document link click is the earliest possible signal — earlier than
  // anything the router exposes.
  useEffect(() => {
    function onClick(event: MouseEvent) {
      if (event.defaultPrevented) return;
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) {
        return;
      }
      const anchor = (event.target as HTMLElement | null)?.closest("a");
      if (!anchor) return;
      const href = anchor.getAttribute("href");
      if (!href || href.startsWith("#")) return;
      if (anchor.target && anchor.target !== "_self") return;
      if (anchor.hasAttribute("download")) return;

      const url = new URL(anchor.href, window.location.href);
      if (url.origin !== window.location.origin) return;
      // Already here — nothing will change, so nothing should animate.
      if (url.pathname === window.location.pathname && url.search === window.location.search) {
        return;
      }
      setState("running");
    }

    document.addEventListener("click", onClick, { capture: true });
    return () => document.removeEventListener("click", onClick, { capture: true });
  }, []);

  useEffect(() => {
    const onPopState = () => setState("running");
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  // The route actually changed: fill, then fade out.
  useEffect(() => {
    setState((current) => (current === "running" ? "done" : current));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname, searchParams]);

  useEffect(() => {
    if (state !== "done") return;
    clearTimeout(doneTimer.current);
    doneTimer.current = setTimeout(() => setState("idle"), 260);
    return () => clearTimeout(doneTimer.current);
  }, [state]);

  const visible = state !== "idle";

  return (
    <div
      aria-hidden
      className="pointer-events-none fixed inset-x-0 top-0 z-[60] h-0.5"
    >
      <div
        className={cn(
          "h-full origin-left bg-accent",
          // A soft bloom off the leading edge; cheap, and it reads as light
          // rather than as a coloured rectangle.
          "shadow-[0_0_8px_0_rgb(var(--accent)/0.6)]",
          visible ? "opacity-100" : "opacity-0",
          state === "running" && "animate-progress-creep",
          state === "done" && "scale-x-100 transition-transform duration-200 ease-out",
          state === "idle" && "scale-x-0",
          "transition-opacity duration-200"
        )}
      />
    </div>
  );
}
