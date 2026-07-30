"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  Archive,
  ArrowLeft,
  Bell,
  Check,
  ChevronDown,
  Clock3,
  Delete,
  Download,
  EllipsisVertical,
  Inbox,
  Mail,
  Paperclip,
  RefreshCw,
  Search,
  Send,
  SlidersHorizontal,
  Sparkles,
  Star,
} from "lucide-react";

import { ErrorState, LoadingState } from "@/components/page-state";
import { gmailDraftButtonLabel } from "@/lib/email-ai";
import { api, ApiError } from "@/services/api-client";
import type { AIReplyDraft, EmailAnalysis, EmailDraft, EmailMessage, EmailThreadDetail } from "@/types/api";

function ProviderMark() {
  return (
    <span className="relative block h-5 w-6" aria-label="Gmail">
      <i className="absolute left-0 top-1 h-4 w-[4px] skew-y-[38deg] bg-[#4285f4]" />
      <i className="absolute right-0 top-1 h-4 w-[4px] -skew-y-[38deg] bg-[#34a853]" />
      <i className="absolute left-[3px] top-1 h-[4px] w-[11px] rotate-[36deg] bg-[#ea4335]" />
      <i className="absolute right-[3px] top-1 h-[4px] w-[11px] -rotate-[36deg] bg-[#fbbc04]" />
    </span>
  );
}

function PageHeader({threadId}:{threadId:string}) {
  return (
    <header className="flex h-[76px] items-center border-b border-[#e5eaf2] px-7">
      <Link href="/inbox" aria-label="Back to inbox" className="mr-5 text-[#263451]"><ArrowLeft size={21} /></Link>
      <h1 className="text-[25px] font-extrabold tracking-tight text-[#10142f]">Inbox</h1>
      <div className="ml-auto flex items-center gap-3">
        <Link href={`/copilot?email_thread_id=${threadId}`} className="inline-flex h-11 items-center rounded-xl bg-indigo-600 px-4 text-xs font-semibold text-white">Open Copilot</Link>
        <label className="relative w-[320px]">
          <Search size={16} className="absolute left-4 top-3 text-[#71809e]" />
          <input placeholder="Search emails…" className="h-11 w-full rounded-xl border border-[#dce3ee] bg-white pl-11 pr-14 text-[12px] outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10" />
          <kbd className="absolute right-3 top-2.5 rounded-md bg-slate-50 px-2 py-1 text-[10px] text-[#65718e]">⌘ K</kbd>
        </label>
        <button className="inline-flex h-11 items-center gap-3 rounded-xl border border-[#dce3ee] bg-white px-5 text-[12px] font-semibold"><Inbox size={16} />All Accounts<ChevronDown size={14} /></button>
        <button aria-label="Filters" className="grid h-11 w-11 place-items-center rounded-xl border border-[#dce3ee] bg-white"><SlidersHorizontal size={17} /></button>
        <button aria-label="Refresh" className="grid h-11 w-11 place-items-center rounded-xl border border-[#dce3ee] bg-white"><RefreshCw size={17} /></button>
        <button aria-label="Notifications" className="relative grid h-11 w-11 place-items-center rounded-xl border border-[#dce3ee] bg-white"><Bell size={18} /><span className="absolute right-1.5 top-1.5 grid h-4 w-4 place-items-center rounded-full bg-rose-500 text-[8px] text-white">3</span></button>
      </div>
    </header>
  );
}

function MessagePanel({ thread, message }: { thread: EmailThreadDetail; message: EmailMessage }) {
  const sender = message.sender_name || message.sender_email || "Unknown sender";
  const initials = sender.split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase();
  const body = message.text_body || "(empty message)";
  return (
    <section className="min-h-0 overflow-y-auto rounded-2xl border border-[#dde4ee] bg-white shadow-sm">
      <div className="flex h-[65px] items-center gap-6 border-b border-[#e3e8f0] px-5 text-[12px]">
        <Link href="/inbox" className="inline-flex h-9 items-center gap-2 rounded-lg border border-[#dce3ee] px-4 font-semibold"><ArrowLeft size={14} />Back to Inbox</Link>
        <span className="rounded-full bg-violet-50 px-4 py-2 font-semibold text-violet-700"><i className="mr-2 inline-block h-2.5 w-2.5 rounded-full bg-violet-500" />Sales Inquiries</span>
        <button className="ml-auto inline-flex items-center gap-2 font-semibold"><Archive size={16} />Archive</button>
        <button className="inline-flex items-center gap-2 font-semibold"><Delete size={16} />Delete</button>
        <button className="inline-flex items-center gap-2 font-semibold"><Mail size={16} />Mark as Unread</button>
        <button aria-label="More message actions"><EllipsisVertical size={18} /></button>
      </div>
      <article className="p-5">
        <div className="flex items-center gap-4">
          <Star size={20} className="fill-amber-400 text-amber-400" />
          <h2 className="text-[25px] font-extrabold tracking-tight text-[#10142f]">{thread.subject || "(no subject)"}</h2>
          <time className="ml-auto inline-flex items-center gap-2 text-[12px] text-[#41527a]"><Clock3 size={14} />2 min ago</time>
        </div>
        <div className="mt-5 flex items-center rounded-xl border border-[#e0e6ef] px-4 py-4">
          <span className="grid h-14 w-14 place-items-center rounded-full bg-violet-50 text-[15px] font-bold text-violet-700">{initials}</span>
          <div className="ml-4"><strong className="block text-[17px] text-[#10142f]">{sender}</strong><span className="mt-1 block text-[13px] text-[#41527a]">{message.sender_email}</span></div>
          <span className="ml-auto inline-flex h-11 items-center gap-3 rounded-lg border border-[#e1e6ef] px-4 text-[12px] text-[#526181]"><ProviderMark />Gmail</span>
        </div>
        <div className="mt-1 min-h-[505px] rounded-xl border border-[#e0e6ef] px-7 py-8">
          {message.html_body ? (
            <div className="prose max-w-none text-[16px] leading-7 text-[#1f2b4d]" dangerouslySetInnerHTML={{ __html: message.html_body }} />
          ) : (
            <pre className="whitespace-pre-wrap font-sans text-[16px] leading-[1.55] text-[#1f2b4d]">{body}</pre>
          )}
          {message.attachments.length > 0 && (
            <div className="mt-7 flex w-[390px] items-center overflow-hidden rounded-lg border border-[#dce3ee]">
              <span className="grid h-[58px] w-[58px] place-items-center border-r border-[#dce3ee] text-[#41527a]"><Paperclip size={24} /></span>
              <span className="min-w-0 flex-1 px-4"><strong className="block truncate text-[12px]">{message.attachments[0].filename}</strong><small className="mt-1 block text-[11px] text-[#526181]">{(message.attachments[0].size_bytes / 1024 / 1024).toFixed(1)} MB</small></span>
              <button aria-label="Download attachment" className="px-5 text-[#526181]"><Download size={16} /></button>
            </div>
          )}
        </div>
      </article>
    </section>
  );
}

function AIAssistant({
  threadId,
  recipient,
  subject,
}: {
  threadId: string;
  recipient: string;
  subject: string;
}) {
  const [reply, setReply] = useState("");
  const [tone, setTone] = useState("Formal");
  const [length, setLength] = useState("Professional");
  const [savedDraft, setSavedDraft] = useState<EmailDraft | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");

  useEffect(() => {
    let active=true;
    api<AIReplyDraft[]>(`/email/threads/${threadId}/ai-replies`)
      .then((drafts)=>{if(active&&drafts[0])setReply(drafts[0].text_body);})
      .catch(()=>undefined);
    return()=>{active=false;};
  },[threadId]);

  async function regenerate() {
    setBusy(true);
    setStatus("");
    try {
      let analysis: EmailAnalysis|null=null;
      try {
        analysis = await api<EmailAnalysis>(`/email/threads/${threadId}/analysis`);
      } catch (reason) {
        if (!(reason instanceof ApiError && reason.status === 404)) throw reason;
      }
      if (!analysis||analysis.processing_status!=="completed") {
        analysis=await api<EmailAnalysis>(`/email/threads/${threadId}/analyze`,{
          method:"POST",
          body:JSON.stringify({force:Boolean(analysis)}),
        });
      }
      if (analysis.processing_status !== "completed") {
        throw new Error(analysis.error_message||"Email analysis could not be completed. Check the AI provider configuration.");
      }
      const draft = await api<AIReplyDraft>(`/email/threads/${threadId}/generate-ai-reply`, {
        method: "POST",
        body: JSON.stringify({ tone: tone.toLowerCase(), language: null, additional_instructions: `Use a ${length.toLowerCase()} response length.` }),
      });
      setReply(draft.text_body);
      setSavedDraft(null);
      setStatus("AI reply generated. Review it before saving.");
    } catch (reason) {
      setStatus(reason instanceof Error ? reason.message : "Unable to generate reply.");
    } finally {
      setBusy(false);
    }
  }

  async function saveToGmailDrafts() {
    setBusy(true);
    setStatus("");
    try {
      const localDraft = savedDraft ?? await api<EmailDraft>(`/email/threads/${threadId}/draft-reply`, {
          method: "POST",
          body: JSON.stringify({ recipient_emails: [recipient], subject: subject.toLowerCase().startsWith("re:") ? subject : `Re: ${subject}`, text_body: reply }),
        });
      setSavedDraft(localDraft);
      const gmailDraft = await api<EmailDraft>(`/email/drafts/${localDraft.id}/save-to-gmail`, {
        method: "POST",
      });
      setSavedDraft(gmailDraft);
      setStatus("Saved to Gmail Drafts. Nothing was sent; open Gmail to review and send it manually.");
    } catch (reason) {
      setStatus(reason instanceof Error ? reason.message : "Unable to save the reply to Gmail Drafts.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <aside className="min-h-0 overflow-y-auto rounded-2xl border border-violet-200 bg-white p-5 shadow-[0_12px_35px_rgba(79,70,229,.08)]">
      <div className="flex items-center">
        <span className="grid h-12 w-12 place-items-center rounded-full bg-violet-50 text-violet-600"><Sparkles size={22} /></span>
        <div className="ml-3"><h2 className="text-[19px] font-extrabold text-[#10142f]">AI Email Reply Assistant</h2><p className="mt-1 text-[11px] text-[#526181]">Generate a professional, context-aware reply</p></div>
        <Link href="/knowledge" className="ml-auto rounded-lg border border-indigo-200 px-3 py-2 text-[11px] font-semibold text-indigo-700">Retrieve approved knowledge</Link>
        <span className="ml-2 inline-flex items-center gap-2 rounded-full border border-emerald-200 px-4 py-2 text-[11px] font-semibold"><i className="h-2.5 w-2.5 rounded-full bg-emerald-500" />AI Enabled</span>
      </div>
      <div className="mt-6 rounded-xl border border-indigo-100 bg-indigo-50/60 p-5">
        <div className="flex gap-4"><span className="grid h-10 w-10 place-items-center rounded-full bg-white text-blue-600"><Sparkles size={19} /></span><div><p className="text-[11px] font-bold text-[#41527a]">AUTO-REPLY SUGGESTION</p><p className="mt-2 text-[12px] leading-5 text-[#41527a]">The AI will analyze the email and generate a professional reply tailored to your business and tone.</p></div></div>
      </div>
      <section className="mt-5 overflow-hidden rounded-xl border border-[#dde4ee]">
        <div className="flex h-[54px] items-center border-b border-[#dde4ee] px-4"><Mail size={19} className="mr-3" /><h3 className="text-[15px] font-bold">Suggested Reply</h3><button onClick={regenerate} disabled={busy} className="ml-auto inline-flex h-8 items-center gap-2 rounded-lg border border-indigo-200 px-3 text-[11px] font-semibold text-indigo-600 disabled:opacity-50"><RefreshCw size={13} className={busy ? "animate-spin" : ""} />{busy?"Generating…":reply?"Regenerate":"Generate Reply"}</button></div>
        <textarea value={reply} onChange={(event) => { setReply(event.target.value); setSavedDraft(null); }} aria-label="Suggested reply" className="h-[315px] w-full resize-none px-5 py-4 text-[12px] leading-[1.65] text-[#42527b] outline-none" />
        <div className="flex items-center justify-end gap-2 px-5 pb-3 text-[10px] text-[#65718e]">{reply.trim().split(/\s+/).length} words <Paperclip size={13} /></div>
      </section>
      <div className="mt-4 rounded-xl border border-[#dde4ee] p-3">
        <div className="flex items-center gap-2">
          <label className="flex h-9 flex-1 items-center rounded-lg border border-[#dce3ee] px-3 text-[11px]"><Mail size={14} className="mr-2 text-blue-600" /><select value={tone} onChange={(event) => setTone(event.target.value)} className="min-w-0 flex-1 bg-transparent outline-none"><option>Formal</option><option>Professional</option><option>Friendly</option></select></label>
          <label className="flex h-9 flex-1 items-center rounded-lg border border-[#dce3ee] px-3 text-[11px]"><Mail size={14} className="mr-2 text-blue-600" /><select value={length} onChange={(event) => setLength(event.target.value)} className="min-w-0 flex-1 bg-transparent outline-none"><option>Professional</option><option>Short</option><option>Long</option></select></label>
        </div>
        <button onClick={saveToGmailDrafts} disabled={busy || !reply.trim() || savedDraft?.status === "ready"} className="mt-4 flex h-12 w-full items-center justify-center gap-3 rounded-lg bg-gradient-to-r from-blue-600 to-violet-600 text-[13px] font-semibold text-white shadow-lg shadow-indigo-500/15 disabled:opacity-60"><Send size={16} />{gmailDraftButtonLabel(savedDraft?.status ?? null, busy)}</button>
      </div>
      {status && <p role="status" className="mt-3 rounded-lg bg-slate-50 p-3 text-[11px] text-[#42527b]">{status}</p>}
      <section className="mt-5 rounded-xl border border-[#dde4ee] p-4"><h3 className="text-[13px] font-bold">Reply Options</h3><div className="mt-4 grid grid-cols-2 gap-3"><a href="https://mail.google.com/mail/u/0/#drafts" target="_blank" rel="noreferrer" className="flex h-11 items-center justify-center gap-3 rounded-lg border border-[#dce3ee] text-[11px] font-medium"><ProviderMark />Open Gmail Drafts</a><button disabled className="flex h-11 items-center justify-center gap-3 rounded-lg border border-[#dce3ee] text-[11px] font-medium opacity-50"><span className="grid h-5 w-5 place-items-center bg-blue-600 text-[8px] text-white">O</span>Outlook unavailable</button></div></section>
    </aside>
  );
}

export default function ThreadPage() {
  const { "thread-id": threadId } = useParams<{ "thread-id": string }>();
  const [thread, setThread] = useState<EmailThreadDetail | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<EmailThreadDetail>(`/email/threads/${threadId}`).then(setThread).catch((reason) => setError(reason instanceof Error ? reason.message : "Unable to load email."));
  }, [threadId]);

  const message = useMemo(() => thread ? [...thread.messages].reverse().find((item) => item.direction === "incoming") || thread.messages[0] : null, [thread]);
  if (error) return <ErrorState message={error} />;
  if (!thread || !message) return <LoadingState />;

  return (
    <div className="-m-4 min-h-[calc(100vh-2px)] bg-[#f8fafc] sm:-m-6 lg:-m-8">
      <PageHeader threadId={threadId} />
      <main className="grid h-[calc(100vh-78px)] min-h-[720px] gap-5 p-4 lg:grid-cols-[minmax(560px,1.58fr)_minmax(390px,1fr)]">
        <MessagePanel thread={thread} message={message} />
        <AIAssistant threadId={threadId} recipient={message.sender_email || ""} subject={thread.subject} />
      </main>
    </div>
  );
}
