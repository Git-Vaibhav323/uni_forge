"use client";

import { createBrowserClient } from "@supabase/ssr";

/**
 * The browser-side Supabase client — Auth only.
 *
 * ForgeData's own data (jobs, questions, evidence, reviews, outputs) lives in
 * its own Postgres, reached through the FastAPI gateway, not through
 * Supabase's REST API — so this client is never used to read or write app
 * data, only to run the OAuth flow and hold the session. That is also why the
 * anon key is safe to ship to the browser: it cannot reach anything but
 * Supabase Auth from here.
 *
 * A new client per call is intentional — `@supabase/ssr` reads/writes the
 * session through cookies, so there is no long-lived singleton to manage; the
 * cost of constructing one is negligible next to a network request.
 */
export function createClient() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!url || !anonKey) {
    throw new Error(
      "NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY must be set — see .env.example."
    );
  }

  return createBrowserClient(url, anonKey);
}
