import gsap from "gsap";

/**
 * One reduced-motion check, reused by every GSAP call site instead of each
 * component re-reading `matchMedia`. Mirrors the blanket CSS rule in
 * globals.css (`@media (prefers-reduced-motion: reduce)`) so the two
 * animation systems in this app — CSS and GSAP — agree on when to stop.
 */
export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * The app's one entrance animation: fade + rise + a hair of scale, quick out
 * and soft landing (same feel as the `ease-forge` Tailwind timing function).
 * Used for job-card grids and dashboard sections alike so "things arriving"
 * reads the same everywhere.
 *
 * Reduced motion snaps straight to the end state instead of animating —
 * `gsap.set`, not a zero-duration tween, so there is no frame of the
 * un-animated (invisible/offset) starting state.
 */
export function gsapReveal(
  targets: gsap.TweenTarget,
  opts: { stagger?: number; delay?: number; y?: number } = {}
) {
  const { stagger = 0.045, delay = 0, y = 10 } = opts;
  if (prefersReducedMotion()) {
    gsap.set(targets, { opacity: 1, y: 0, scale: 1 });
    return;
  }
  gsap.fromTo(
    targets,
    { opacity: 0, y, scale: 0.98 },
    {
      opacity: 1,
      y: 0,
      scale: 1,
      duration: 0.5,
      delay,
      stagger,
      ease: "power2.out",
      clearProps: "transform",
    }
  );
}

/**
 * Animates a numeric display from `from` to `to`, writing through `onUpdate`
 * so the caller decides formatting (percent sign, rounding). Used for job
 * card completion percentages and dashboard stat counts.
 */
export function countUp(
  onUpdate: (value: number) => void,
  opts: { from?: number; to: number; duration?: number; delay?: number }
) {
  const { from = 0, to, duration = 0.8, delay = 0 } = opts;
  if (prefersReducedMotion()) {
    onUpdate(to);
    return { kill: () => {} };
  }
  const proxy = { value: from };
  const tween = gsap.to(proxy, {
    value: to,
    duration,
    delay,
    ease: "power2.out",
    onUpdate: () => onUpdate(Math.round(proxy.value)),
  });
  return { kill: () => tween.kill() };
}

/**
 * Animates a progress track's fill from 0 to `percent` (0–100), driving
 * `scaleX` on the element rather than `width` so it composites — same choice
 * `JobCard`'s bar already made before this helper existed.
 */
export function animateProgressFill(
  el: Element | null,
  percent: number,
  opts: { duration?: number; delay?: number } = {}
) {
  if (!el) return;
  const target = Math.max(0, Math.min(100, percent)) / 100;
  if (prefersReducedMotion()) {
    gsap.set(el, { scaleX: target });
    return;
  }
  gsap.fromTo(
    el,
    { scaleX: 0 },
    {
      scaleX: target,
      duration: opts.duration ?? 0.9,
      delay: opts.delay ?? 0,
      ease: "power2.out",
    }
  );
}

export { gsap };
