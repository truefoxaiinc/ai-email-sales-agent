import Link from "next/link";

import type { KnowledgeSource } from "@/types/api";

export function ProductKnowledgeSection({ sources }: { sources: KnowledgeSource[] }) {
  return (
    <section className="panel">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-xl font-bold text-white">Approved product knowledge</h2>
        <Link href="/knowledge" className="button-secondary ml-auto">Search knowledge</Link>
      </div>
      <p className="mt-2 text-sm text-slate-400">
        Knowledge is advisory. Product prices remain controlled by the structured pricing system.
      </p>
      {sources.length === 0 ? (
        <p className="mt-5 text-slate-400">No approved indexed knowledge is linked to this product.</p>
      ) : (
        <div className="mt-5 space-y-3">
          {sources.map((source) => (
            <Link
              key={source.id}
              href={`/knowledge/${source.id}`}
              className="block rounded-xl border border-white/10 p-4 text-sm text-slate-200 hover:border-indigo-400"
            >
              <span className="font-semibold text-white">{source.title}</span>
              <span className="mt-1 block text-xs uppercase text-slate-400">
                {source.source_type} · Version {source.version} · {source.status.replaceAll("_", " ")}
              </span>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
