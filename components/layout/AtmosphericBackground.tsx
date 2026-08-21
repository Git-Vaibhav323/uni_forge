/**
 * The depth behind the glass.
 *
 * Every `.glass`/`.glass-panel` surface in the app is translucent — without
 * something to see *through* it, translucency is invisible and the whole
 * system degrades to plain bordered cards. This is that something: two large,
 * heavily blurred radial-gradient blobs (orange, muted green — the app's own
 * accent and verified colours, not an unrelated palette) fixed behind
 * everything, drifting a few percent over 20+ seconds.
 *
 * Deliberately not GSAP: a background this restrained is cheaper and just as
 * smooth as a compositor-only CSS animation, and the brief specifically warns
 * against animated backgrounds being expensive. `prefers-reduced-motion`
 * freezes it for free via the global rule in globals.css (it zeroes every
 * animation-duration on the page, this included).
 *
 * `-z-10` + `fixed` + `pointer-events-none` so it never intercepts clicks or
 * scrolls with the page — it sits behind `body`'s transparent background,
 * which is what lets it show through every glass surface above it.
 */
export function AtmosphericBackground() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div
        className="absolute -left-[10%] -top-[15%] h-[50vh] w-[50vh] rounded-full opacity-[0.16] blur-[100px] animate-drift-a dark:opacity-[0.12]"
        style={{
          background:
            "radial-gradient(circle, rgb(var(--glow-accent)) 0%, transparent 70%)",
        }}
      />
      <div
        className="absolute -right-[8%] top-[35%] h-[45vh] w-[45vh] rounded-full opacity-[0.14] blur-[110px] animate-drift-b dark:opacity-[0.1]"
        style={{
          background:
            "radial-gradient(circle, rgb(var(--glow-verified)) 0%, transparent 70%)",
        }}
      />
      <div
        className="absolute bottom-[-20%] left-[20%] h-[55vh] w-[55vh] rounded-full opacity-[0.08] blur-[120px] animate-drift-a dark:opacity-[0.06]"
        style={{
          background:
            "radial-gradient(circle, rgb(var(--glow-accent)) 0%, transparent 70%)",
          animationDuration: "30s",
          animationDirection: "reverse",
        }}
      />
    </div>
  );
}
