"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";

import { hasSession, logout } from "@/services/api-client";

const navigation = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/customers", label: "Customers" },
  { href: "/products", label: "Products" },
  { href: "/inbox", label: "Inbox" },
  { href: "/quotes", label: "Quotations" },
  { href: "/settings/email", label: "Email connection" },
  { href: "/settings/organization", label: "Organization" },
  { href: "/settings/users", label: "Users" },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!hasSession()) router.replace("/login");
    else setReady(true);
  }, [router]);

  if (!ready) {
    return <main className="grid min-h-screen place-items-center text-slate-400">Checking your session…</main>;
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[250px_1fr]">
      <aside className="border-b border-white/10 bg-slate-950/80 p-5 lg:min-h-screen lg:border-b-0 lg:border-r">
        <Link href="/dashboard" className="text-lg font-bold text-white">AI Sales Agent</Link>
        <nav className="mt-8 flex gap-2 overflow-x-auto lg:flex-col">
          {navigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`rounded-lg px-3 py-2 text-sm ${
                pathname.startsWith(item.href) ? "bg-blue-600 text-white" : "text-slate-400 hover:bg-slate-800"
              }`}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </aside>
      <div>
        <header className="flex h-16 items-center justify-end border-b border-white/10 px-6">
          <button
            className="button-secondary"
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
          >
            Logout
          </button>
        </header>
        <main className="mx-auto max-w-7xl p-6 lg:p-10">{children}</main>
      </div>
    </div>
  );
}
