"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChevronsLeft,
  LayoutGrid,
  Plug,
  Plus,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { apiMode } from "@/lib/api";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { UserMenu } from "@/components/auth/UserMenu";

interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  exact?: boolean;
}

const WORKSPACE: NavItem[] = [
  { href: "/", label: "Jobs", icon: LayoutGrid, exact: true },
  { href: "/projects/new", label: "Start new job", icon: Plus },
];

/**
 * Primary navigation — a floating glass rail rather than a flush, edge-to-edge
 * aside. The elevated `.glass-panel` tier (deepest blur, biggest shadow) is
 * reserved for this and other overlays because it's the most "above
 * everything" surface in the app.
 *
 * The active item is marked by an accent rail plus a translucent orange-glass
 * fill behind it, replacing the old flat `bg-accent-soft` rectangle — same
 * "position indicator, not a button" metaphor, now built from the glass
 * system. Collapsing/animation behaviour is unchanged from before.
 */
export function Sidebar({
  collapsed = false,
  onToggleCollapsed,
  onNavigate,
  inDrawer = false,
}: {
  collapsed?: boolean;
  onToggleCollapsed?: () => void;
  /** Called after any nav click — the mobile drawer uses it to close. */
  onNavigate?: () => void;
  inDrawer?: boolean;
}) {
  const pathname = usePathname() ?? "";

  return (
    <aside
      className={cn(
        "glass-panel flex h-[calc(100vh-1.5rem)] shrink-0 flex-col rounded-lg",
        "transition-[width] duration-panel ease-forge",
        collapsed ? "w-[3.75rem]" : "w-[14.5rem]",
        inDrawer ? "h-full w-[15rem] rounded-none" : "m-3"
      )}
    >
      <div
        className={cn(
          "flex items-start justify-between gap-2 border-b border-[var(--glass-border-soft)] px-3 py-4",
          collapsed && "px-2"
        )}
      >
        <Link
          href="/"
          onClick={onNavigate}
          className="min-w-0 rounded outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <span className="flex items-center gap-2">
            <ForgeMark />
            <span
              className={cn(
                "min-w-0 transition-opacity duration-micro",
                collapsed && !inDrawer && "hidden opacity-0"
              )}
            >
              <span className="block font-mono text-[11px] font-semibold tracking-[0.18em] text-ink">
                FORGEDATA
              </span>
              <span className="mt-0.5 block text-[11px] leading-snug text-muted">
                Evidence intelligence
              </span>
            </span>
          </span>
        </Link>

        {onToggleCollapsed && !inDrawer && (
          <button
            type="button"
            onClick={onToggleCollapsed}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={cn(
              "shrink-0 rounded-lg p-1 text-faint transition-colors duration-micro",
              "hover:bg-[var(--glass-bg-2)] hover:text-ink",
              collapsed && "mx-auto"
            )}
          >
            <ChevronsLeft
              size={14}
              className={cn(
                "transition-transform duration-panel ease-forge",
                collapsed && "rotate-180"
              )}
            />
          </button>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-3" aria-label="Workspace">
        {!collapsed && (
          <p className="label-caps px-2 pb-1.5 text-faint">Workspace</p>
        )}
        <ul className="space-y-0.5">
          {WORKSPACE.map((item) => (
            <li key={item.href}>
              <NavLink
                item={item}
                active={
                  item.exact
                    ? pathname === item.href
                    : pathname.startsWith(item.href)
                }
                collapsed={collapsed && !inDrawer}
                onNavigate={onNavigate}
              />
            </li>
          ))}
        </ul>
      </nav>

      <div className="border-t border-[var(--glass-border-soft)] px-2 py-2.5">
        <NavLink
          item={{ href: "/settings", label: "Connection", icon: Plug }}
          active={pathname.startsWith("/settings")}
          collapsed={collapsed && !inDrawer}
          onNavigate={onNavigate}
          hint={apiMode === "mock" ? "Mock" : "Live"}
        />
        <div
          className={cn(
            "mt-1 flex items-center",
            collapsed && !inDrawer ? "justify-center" : "px-1"
          )}
        >
          <ThemeToggle showLabel={!collapsed || inDrawer} />
        </div>
        <div className="mt-1.5 border-t border-[var(--glass-border-soft)] pt-1.5">
          <UserMenu collapsed={collapsed && !inDrawer} />
        </div>
      </div>
    </aside>
  );
}

function NavLink({
  item,
  active,
  collapsed,
  onNavigate,
  hint,
}: {
  item: NavItem;
  active: boolean;
  collapsed: boolean;
  onNavigate?: () => void;
  hint?: string;
}) {
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      prefetch
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      // `title` is the tooltip when collapsed; the label is still in the DOM
      // for screen readers either way.
      title={collapsed ? item.label : undefined}
      className={cn(
        "group relative flex items-center gap-2.5 rounded-md px-2 py-1.5 text-[13px]",
        "transition-colors duration-micro",
        collapsed && "justify-center px-0",
        active
          ? "border border-accent/25 bg-accent-soft font-medium text-ink"
          : "border border-transparent text-muted hover:bg-hover hover:text-ink"
      )}
    >
      {/* The accent rail. Scales from the centre so activation reads as the
          indicator arriving rather than the whole row repainting. */}
      <span
        aria-hidden
        className={cn(
          "absolute left-0 top-1/2 h-4 w-0.5 -translate-y-1/2 rounded-r bg-accent",
          "origin-center transition-transform duration-panel ease-forge",
          active ? "scale-y-100" : "scale-y-0"
        )}
      />
      <Icon
        size={15}
        strokeWidth={active ? 2.1 : 1.8}
        className={cn("shrink-0", active ? "text-accent" : "")}
      />
      {!collapsed && <span className="min-w-0 flex-1 truncate">{item.label}</span>}
      {!collapsed && hint && (
        <span className="shrink-0 font-mono text-[10px] uppercase tracking-wider text-faint">
          {hint}
        </span>
      )}
    </Link>
  );
}

/** A struck anvil face — two bars and a spark. Drawn, not an emoji. */
function ForgeMark() {
  return (
    <span
      aria-hidden
      className="grid h-6 w-6 shrink-0 place-items-center rounded-md bg-ink text-paper"
    >
      <svg width="13" height="13" viewBox="0 0 16 16" fill="none">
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
