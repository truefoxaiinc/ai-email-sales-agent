"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { EmailThread, Page, SyncStats } from "@/types/api";
import { appendAIFilters } from "@/lib/email-ai";

export default function InboxPage() {
  const [data, setData] = useState<Page<EmailThread> | null>(null);
  const [search, setSearch] = useState("");
  const [unread, setUnread] = useState(false);
  const [attachments, setAttachments] = useState(false);
  const [sender, setSender] = useState("");
  const [category, setCategory] = useState("");
  const [urgency, setUrgency] = useState("");
  const [analysisStatus, setAnalysisStatus] = useState("");
  const [requiresReply, setRequiresReply] = useState(false);
  const [salesRelated, setSalesRelated] = useState(false);
  const [humanReview, setHumanReview] = useState(false);
  const [error, setError] = useState("");
  const [syncing, setSyncing] = useState(false);
  const load = () => {
    const query = new URLSearchParams({ search, sender });
    if (unread) query.set("unread", "true");
    if (attachments) query.set("has_attachments", "true");
    appendAIFilters(query, { category, urgency, analysisStatus, requiresReply, salesRelated, humanReview });
    return api<Page<EmailThread>>(`/email/threads?${query}`).then((result) => { setData(result); setError(""); }).catch((reason) => setError(reason.message));
  };
  useEffect(() => { const timer = setTimeout(load, 200); return () => clearTimeout(timer); }, [search, unread, attachments, sender, category, urgency, analysisStatus, requiresReply, salesRelated, humanReview]);
  async function sync() {
    setSyncing(true);
    setError("");
    try {
      await api<SyncStats>("/email/sync", { method: "POST" });
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Synchronization failed.");
    } finally {
      setSyncing(false);
    }
  }
  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-4"><h1 className="text-3xl font-bold text-white">Business inbox</h1><button className="button" disabled={syncing} onClick={sync}>{syncing ? "Synchronizing…" : "Sync inbox"}</button></div>
      <div className="mt-6 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <input className="field" placeholder="Search subject or message…" value={search} onChange={(event) => setSearch(event.target.value)} />
        <input className="field" placeholder="Filter by sender…" value={sender} onChange={(event) => setSender(event.target.value)} />
        <label className="flex items-center gap-2 text-slate-300"><input type="checkbox" checked={unread} onChange={(event) => setUnread(event.target.checked)} /> Unread only</label>
        <label className="flex items-center gap-2 text-slate-300"><input type="checkbox" checked={attachments} onChange={(event) => setAttachments(event.target.checked)} /> Has attachments</label>
        <select aria-label="Category filter" className="field" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">All categories</option>{["sales_enquiry","quotation_request","product_enquiry","service_enquiry","pricing_enquiry","bulk_order_enquiry","renewal_enquiry","customer_support","order_status","complaint","payment_related","meeting_request","partnership","vendor_email","job_application","spam","general_business","unknown"].map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}</select>
        <select aria-label="Urgency filter" className="field" value={urgency} onChange={(e) => setUrgency(e.target.value)}><option value="">All urgency</option>{["low","normal","high","critical"].map((item) => <option key={item}>{item}</option>)}</select>
        <select aria-label="Analysis status filter" className="field" value={analysisStatus} onChange={(e) => setAnalysisStatus(e.target.value)}><option value="">All analysis states</option>{["pending","processing","completed","failed","skipped"].map((item) => <option key={item}>{item}</option>)}</select>
        <label className="flex items-center gap-2 text-slate-300"><input type="checkbox" checked={requiresReply} onChange={(e) => setRequiresReply(e.target.checked)} /> Requires reply</label>
        <label className="flex items-center gap-2 text-slate-300"><input type="checkbox" checked={salesRelated} onChange={(e) => setSalesRelated(e.target.checked)} /> Sales-related</label>
        <label className="flex items-center gap-2 text-slate-300"><input type="checkbox" checked={humanReview} onChange={(e) => setHumanReview(e.target.checked)} /> Human review</label>
      </div>
      <div className="mt-6">{error ? <ErrorState message={error} /> : !data ? <LoadingState /> : data.items.length === 0 ? <EmptyState message="No email threads match these filters." /> : (
        <div className="panel divide-y divide-white/10 p-0">{data.items.map((thread) => <Link href={`/inbox/${thread.id}`} key={thread.id} className="block p-5 hover:bg-white/5"><div className="flex items-start justify-between gap-4"><div className="min-w-0"><p className={`truncate ${thread.unread ? "font-bold text-white" : "text-slate-200"}`}>{thread.participant_emails.join(", ") || "Unknown sender"}</p><p className="mt-1 truncate font-medium text-blue-200">{thread.subject || "(no subject)"}</p><p className="mt-1 truncate text-sm text-slate-400">{thread.snippet}</p>{thread.analysis && <div className="mt-3 flex flex-wrap gap-2 text-xs"><span className="rounded bg-blue-950 px-2 py-1 text-blue-200">{thread.analysis.category?.replaceAll("_", " ") ?? thread.analysis.processing_status}</span>{thread.analysis.urgency && <span className="rounded bg-amber-950 px-2 py-1 text-amber-200">{thread.analysis.urgency}</span>}{thread.analysis.sentiment && <span className="rounded bg-slate-800 px-2 py-1">{thread.analysis.sentiment}</span>}{thread.analysis.confidence != null && <span>{Math.round(thread.analysis.confidence * 100)}%</span>}{thread.analysis.requires_reply && <span className="text-emerald-300">Reply required</span>}{thread.analysis.requires_human_review && <span className="text-amber-300">Review warning</span>}{["sales_enquiry","quotation_request","product_enquiry","service_enquiry","pricing_enquiry","bulk_order_enquiry","renewal_enquiry"].includes(thread.analysis.category ?? "") && thread.analysis.sales_probability != null && <span>Sales {Math.round(thread.analysis.sales_probability * 100)}%</span>}</div>}</div><div className="shrink-0 text-right text-xs text-slate-500"><p>{new Date(thread.last_message_at).toLocaleString()}</p>{thread.has_attachments && <p className="mt-2">Attachment</p>}{thread.unread && <span className="mt-2 inline-block h-2 w-2 rounded-full bg-blue-400" />}</div></div></Link>)}</div>
      )}</div>
    </div>
  );
}
