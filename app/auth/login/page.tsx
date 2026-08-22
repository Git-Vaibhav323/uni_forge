"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { AlertTriangle, Loader2 } from "lucide-react";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";

/**
 * The one way into ForgeData when there is no session.
 *
 * Reached directly, or bounced here by `middleware.ts` with `?next=` set to
 * wherever the user was actually headed — `signInWithGoogle` below reads that
 * straight through to the callback route so a deep link to a job survives
 * the round trip through Google.
 */
export default function LoginPage() {
  const searchParams = useSearchParams();
  const errorParam = searchParams.get("error");
  const next = searchParams.get("next") || "/";

  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | undefined>(
    errorParam ? readableAuthError(errorParam) : undefined
  );
  const [misconfigured, setMisconfigured] = useState(false);

  async function signInWithGoogle() {
    setError(undefined);
    setPending(true);
    try {
      const supabase = createClient();
      const { error: signInError } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(next)}`,
        },
      });
      if (signInError) {
        setError(signInError.message);
        setPending(false);
      }
      // On success the browser navigates to Google — nothing left to do here.
    } catch {
      setMisconfigured(true);
      setPending(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-paper px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex flex-col items-center gap-3 text-center">
          <ForgeMark />
          <div>
            <p className="font-mono text-[12px] font-semibold tracking-[0.18em] text-ink">
              FORGEDATA
            </p>
            <p className="mt-0.5 text-[12px] text-muted">
              Evidence-grounded product intelligence
            </p>
          </div>
        </div>

        <div className="glass-panel rounded-xl px-6 py-7">
          <h1 className="text-center text-[16px] font-semibold text-ink">
            Sign in to continue
          </h1>
          <p className="mt-1.5 text-center text-[13px] leading-relaxed text-muted">
            Every job on this desk is sourced and citation-backed. Sign in to
            open one.
          </p>

          {misconfigured && (
            <div className="mt-5 flex items-start gap-2.5 rounded-md border border-conflict/30 bg-conflict-soft px-3 py-2.5 text-left">
              <AlertTriangle size={14} className="mt-0.5 shrink-0 text-conflict" />
              <p className="text-[12px] leading-relaxed text-ink">
                Sign-in is not configured on this deployment. Set{" "}
                <code className="font-mono">NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
                <code className="font-mono">NEXT_PUBLIC_SUPABASE_ANON_KEY</code> — see{" "}
                <code className="font-mono">.env.example</code>.
              </p>
            </div>
          )}

          {error && !misconfigured && (
            <div className="mt-5 flex items-start gap-2.5 rounded-md border border-conflict/30 bg-conflict-soft px-3 py-2.5 text-left">
              <AlertTriangle size={14} className="mt-0.5 shrink-0 text-conflict" />
              <p className="text-[12px] leading-relaxed text-ink">{error}</p>
            </div>
          )}

          <Button
            variant="primary"
            className="mt-6 w-full justify-center"
            disabled={pending || misconfigured}
            onClick={signInWithGoogle}
          >
            {pending ? (
              <>
                <Loader2 size={15} className="animate-spin" /> Redirecting to Google…
              </>
            ) : (
              <>
                <GoogleMark /> Sign in with Google
              </>
            )}
          </Button>

          <p className="mt-4 text-center text-[11px] leading-relaxed text-faint">
            By continuing you agree to sign in with your Google account via
            Supabase Auth. ForgeData never sees your Google password.
          </p>
        </div>
      </div>
    </div>
  );
}

/** Known failure reasons the OAuth callback route can redirect back with. */
function readableAuthError(code: string): string {
  switch (code) {
    case "callback_failed":
      return "The sign-in link could not be completed. Try again.";
    case "access_denied":
      return "Sign-in was cancelled.";
    default:
      return "Something went wrong while signing in. Try again.";
  }
}

/** Same struck-anvil mark as the sidebar, drawn rather than imported as an asset. */
function ForgeMark() {
  return (
    <span
      aria-hidden
      className="grid h-10 w-10 shrink-0 place-items-center rounded-md bg-ink text-paper"
    >
      <svg width="20" height="20" viewBox="0 0 16 16" fill="none">
        <path
          d="M2 5.5h9.5M2 10.5h7"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="square"
        />
        <path
          d="M12.5 8.5 14.5 3l-4 3.2"
          stroke="rgb(var(--accent))"
          strokeWidth="1.7"
          strokeLinecap="square"
          strokeLinejoin="miter"
        />
      </svg>
    </span>
  );
}

function GoogleMark() {
  return (
    <svg width="15" height="15" viewBox="0 0 18 18" aria-hidden>
      <path
        fill="#4285F4"
        d="M17.64 9.2c0-.64-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.9c1.7-1.57 2.7-3.87 2.7-6.62Z"
      />
      <path
        fill="#34A853"
        d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.9-2.26c-.81.54-1.85.86-3.06.86-2.35 0-4.34-1.59-5.05-3.72H.95v2.33A9 9 0 0 0 9 18Z"
      />
      <path
        fill="#FBBC05"
        d="M3.95 10.7A5.4 5.4 0 0 1 3.67 9c0-.59.1-1.16.28-1.7V4.97H.95A9 9 0 0 0 0 9c0 1.45.35 2.83.95 4.03l3-2.33Z"
      />
      <path
        fill="#EA4335"
        d="M9 3.58c1.32 0 2.51.46 3.44 1.35l2.58-2.58C13.46.89 11.43 0 9 0A9 9 0 0 0 .95 4.97l3 2.33C4.66 5.17 6.65 3.58 9 3.58Z"
      />
    </svg>
  );
}
