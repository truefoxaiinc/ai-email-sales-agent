export function LoadingState() {
  return <div className="panel text-slate-400">Loading…</div>;
}

export function EmptyState({ message }: { message: string }) {
  return <div className="panel text-center text-slate-400">{message}</div>;
}

export function ErrorState({ message }: { message: string }) {
  return <div className="rounded-xl border border-rose-900 bg-rose-950/40 p-4 text-rose-300">{message}</div>;
}
