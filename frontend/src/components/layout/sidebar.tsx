"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Atom,
  BookOpenCheck,
  ChevronLeft,
  ChevronRight,
  Cpu,
  FileText,
  FlaskConical,
  LayoutDashboard,
  Lightbulb,
  Network,
  PlusCircle,
  Settings,
  TestTubes,
  X,
} from "lucide-react";
import { env } from "@/config/env";
import { SIDEBAR_NAV_ITEMS, type NavItem } from "@/config/navigation";
import { useAuthStore } from "@/stores/auth-store";
import { useUiStore } from "@/stores/ui-store";
import { cn } from "@/utils/cn";
import { Badge } from "@/components/ui/badge";

const ICON_MAP: Record<NavItem["icon"], React.ComponentType<{ className?: string }>> = {
  LayoutDashboard,
  FlaskConical,
  PlusCircle,
  Cpu,
  FileText,
  Network,
  Lightbulb,
  TestTubes,
  BookOpenCheck,
  Settings,
};

export function Sidebar() {
  const pathname = usePathname();
  const collapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggleCollapsed = useUiStore((s) => s.toggleSidebarCollapsed);
  const mobileOpen = useUiStore((s) => s.mobileNavOpen);
  const setMobileOpen = useUiStore((s) => s.setMobileNavOpen);
  const user = useAuthStore((s) => s.session?.user);

  const isActiveRoute = (href: string) => {
    if (href === "/research") {
      return pathname === "/research" || (pathname.startsWith("/research/") && pathname !== "/research/new");
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const navContent = (isMobile: boolean) => (
    <div className="flex h-full flex-col justify-between">
      <div>
        {/* Brand Header */}
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4 dark:border-slate-800">
          <Link
            href="/overview"
            onClick={() => isMobile && setMobileOpen(false)}
            className="flex items-center gap-2.5 overflow-hidden"
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-sky-600 text-white dark:bg-sky-500 dark:text-slate-950">
              <Atom className="h-4 w-4" />
            </div>
            {(!collapsed || isMobile) && (
              <div className="min-w-0">
                <p className="truncate text-sm font-bold tracking-wider text-slate-900 dark:text-slate-100">
                  GENESIS
                </p>
                <p className="truncate text-[10px] font-medium uppercase tracking-widest text-slate-500 dark:text-slate-400">
                  Discovery Engine
                </p>
              </div>
            )}
          </Link>

          {isMobile ? (
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <X className="h-5 w-5" />
            </button>
          ) : (
            <button
              type="button"
              onClick={toggleCollapsed}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="hidden rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:inline-flex dark:text-slate-400 dark:hover:bg-slate-800"
            >
              {collapsed ? (
                <ChevronRight className="h-4 w-4" />
              ) : (
                <ChevronLeft className="h-4 w-4" />
              )}
            </button>
          )}
        </div>

        {/* Mock Mode Banner */}
        {env.enableMockMode && (!collapsed || isMobile) && (
          <div className="mx-3 mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-[11px] font-medium text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-300">
            DEV MOCK MODE ACTIVE
          </div>
        )}

        {/* Navigation Links */}
        <nav aria-label="Primary Navigation" className="mt-3 space-y-1 px-2.5">
          {SIDEBAR_NAV_ITEMS.map((item) => {
            const Icon = ICON_MAP[item.icon];
            const active = isActiveRoute(item.href);

            return (
              <Link
                key={item.id}
                href={item.href}
                onClick={() => isMobile && setMobileOpen(false)}
                title={collapsed && !isMobile ? item.label : undefined}
                className={cn(
                  "group flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-sky-50 text-sky-700 dark:bg-sky-950/60 dark:text-sky-300"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100"
                )}
              >
                <span className="flex min-w-0 items-center gap-3">
                  <Icon
                    className={cn(
                      "h-4 w-4 shrink-0",
                      active
                        ? "text-sky-600 dark:text-sky-400"
                        : "text-slate-400 group-hover:text-slate-600 dark:group-hover:text-slate-300"
                    )}
                  />
                  {(!collapsed || isMobile) && (
                    <span className="truncate">{item.label}</span>
                  )}
                </span>
                {item.badge && (!collapsed || isMobile) && (
                  <Badge variant="default" className="ml-2 px-1.5 py-0 text-[10px]">
                    {item.badge}
                  </Badge>
                )}
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Bottom User Profile */}
      <div className="border-t border-slate-200 p-3 dark:border-slate-800">
        <Link
          href="/settings"
          onClick={() => isMobile && setMobileOpen(false)}
          className="flex items-center gap-3 rounded-lg p-2 transition-colors hover:bg-slate-100 dark:hover:bg-slate-800/70"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-800 text-xs font-semibold text-white dark:bg-sky-500/20 dark:text-sky-300">
            {user?.avatarInitials ?? "GR"}
          </div>
          {(!collapsed || isMobile) && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                {user?.fullName ?? "Researcher"}
              </p>
              <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                {user?.institution ?? "GENESIS Laboratory"}
              </p>
            </div>
          )}
        </Link>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Persistent Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-slate-200 bg-white transition-all duration-200 lg:block dark:border-slate-800 dark:bg-slate-900/95",
          collapsed ? "w-[72px]" : "w-64"
        )}
      >
        {navContent(false)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-72 border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            {navContent(true)}
          </aside>
        </div>
      )}
    </>
  );
}
