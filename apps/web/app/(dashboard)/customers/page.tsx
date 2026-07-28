"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { Customer, Page } from "@/types/api";

export default function CustomersPage() {
  const [data, setData] = useState<Page<Customer> | null>(null);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => {
      api<Page<Customer>>(`/customers?search=${encodeURIComponent(search)}`).then(setData).catch((reason) => setError(reason.message));
    }, 200);
    return () => clearTimeout(timer);
  }, [search]);
  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold text-white">Customers</h1>
        <Link className="button" href="/customers/new">New customer</Link>
      </div>
      <input className="field mt-6 max-w-md" placeholder="Search customers…" value={search} onChange={(event) => setSearch(event.target.value)} />
      <div className="mt-6">
        {error ? <ErrorState message={error} /> : !data ? <LoadingState /> : data.items.length === 0 ? <EmptyState message="No customers found." /> : (
          <div className="panel overflow-x-auto p-0">
            <table className="w-full text-left">
              <thead className="border-b border-white/10 text-sm text-slate-400"><tr><th className="p-4">Company</th><th className="p-4">Code</th><th className="p-4">Email</th><th className="p-4">Status</th></tr></thead>
              <tbody>{data.items.map((customer) => <tr key={customer.id} className="border-b border-white/5"><td className="p-4"><Link className="text-blue-300" href={`/customers/${customer.id}`}>{customer.company_name}</Link></td><td className="p-4">{customer.customer_code}</td><td className="p-4">{customer.email ?? "—"}</td><td className="p-4">{customer.is_active ? "Active" : "Inactive"}</td></tr>)}</tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
