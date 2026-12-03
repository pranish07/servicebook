import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  CalendarDays,
  ChevronDown,
  ClipboardList,
  Compass,
  LayoutDashboard,
  LogOut,
  Menu,
  User as UserIcon,
  Users,
  Wrench,
  X,
} from "lucide-react";
import { useState, type ComponentType } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "@/auth/AuthProvider";
import { notificationsApi } from "@/lib/api";
import { cn } from "@/lib/cn";
import { initials } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";
import { useRealtime } from "@/realtime/RealtimeProvider";
import { Logo, LogoMark } from "./logo";
import { Badge } from "./ui/badge";

interface NavItem {
  to: string;
  label: string;
  icon: ComponentType<{ className?: string }>;
  end?: boolean;
  badge?: boolean;
}

const customerNav: NavItem[] = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/services", label: "Browse services", icon: Compass },
  { to: "/bookings", label: "My bookings", icon: CalendarDays },
  { to: "/notifications", label: "Notifications", icon: Bell, badge: true },
  { to: "/profile", label: "Profile", icon: UserIcon },
];

const adminNav: NavItem[] = [
  { to: "/admin", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/admin/bookings", label: "Bookings", icon: ClipboardList },
  { to: "/admin/services", label: "Services", icon: Wrench },
  { to: "/admin/users", label: "Users", icon: Users },
  { to: "/notifications", label: "Notifications", icon: Bell, badge: true },
  { to: "/profile", label: "Profile", icon: UserIcon },
];

function UnreadBadge() {
  const { data } = useQuery({
    queryKey: queryKeys.notifications.unread(),
    queryFn: () => notificationsApi.unreadCount(),
    refetchInterval: 60_000,
  });
  if (!data || data.count === 0) return null;
  return (
    <span
      className="ml-auto min-w-5 rounded-full bg-brand-700 px-1.5 py-0.5 text-center text-[10px] font-bold text-white"
      aria-label={`${data.count} unread notifications`}
    >
      {data.count > 99 ? "99+" : data.count}
    </span>
  );
}

function NavLinks({ role, onNavigate }: { role: "ADMIN" | "CUSTOMER"; onNavigate?: () => void }) {
  const items = role === "ADMIN" ? adminNav : customerNav;
  return (
    <nav aria-label="Main navigation" className="flex flex-1 flex-col gap-1">
      {role === "ADMIN" ? (
        <p className="px-3 pb-1 pt-4 text-[10px] font-semibold uppercase tracking-[0.18em] text-ink-400">
          Administration
        </p>
      ) : null}
      {items.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
              isActive
                ? "bg-brand-800 text-white shadow-sm"
                : "text-ink-600 hover:bg-ink-100 hover:text-ink-950",
            )
          }
        >
          <item.icon className="size-4 shrink-0" aria-hidden="true" />
          <span>{item.label}</span>
          {item.badge ? <UnreadBadge /> : null}
        </NavLink>
      ))}
    </nav>
  );
}

function RealtimeIndicator() {
  const { status } = useRealtime();
  const config = {
    open: { dot: "bg-emerald-500", text: "Live updates on" },
    connecting: { dot: "bg-amber-500", text: "Reconnecting…" },
    closed: { dot: "bg-ink-400", text: "Live updates off" },
  }[status];
  return (
    <p className="flex items-center gap-2 px-3 text-xs text-ink-500" aria-live="polite">
      <span className={cn("size-1.5 rounded-full", config.dot)} aria-hidden="true" />
      {config.text}
    </p>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  if (!user) return null;
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger className="flex w-full items-center gap-3 rounded-xl p-2 text-left transition hover:bg-ink-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-brand-100 text-sm font-bold text-brand-800">
          {initials(user.full_name)}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold text-ink-900">
            {user.full_name}
          </span>
          <span className="block truncate text-xs text-ink-500">{user.email}</span>
        </span>
        <ChevronDown className="size-4 shrink-0 text-ink-400" aria-hidden="true" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={6}
          className="z-50 min-w-56 rounded-xl border border-ink-200 bg-white p-1.5 shadow-lift"
        >
          <div className="px-2.5 py-2">
            <p className="text-sm font-semibold text-ink-900">{user.full_name}</p>
            <p className="mt-0.5 text-xs text-ink-500">{user.email}</p>
            <Badge tone={user.role === "ADMIN" ? "brand" : "neutral"} className="mt-2">
              {user.role === "ADMIN" ? "Administrator" : "Customer"}
            </Badge>
          </div>
          <DropdownMenu.Separator className="my-1 h-px bg-ink-100" />
          <DropdownMenu.Item
            onSelect={() => navigate("/profile")}
            className="flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2 text-sm text-ink-700 outline-none data-[highlighted]:bg-ink-100"
          >
            <UserIcon className="size-4" aria-hidden="true" /> Profile
          </DropdownMenu.Item>
          <DropdownMenu.Item
            onSelect={() => {
              void logout().then(() => navigate("/login"));
            }}
            className="flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2 text-sm text-red-700 outline-none data-[highlighted]:bg-red-50"
          >
            <LogOut className="size-4" aria-hidden="true" /> Sign out
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

function SidebarBody({ onNavigate }: { onNavigate?: () => void }) {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <>
      <div className="flex items-center justify-between px-2 pb-6">
        <Logo />
      </div>
      <NavLinks role={user.role} onNavigate={onNavigate} />
      <div className="mt-4 space-y-3 border-t border-ink-200 pt-4">
        <RealtimeIndicator />
        <UserMenu />
      </div>
    </>
  );
}

export function AppShell() {
  const { user } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  if (!user) return null;

  return (
    <div className="min-h-dvh bg-ink-50">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-brand-800 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to content
      </a>

      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-ink-200 bg-white px-3 py-5 lg:flex">
        <SidebarBody />
      </aside>

      <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-ink-200 bg-white/95 px-4 backdrop-blur lg:hidden">
        <div className="flex items-center gap-2">
          <LogoMark />
          <span className="text-base font-semibold tracking-tight text-ink-950">ServiceBook</span>
        </div>
        <div className="flex items-center gap-1">
          <Link
            to="/notifications"
            className="relative grid size-10 place-items-center rounded-xl text-ink-600 hover:bg-ink-100"
            aria-label="Notifications"
          >
            <Bell className="size-5" aria-hidden="true" />
            <span className="absolute right-2 top-2">
              <UnreadBadge />
            </span>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="grid size-10 place-items-center rounded-xl text-ink-700 hover:bg-ink-100"
            aria-label="Open navigation menu"
          >
            <Menu className="size-5" aria-hidden="true" />
          </button>
        </div>
      </header>

      <DialogPrimitive.Root open={mobileOpen} onOpenChange={setMobileOpen}>
        <DialogPrimitive.Portal>
          <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-ink-950/40 lg:hidden" />
          <DialogPrimitive.Content className="fixed inset-y-0 left-0 z-50 flex w-[min(20rem,85vw)] flex-col border-r border-ink-200 bg-white px-3 py-5 lg:hidden">
            <DialogPrimitive.Title className="sr-only">Navigation</DialogPrimitive.Title>
            <div className="mb-4 flex justify-end">
              <DialogPrimitive.Close
                className="grid size-9 place-items-center rounded-lg text-ink-500 hover:bg-ink-100"
                aria-label="Close navigation menu"
              >
                <X className="size-5" aria-hidden="true" />
              </DialogPrimitive.Close>
            </div>
            <SidebarBody onNavigate={() => setMobileOpen(false)} />
          </DialogPrimitive.Content>
        </DialogPrimitive.Portal>
      </DialogPrimitive.Root>

      <main id="main-content" className="lg:pl-64">
        <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-10">
          <Outlet />
        </div>
        <footer className="mx-auto w-full max-w-6xl px-4 pb-8 text-xs text-ink-400 sm:px-6 lg:px-8">
          <p>
            ServiceBook · Times shown in Asia/Kathmandu ·{" "}
            {user.role === "ADMIN" ? "Administrator workspace" : "Customer workspace"}
          </p>
        </footer>
      </main>
    </div>
  );
}
