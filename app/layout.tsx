import type { Metadata } from "next";
import { Suspense } from "react";
import "./globals.css";
import { AppShell } from "@/components/layout/AppShell";
import { AuthProvider } from "@/components/auth/AuthProvider";
import { GlobalProgressBar } from "@/components/layout/GlobalProgressBar";
import { PageTransition } from "@/components/layout/PageTransition";
import { ThemeProvider, THEME_INIT_SCRIPT } from "@/components/theme/ThemeProvider";
import { ToastProvider } from "@/components/ui/Toast";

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
    <html lang="en" suppressHydrationWarning>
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
