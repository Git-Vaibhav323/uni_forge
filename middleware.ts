import { createServerClient, type CookieOptions } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

/**
 * Route protection.
 *
 * Runs on every request before a page renders. `supabase.auth.getUser()` both
 * reads the session cookie *and* refreshes it if the access token is close to
 * expiring — skipping that refresh is the single most common way a Supabase +
 * Next.js app ends up silently logged out mid-session, so it happens here
 * even on requests that turn out not to need a redirect.
 *
 * Public: `/auth/*` (the login page and the OAuth callback) and Next's own
 * internals/static assets. Everything else — the jobs hub, every job route,
 * settings — requires a session.
 */
const PUBLIC_PREFIXES = ["/auth"];

function isPublicPath(pathname: string): boolean {
  return PUBLIC_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

export async function middleware(request: NextRequest) {
  const response = NextResponse.next({ request: { headers: request.headers } });

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  // Auth isn't configured yet — let the app run rather than 500 on every
  // request. `AuthProvider` and the login page both handle this state too;
  // see docs/authentication for what happens without these two variables.
  if (!url || !anonKey) {
    return response;
  }

  const supabase = createServerClient(url, anonKey, {
    cookies: {
      get(name: string) {
        return request.cookies.get(name)?.value;
      },
      set(name: string, value: string, options: CookieOptions) {
        response.cookies.set({ name, value, ...options });
      },
      remove(name: string, options: CookieOptions) {
        response.cookies.set({ name, value: "", ...options });
      },
    },
  });

  const {
    data: { user },
  } = await supabase.auth.getUser();

  const { pathname, search } = request.nextUrl;
  const isPublic = isPublicPath(pathname);

  if (!user && !isPublic) {
    const redirectUrl = new URL("/auth/login", request.url);
    redirectUrl.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(redirectUrl);
  }

  if (user && pathname === "/auth/login") {
    return NextResponse.redirect(new URL("/", request.url));
  }

  return response;
}

export const config = {
  matcher: [
    /*
     * Every request except Next's own static/image pipeline and common
     * static file extensions — a favicon or a CSS chunk does not need a
     * session check, and running one adds a Supabase round trip to it.
     */
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
