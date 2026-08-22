import { NextResponse, type NextRequest } from "next/server";
import { createClient } from "@/lib/supabase/server";

/**
 * Where Google sends the browser back to after consent.
 *
 * Supabase's OAuth flow hands this route a one-time `code`; exchanging it for
 * a session is what actually signs the user in and sets the session cookie
 * `middleware.ts` reads on every later request. This is the only place in the
 * app that runs `exchangeCodeForSession` — everything downstream just reads
 * the cookie it leaves behind.
 */
export async function GET(request: NextRequest) {
  const { searchParams, origin } = new URL(request.url);
  const code = searchParams.get("code");
  const oauthError = searchParams.get("error");
  const next = safeNextPath(searchParams.get("next"));

  if (oauthError) {
    return NextResponse.redirect(`${origin}/auth/login?error=${oauthError}`);
  }

  if (code) {
    const supabase = createClient();
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) {
      return NextResponse.redirect(`${origin}${next}`);
    }
  }

  return NextResponse.redirect(`${origin}/auth/login?error=callback_failed`);
}

/** Only ever redirect back into this same app — never to an external host. */
function safeNextPath(value: string | null): string {
  if (!value || !value.startsWith("/") || value.startsWith("//")) {
    return "/";
  }
  return value;
}
