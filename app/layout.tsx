import type { Metadata } from "next";
import { DM_Serif_Display, IBM_Plex_Mono, Inter } from "next/font/google";
import { Suspense } from "react";
import "./globals.css";
import { AppShell } from "@/components/layout/AppShell";
import { AuthProvider } from "@/components/auth/AuthProvider";
import { GlobalProgressBar } from "@/components/layout/GlobalProgressBar";
import { PageTransition } from "@/components/layout/PageTransition";
import { ThemeProvider, THEME_INIT_SCRIPT } from "@/components/theme/ThemeProvider";
import { ToastProvider } from "@/components/ui/Toast";

// Self-hosted via next/font (no runtime request to Google, no layout shift).
// Each exposes its own CSS variable, composed into --font-sans/--font-serif/
// --font-mono in globals.css — so this is the only place the three typefaces
// are named, same as the token-composition pattern the colour system uses.
const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});
const dmSerifDisplay = DM_Serif_Display({
  subsets: ["latin"],
  weight: "400", // the only weight Google ships for this face
  variable: "--font-dm-serif",
  display: "swap",
});
const ibmPlexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-plex-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "ForgeData — Evidence intelligence",
  description:
    "Turn fragmented technical sources into a validated, evidence-backed product record.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${inter.variable} ${dmSerifDisplay.variable} ${ibmPlexMono.variable}`}
    >
      <head>
        {/* Blocking on purpose: this has to beat the first paint, or dark-mode
            users get a white flash on every load. */}
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body>
        <ThemeProvider>
          <AuthProvider>
            <ToastProvider>
              {/* useSearchParams inside the bar opts the tree into CSR without
                  a boundary; this keeps the rest of the app statically rendered. */}
              <Suspense fallback={null}>
                <GlobalProgressBar />
              </Suspense>
              <AppShell>
                <PageTransition>{children}</PageTransition>
              </AppShell>
            </ToastProvider>
          </AuthProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
