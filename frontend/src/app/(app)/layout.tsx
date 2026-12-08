"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { Badge, Button } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, can, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  if (!user) {
    return <div className="flex flex-1 items-center justify-center text-sm text-neutral-500">Loading…</div>;
  }

  const links = [
    { href: "/chat", label: "Chat" },
    { href: "/documents", label: "Documents" },
    ...(can("leaves:apply") ? [{ href: "/leaves", label: "Leaves" }] : []),
    ...(can("leaves:manage") ? [{ href: "/leave-requests", label: "Leave requests" }] : []),
    { href: "/tickets", label: "IT Tickets" },
    ...(can("users:manage") ? [{ href: "/users", label: "Users" }] : []),
    ...(can("roles:manage") ? [{ href: "/roles", label: "Roles" }] : []),
  ];

  return (
    <div className="flex flex-1 flex-col bg-neutral-50 dark:bg-neutral-950">
      <header className="border-b border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <span className="font-semibold">HR Docs</span>
          <nav className="flex gap-1">
            {links.map((l) => (
              <Link
                key={l.href}
                href={l.href}
                className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                  pathname.startsWith(l.href)
                    ? "bg-neutral-100 dark:bg-neutral-800"
                    : "text-neutral-600 hover:text-foreground dark:text-neutral-400"
                }`}
              >
                {l.label}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <span className="hidden sm:inline">{user.full_name}</span>
            <Badge tone={user.role === "admin" ? "indigo" : "neutral"}>{user.role}</Badge>
            <Button variant="ghost" onClick={logout}>
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6">{children}</main>
    </div>
  );
}
