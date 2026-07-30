"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import { ErrorState } from "@/components/page-state";
import { api, ApiError } from "@/services/api-client";
import type { AIReplyDraft, EmailAnalysis, ReplyTone } from "@/types/api";
import { SalesRequirementPanel } from "@/components/sales-requirement-panel";

export function approvalControls(status: AIReplyDraft["approval_status"]) {
  return {
    canApprove: status === "pending_review" || status === "edited",
    canReject: status !== "sent",
    canSend: status === "approved",
    canEdit: status !== "rejected" && status !== "sent",
  };
}

export function markDraftEdited(
  draft: AIReplyDraft,
  changes: Partial<AIReplyDraft>,
): AIReplyDraft {
  return { ...draft, ...changes, approval_status: "edited" };
}

export function AIAnalysisCard({ analysis }: { analysis: EmailAnalysis }) {
  return (
    <div className="grid gap-3 text-sm md:grid-cols-2">
      <p><span className="text-slate-400">Category:</span> {analysis.category?.replaceAll("_", " ") ?? "Unknown"}</p>
      <p><span className="text-slate-400">Confidence:</span> {analysis.confidence == null ? "—" : `${Math.round(analysis.confidence * 100)}%`}</p>
      <p><span className="text-slate-400">Urgency:</span> {analysis.urgency ?? "—"}</p>
      <p><span className="text-slate-400">Sentiment:</span> {analysis.sentiment ?? "—"}</p>
      <p className="md:col-span-2"><span className="text-slate-400">Summary:</span> {analysis.summary ?? analysis.error_message ?? "Analysis unavailable"}</p>
      <p className="md:col-span-2"><span className="text-slate-400">Requested actions:</span> {analysis.requested_actions.join(", ") || "None detected"}</p>
      <p><span className="text-slate-400">{analysis.detected_customer_id ? "Matched customer:" : "Customer suggestion:"}</span> {analysis.detected_customer_name ?? analysis.detected_customer_email ?? "No match or suggestion"}</p>
      <p><span className="text-slate-400">Sales probability:</span> {analysis.sales_probability == null ? "—" : `${Math.round(analysis.sales_probability * 100)}%`}</p>
      {analysis.security_warning && <p className="md:col-span-2 rounded-lg border border-amber-700 bg-amber-950/40 p-3 text-amber-200">{analysis.security_warning}</p>}
    </div>
  );
}

export function AIEmailPanels({ threadId, latestIncomingMessageId }: { threadId: string; latestIncomingMessageId: string | null }) {
  const [analysis, setAnalysis] = useState<EmailAnalysis | null>(null);
  const [draft, setDraft] = useState<AIReplyDraft | null>(null);
  const [tone, setTone] = useState<ReplyTone>("professional");
  const [language, setLanguage] = useState("");
  const [instructions, setInstructions] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const operationInFlight = useRef(false);

  async function load() {
    try {
      const result = await api<EmailAnalysis>(`/email/threads/${threadId}/analysis`);
      setAnalysis(result);
      const replies = await api<AIReplyDraft[]>(`/email/threads/${threadId}/ai-replies`);
      setDraft(replies[0] ?? null);
    } catch (reason) {
      if (!(reason instanceof ApiError && reason.status === 404)) setError(reason instanceof Error ? reason.message : "Unable to load AI analysis.");
    }
  }
  useEffect(() => { load(); }, [threadId]);

  async function action(run: () => Promise<void>) {
    if (operationInFlight.current) return;
    operationInFlight.current = true;
    setBusy(true); setError("");
    try { await run(); } catch (reason) { setError(reason instanceof Error ? reason.message : "AI operation failed."); } finally {
      operationInFlight.current = false;
      setBusy(false);
    }
  }
  const controls = draft ? approvalControls(draft.approval_status) : null;
  return (
    <>
      <section className="panel">
        <div className="flex items-center justify-between gap-3"><h2 className="text-xl font-bold text-white">AI Analysis</h2><button className="button-secondary" disabled={busy} onClick={() => action(async () => setAnalysis(await api(`/email/threads/${threadId}/analyze`, { method: "POST", body: JSON.stringify({ force: Boolean(analysis) }) })))}>{analysis ? "Reanalyze" : "Analyze"}</button></div>
        <p className="mt-1 text-xs text-slate-500">AI output requires human review and may be incorrect.</p>
        <div className="mt-5">{analysis ? <AIAnalysisCard analysis={analysis} /> : <p className="text-slate-400">This thread has not been analyzed.</p>}</div>
      </section>
      {analysis && latestIncomingMessageId && <SalesRequirementPanel messageId={latestIncomingMessageId} isSalesRelated={["sales_enquiry","quotation_request","product_enquiry","service_enquiry","pricing_enquiry","bulk_order_enquiry","renewal_enquiry"].includes(analysis.category ?? "")} />}
      <section className="panel">
        <div className="flex flex-wrap items-center gap-3"><h2 className="text-xl font-bold text-white">AI Reply Draft</h2><Link href="/knowledge" className="button-secondary ml-auto">Retrieve approved knowledge</Link></div>
        <p className="mt-1 text-sm text-slate-400">AI-generated. Review the complete draft, edit if needed, approve, then explicitly send.</p>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <label><span className="label">Tone</span><select className="field" value={tone} onChange={(e) => setTone(e.target.value as ReplyTone)}>{["professional","friendly","concise","formal","apologetic","persuasive"].map((item) => <option key={item}>{item}</option>)}</select></label>
          <label><span className="label">Language</span><input className="field" value={language} placeholder="Use detected language" onChange={(e) => setLanguage(e.target.value)} /></label>
          <label className="md:col-span-2"><span className="label">Instructions</span><textarea className="field" value={instructions} maxLength={2000} onChange={(e) => setInstructions(e.target.value)} /></label>
        </div>
        {!draft ? <button className="button mt-4" disabled={busy || !analysis || analysis.processing_status !== "completed"} onClick={() => action(async () => setDraft(await api(`/email/threads/${threadId}/generate-ai-reply`, { method: "POST", body: JSON.stringify({ tone, language: language || null, additional_instructions: instructions || null }) })))}>Generate reply</button> : (
          <div className="mt-5 space-y-4">
            <p className="rounded bg-slate-950 p-2 text-xs uppercase text-slate-300">Status: {draft.approval_status.replaceAll("_", " ")}</p>
            <label><span className="label">Recipients</span><input className="field" disabled={!controls?.canEdit} value={draft.recipient_emails.join(", ")} onChange={(e) => setDraft(markDraftEdited(draft, { recipient_emails: e.target.value.split(",").map((v) => v.trim()).filter(Boolean) }))} /></label>
            <label><span className="label">Subject</span><input className="field" disabled={!controls?.canEdit} value={draft.subject} onChange={(e) => setDraft(markDraftEdited(draft, { subject: e.target.value }))} /></label>
            <label><span className="label">Reply</span><textarea className="field min-h-48" disabled={!controls?.canEdit} value={draft.text_body} onChange={(e) => setDraft(markDraftEdited(draft, { text_body: e.target.value }))} /></label>
            <div><span className="label">Sanitized HTML preview</span><div className="rounded-lg border border-white/10 bg-white p-4 text-slate-900" dangerouslySetInnerHTML={{ __html: draft.html_body }} /></div>
            <div className="flex flex-wrap gap-3">
              {controls?.canEdit && <button className="button-secondary" disabled={busy} onClick={() => action(async () => setDraft(await api(`/email/ai-replies/${draft.id}`, { method: "PATCH", body: JSON.stringify({ recipient_emails: draft.recipient_emails, subject: draft.subject, text_body: draft.text_body }) })))}>Save edits</button>}
              {controls?.canEdit && <button className="button-secondary" disabled={busy || !instructions.trim()} onClick={() => action(async () => setDraft(await api(`/email/ai-replies/${draft.id}/regenerate`, { method: "POST", body: JSON.stringify({ tone, language: language || null, revision_instructions: instructions }) })))}>Regenerate</button>}
              {controls?.canApprove && <button className="button" disabled={busy} onClick={() => action(async () => setDraft(await api(`/email/ai-replies/${draft.id}/approve`, { method: "POST" })))}>Approve</button>}
              {controls?.canReject && <button className="button-secondary" disabled={busy} onClick={() => action(async () => setDraft(await api(`/email/ai-replies/${draft.id}/reject`, { method: "POST", body: JSON.stringify({ reason: "Rejected during human review" }) })))}>Reject</button>}
              <button className="button" disabled={busy || !controls?.canSend} onClick={() => action(async () => setDraft(await api(`/email/ai-replies/${draft.id}/send`, { method: "POST" })))}>Send approved reply</button>
            </div>
          </div>
        )}
        {error && <div className="mt-4"><ErrorState message={error} /></div>}
      </section>
    </>
  );
}
