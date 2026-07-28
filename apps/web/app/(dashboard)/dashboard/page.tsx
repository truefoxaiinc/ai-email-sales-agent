"use client";

import { useEffect, useState } from "react";

import { ErrorState, LoadingState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { DashboardSummary } from "@/types/api";

export default function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<DashboardSummary>("/dashboard/summary").then(setData).catch((reason) => setError(reason.message));
  }, []);
  if (error) return <ErrorState message={error} />;
  if (!data) return <LoadingState />;
  const stats = [
    ["Total customers", data.total_customers],
    ["Active customers", data.active_customers],
    ["Total products", data.total_products],
    ["Active products", data.active_products],
  ];
  return (
    <div>
      <p className="text-sm text-blue-300">{data.organization_name}</p>
      <h1 className="mt-1 text-3xl font-bold text-white">Welcome, {data.current_user.full_name}</h1>
      <p className="mt-2 text-slate-400">Role: {data.current_user.role.replaceAll("_", " ")}</p>
      <section className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map(([label, value]) => (
          <article key={label} className="panel">
            <p className="text-sm text-slate-400">{label}</p>
            <p className="mt-2 text-3xl font-bold text-white">{value}</p>
          </article>
        ))}
      </section>
    </div>
  );
}
