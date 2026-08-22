"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { LogIn, LogOut } from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { cn } from "@/lib/utils";

/**
 * Signed-in identity + sign-out, in the sidebar's bottom section.
 *
 * Sits in the same footer as the Connection status and theme toggle
 * (`Sidebar.tsx`) — the sidebar already treats that area as "who/what this
 * session is", and account identity belongs there rather than a second menu.
 */
export function UserMenu({
  collapsed = false,
}: {
  /** Matches Sidebar's own `collapsed && !inDrawer` rule. */
  collapsed?: boolean;
}) {
  const { user, loading, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const pathname = usePathname() ?? "/";

  const close = useCallback(() => setOpen(false), []);

  useEffect(() => {
    if (!open) return;
    function onClick(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) close();
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") close();
    }
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open, close]);

  if (loading) {
    return (
      <div className={cn("flex items-center gap-2 px-1 py-1", collapsed && "justify-center")}>
        <span className="h-6 w-6 shrink-0 animate-pulse rounded-full bg-line" />
        {!collapsed && <span className="h-3 w-20 animate-pulse rounded bg-line" />}
      </div>
    );
  }

  // Signed out: the sidebar's only route back into `/auth/login` — without
  // this the app had a sign-out control but no way to reach sign-in short of
  // typing the URL, once middleware/AuthProvider are actually configured.
  if (!user) {
    return (
      <Link
        href={`/auth/login?next=${encodeURIComponent(pathname)}`}
        title={collapsed ? "Sign in" : undefined}
        className={cn(
          "flex items-center gap-2 rounded-md px-1 py-1 text-[12px] font-medium text-muted",
          "transition-colors duration-micro hover:bg-hover hover:text-ink",
          collapsed && "justify-center px-0"
        )}
      >
        <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-line text-faint">
          <LogIn size={13} />
        </span>
        {!collapsed && <span>Sign in</span>}
      </Link>
    );
  }

  const name = displayName(user);
  const initial = name.charAt(0).toUpperCase();
  const avatarUrl = user.user_metadata?.avatar_url as string | undefined;

  async function handleSignOut() {
    setSigningOut(true);
    try {
      await signOut();
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <div ref={rootRef} className="relative">
      {open && (
        <div
          role="menu"
          className="glass-panel absolute bottom-full left-0 mb-1.5 w-52 rounded-md p-1"
        >
          <div className="border-b border-[var(--glass-border-soft)] px-2.5 py-2">
            <p className="truncate text-[12px] font-medium text-ink">{name}</p>
            {user.email && (
              <p className="truncate text-[11px] text-muted">{user.email}</p>
            )}
          </div>
          <button
            type="button"
            role="menuitem"
            disabled={signingOut}
            onClick={handleSignOut}
            className="mt-1 flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-[12px] text-ink transition-colors duration-micro hover:bg-hover disabled:text-faint"
          >
            <LogOut size={13} />
            {signingOut ? "Signing out…" : "Sign out"}
          </button>
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="menu"
        aria-expanded={open}
        title={collapsed ? name : undefined}
        className={cn(
          "flex w-full items-center gap-2 rounded-md px-1 py-1 text-left",
          "transition-colors duration-micro hover:bg-hover",
          collapsed && "justify-center px-0"
        )}
      >
        {avatarUrl ? (
          // Google avatar URLs are arbitrary remote hosts; next/image would need every one allow-listed.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={avatarUrl}
            alt=""
            className="h-6 w-6 shrink-0 rounded-full object-cover"
            referrerPolicy="no-referrer"
          />
        ) : (
          <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-accent-soft text-[11px] font-medium text-accent">
            {initial}
          </span>
        )}
        {!collapsed && (
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[12px] font-medium text-ink">
              {name}
            </span>
          </span>
        )}
      </button>
    </div>
  );
}

function displayName(user: { user_metadata?: Record<string, unknown>; email?: string }): string {
  const meta = user.user_metadata ?? {};
  const fullName = (meta.full_name as string) || (meta.name as string);
  if (fullName) return fullName;
  if (user.email) return user.email;
  return "Signed in";
}
