import type { ConnectionState } from "@/types/system";

interface StatusCardProps {
  label: string;
  status: ConnectionState;
}

export function StatusCard({ label, status }: StatusCardProps) {
  const connected = status === "connected";

  return (
    <article className="rounded-2xl border border-white/10 bg-white/5 p-6 shadow-xl backdrop-blur">
      <div className="flex items-center justify-between gap-4">
        <h2 className="text-base font-medium text-slate-200">{label}</h2>
        <span
          className={`h-3 w-3 rounded-full ${
            connected ? "bg-emerald-400 shadow-emerald-400/50" : "bg-rose-400 shadow-rose-400/50"
          } shadow-lg`}
          aria-hidden="true"
        />
      </div>
      <p
        className={`mt-4 text-sm font-semibold uppercase tracking-wider ${
          connected ? "text-emerald-300" : "text-rose-300"
        }`}
      >
        {status}
      </p>
    </article>
  );
}
