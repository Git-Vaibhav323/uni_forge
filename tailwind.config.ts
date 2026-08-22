import type { Config } from "tailwindcss";

/** `rgb(var(--x) / <alpha>)` keeps `/40` opacity modifiers working on tokens. */
const token = (name: string) => `rgb(var(--${name}) / <alpha-value>)`;

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  // Class-based, not media-based: the theme is a user choice with a System
  // option, and the provider resolves which class to put on <html>.
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        // Canonical semantic tokens — prefer these in new code.
        bg: token("bg"),
        "surface-elevated": token("surface-elevated"),
        primary: token("text-primary"),
        secondary: token("text-secondary"),
        border: {
          DEFAULT: token("border"),
          strong: token("border-strong"),
        },
        success: {
          DEFAULT: token("success"),
          soft: token("success-soft"),
        },
        warning: {
          DEFAULT: token("warning"),
          soft: token("warning-soft"),
        },
        danger: {
          DEFAULT: token("danger"),
          soft: token("danger-soft"),
        },

        // Legacy names — unchanged call sites, repointed at the palette above.
        paper: token("paper"),
        panel: token("panel"),
        surface: {
          DEFAULT: token("panel"),
          soft: token("surface-soft"),
          raised: token("surface-raised"),
        },
        hover: token("hover"),
        ink: token("ink"),
        muted: token("muted"),
        faint: token("faint"),
        line: token("line"),
        "line-strong": token("line-strong"),
        accent: {
          DEFAULT: token("accent"),
          hover: token("accent-hover"),
          soft: token("accent-soft"),
          contrast: token("accent-contrast"),
        },
        verified: {
          DEFAULT: token("verified"),
          soft: token("verified-soft"),
        },
        review: {
          DEFAULT: token("review"),
          soft: token("review-soft"),
        },
        conflict: {
          DEFAULT: token("conflict"),
          soft: token("conflict-soft"),
        },
        missing: {
          DEFAULT: token("missing"),
          soft: token("missing-soft"),
        },
        skeleton: {
          DEFAULT: token("skeleton-base"),
          sweep: token("skeleton-sweep"),
        },
        glow: {
          accent: token("glow-accent"),
          verified: token("glow-verified"),
          review: token("glow-review"),
          conflict: token("glow-conflict"),
        },
        // Documentary palette — Jobs dashboard only. See the comment block at
        // the top of the :root token definitions in globals.css for the plan.
        doc: {
          ink: token("doc-ink"),
          paper: token("doc-paper"),
          surface: token("doc-surface"),
          teal: token("doc-teal"),
          ochre: token("doc-ochre"),
          moss: token("doc-moss"),
          brick: token("doc-brick"),
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
        serif: ["var(--font-serif)", "Georgia", "serif"],
      },
      borderRadius: {
        none: "0px",
        sm: "2px",
        DEFAULT: "3px",
        md: "4px",
        lg: "6px",
        // Glass-bearing surfaces (cards, panels, buttons, inputs) read as flat
        // glass at the old sharp radii — these are reserved for those.
        xl: "12px",
        "2xl": "16px",
      },
      boxShadow: {
        panel: "none",
        raised: "var(--shadow-raised)",
        overlay: "var(--shadow-overlay)",
        // Aliases kept for existing call sites; all four now resolve to the
        // same two restrained shadow tokens — no separate "glass" elevation.
        glass: "var(--shadow-raised)",
        "glass-lg": "var(--shadow-overlay)",
        doc: "var(--doc-shadow)",
        "doc-lift": "var(--doc-shadow-lift)",
      },
      transitionDuration: {
        // 150ms micro-interaction, 220ms panel. Slower reads as lag.
        micro: "150ms",
        panel: "220ms",
      },
      transitionTimingFunction: {
        // One curve for the whole product: quick out of the gate, soft landing.
        forge: "cubic-bezier(0.2, 0, 0.1, 1)",
      },
      keyframes: {
        "fade-rise": {
          from: { opacity: "0", transform: "translateY(6px)" },
          to: { opacity: "1", transform: "none" },
        },
        "toast-in": {
          from: { opacity: "0", transform: "translateY(8px) scale(0.98)" },
          to: { opacity: "1", transform: "none" },
        },
        "slide-in-right": {
          from: { transform: "translateX(100%)" },
          to: { transform: "none" },
        },
        "slide-in-left": {
          from: { transform: "translateX(-100%)" },
          to: { transform: "none" },
        },
        "fade-in": {
          from: { opacity: "0" },
          to: { opacity: "1" },
        },
        "scale-in": {
          from: { opacity: "0", transform: "scale(0.97)" },
          to: { opacity: "1", transform: "none" },
        },
        // Skeleton sweep: the overlay is full-width, so one width of travel
        // carries it across.
        shimmer: {
          "100%": { transform: "translateX(100%)" },
        },
        // Indeterminate bar: the band is a third of the track, so it has to
        // travel the track's width plus its own to clear both ends.
        "indeterminate-bar": {
          "0%": { transform: "translateX(-100%)" },
          "100%": { transform: "translateX(400%)" },
        },
        // The top navigation bar: creeps forward while the route resolves,
        // never reaching 100% until the navigation actually completes, so it
        // never claims progress it does not have.
        "progress-creep": {
          "0%": { transform: "scaleX(0)" },
          "40%": { transform: "scaleX(0.45)" },
          "80%": { transform: "scaleX(0.72)" },
          "100%": { transform: "scaleX(0.86)" },
        },
        "check-draw": {
          from: { strokeDashoffset: "16" },
          to: { strokeDashoffset: "0" },
        },
        // The LIVE indicator's pulse — a quiet breathing opacity, not a glow.
        "pulse-soft": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.45" },
        },
      },
      animation: {
        "pulse-soft": "pulse-soft 2.4s ease-in-out infinite",
        "fade-rise": "fade-rise 220ms cubic-bezier(0.2, 0, 0.1, 1) both",
        "toast-in": "toast-in 180ms cubic-bezier(0.2, 0, 0.1, 1) both",
        "slide-in-right": "slide-in-right 220ms cubic-bezier(0.2, 0, 0.1, 1) both",
        "slide-in-left": "slide-in-left 220ms cubic-bezier(0.2, 0, 0.1, 1) both",
        "fade-in": "fade-in 160ms ease-out both",
        "scale-in": "scale-in 180ms cubic-bezier(0.2, 0, 0.1, 1) both",
        shimmer: "shimmer 1.4s infinite",
        "indeterminate-bar": "indeterminate-bar 1.5s ease-in-out infinite",
        "progress-creep": "progress-creep 8s cubic-bezier(0.1, 0.6, 0.2, 1) forwards",
        "check-draw": "check-draw 260ms cubic-bezier(0.2, 0, 0.1, 1) both",
      },
    },
  },
  plugins: [],
};
export default config;
