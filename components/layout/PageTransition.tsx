"use client";

import { usePathname } from "next/navigation";

/**
 * A short fade-and-rise on every route change.
 *
 * Keyed on the pathname, so React remounts the subtree and CSS replays the
 * entry animation — no animation library, no exit animation, and nothing
 * blocking the new page from painting. An exit transition would make
 * navigation genuinely slower, which is the opposite of the point.
 *
 * 220ms, transform + opacity only, so it stays on the compositor. Reduced
 * motion collapses it to nothing via the global rule in `globals.css`.
 */
export function PageTransition({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <div key={pathname} className="animate-fade-rise">
      {children}
    </div>
  );
}
