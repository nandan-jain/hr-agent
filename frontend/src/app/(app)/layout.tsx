"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useConfirm } from "@/components/confirm";
import { Footer, Logo } from "@/components/brand";
import { Badge, Button } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { APP_NAME } from "@/lib/brand";

type NavLink = { href: string; label: string; icon: React.ReactNode };

// Simple 24x24 outline icons
const icon = (children: React.ReactNode) => (
  <svg
    viewBox="0 0 24 24"
    className="h-4.5 w-4.5 shrink-0"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    {children}
  </svg>
);

const ICONS = {
  chat: icon(<path d="M4 5h16v11H9l-5 4z" />),
  documents: icon(
    <>
      <path d="M6 3h9l4 4v14H6z" />
      <path d="M15 3v4h4M9 12h6M9 16h6" />
    </>,
  ),
  leaves: icon(
    <>
      <rect x="3" y="5" width="18" height="16" rx="2" />
      <path d="M3 10h18M8 3v4M16 3v4" />
    </>,
  ),
  tickets: icon(
    <>
      <rect x="3" y="4" width="18" height="12" rx="2" />
      <path d="M8 20h8M12 16v4" />
    </>,
  ),
  approvals: icon(
    <>
      <rect x="5" y="4" width="14" height="17" rx="2" />
      <path d="M9 4V3h6v1M9 13l2 2 4-4" />
    </>,
  ),
  users: icon(
    <>
      <circle cx="9" cy="8" r="3.5" />
      <path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M15.5 4.6a3.5 3.5 0 0 1 0 6.8M18 14.5c1.8.8 3 2.6 3 4.5" />
    </>,
  ),
  roles: icon(<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z" />),
};

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, can, logout } = useAuth();
  const confirm = useConfirm();
  const router = useRouter();
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  if (!user) {
    return <div className="flex flex-1 items-center justify-center text-sm text-neutral-500">Loading…</div>;
  }

  const sections: { title: string; links: NavLink[] }[] = [
    {
      title: "Workspace",
      links: [
        { href: "/chat", label: "Ask AI", icon: ICONS.chat },
        { href: "/documents", label: "Documents", icon: ICONS.documents },
      ],
    },
    {
      title: "Requests",
      links: [
        ...(can("leaves:apply") ? [{ href: "/leaves", label: "Leaves", icon: ICONS.leaves }] : []),
        { href: "/tickets", label: "IT Tickets", icon: ICONS.tickets },
      ],
    },
    {
      title: "Admin",
      links: [
        ...(can("leaves:manage")
          ? [{ href: "/leave-requests", label: "Leave requests", icon: ICONS.approvals }]
          : []),
        ...(can("users:manage") ? [{ href: "/users", label: "Users", icon: ICONS.users }] : []),
        ...(can("roles:manage") ? [{ href: "/roles", label: "Roles", icon: ICONS.roles }] : []),
      ],
    },
  ].filter((s) => s.links.length > 0);

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2.5 px-5 py-4">
        <Logo />
        <span className="text-lg font-semibold tracking-tight">{APP_NAME}</span>
      </div>
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-2">
        {sections.map((s) => (
          <div key={s.title}>
            <div className="px-3 pb-1.5 text-[11px] font-semibold tracking-wider text-neutral-400 uppercase">
              {s.title}
            </div>
            <div className="space-y-0.5">
              {s.links.map((l) => {
                const active = pathname === l.href || pathname.startsWith(`${l.href}/`);
                return (
                  <Link
                    key={l.href}
                    href={l.href}
                    onClick={() => setMenuOpen(false)}
                    className={`flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                      active
                        ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                        : "text-neutral-600 hover:bg-neutral-100 hover:text-foreground dark:text-neutral-400 dark:hover:bg-neutral-800"
                    }`}
                  >
                    {l.icon}
                    {l.label}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
      <div className="border-t border-neutral-200 p-3 dark:border-neutral-800">
        <div className="flex items-center gap-2 px-2 py-1.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-sm font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
            {user.full_name.charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-medium">{user.full_name}</div>
            <Badge tone={user.role === "admin" ? "indigo" : "neutral"}>{user.role}</Badge>
          </div>
        </div>
        <Button
          variant="ghost"
          className="mt-1 w-full justify-start"
          onClick={async () => {
            if (await confirm({ title: "Sign out?", confirmLabel: "Sign out", danger: false })) logout();
          }}
        >
          Sign out
        </Button>
      </div>
    </div>
  );

  return (
    <div className="flex flex-1 bg-neutral-50 dark:bg-neutral-950">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 border-r border-neutral-200 bg-white md:block dark:border-neutral-800 dark:bg-neutral-900">
        {sidebar}
      </aside>

      {/* Mobile drawer */}
      {menuOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMenuOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 bg-white shadow-xl dark:bg-neutral-900">{sidebar}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-neutral-200 bg-white px-4 py-3 md:hidden dark:border-neutral-800 dark:bg-neutral-900">
          <Button variant="ghost" aria-label="Open menu" onClick={() => setMenuOpen(true)}>
            {icon(<path d="M4 6h16M4 12h16M4 18h16" />)}
          </Button>
          <Logo size={24} />
          <span className="font-semibold">{APP_NAME}</span>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:px-8">{children}</main>
        <Footer />
      </div>
    </div>
  );
}
