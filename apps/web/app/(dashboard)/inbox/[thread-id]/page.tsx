"use client";

import { useParams } from "next/navigation";
import { FormEvent, useEffect, useMemo, useState } from "react";

import { ErrorState, LoadingState } from "@/components/page-state";
import { validateReply, type ValidationErrors } from "@/lib/validation";
import { api } from "@/services/api-client";
import type { EmailDraft, EmailThreadDetail } from "@/types/api";
import { AIEmailPanels } from "@/components/ai-email-panels";

export default function ThreadPage() {
  const { "thread-id": threadId } = useParams<{ "thread-id": string }>();
  const [thread, setThread] = useState<EmailThreadDetail | null>(null);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState<EmailDraft | null>(null);
  const [sendError, setSendError] = useState("");
  const [sending, setSending] = useState(false);
  const [values, setValues] = useState({ recipients: "", subject: "", text_body: "" });
  const [validation, setValidation] = useState<ValidationErrors>({});

  useEffect(() => {
    api<EmailThreadDetail>(`/email/threads/${threadId}`)
      .then((result) => {
        setThread(result);
        const lastIncoming = [...result.messages].reverse().find((message) => message.direction === "incoming");
        setValues({
          recipients: lastIncoming?.sender_email ?? "",
          subject: result.subject.toLowerCase().startsWith("re:") ? result.subject : `Re: ${result.subject}`,
          text_body: "",
        });
      })
      .catch((reason) => setError(reason.message));
  }, [threadId]);

  const recipientList = useMemo(
    () => values.recipients.split(",").map((item) => item.trim()).filter(Boolean),
    [values.recipients],
  );

  async function saveDraft(event: FormEvent) {
    event.preventDefault();
    const errors = validateReply({ ...values, recipients: recipientList });
    setValidation(errors);
    if (Object.keys(errors).length) return;
    setSendError("");
    try {
      setDraft(await api<EmailDraft>(`/email/threads/${threadId}/draft-reply`, {
        method: "POST",
        body: JSON.stringify({ recipient_emails: recipientList, subject: values.subject, text_body: values.text_body }),
      }));
    } catch (reason) {
      setSendError(reason instanceof Error ? reason.message : "Unable to save draft.");
    }
  }

  async function send() {
    if (!draft) return;
    setSending(true);
    setSendError("");
    try {
      setDraft(await api<EmailDraft>(`/email/drafts/${draft.id}/send`, { method: "POST" }));
    } catch (reason) {
      setSendError(reason instanceof Error ? reason.message : "Unable to send email.");
    } finally {
      setSending(false);
    }
  }

  if (error) return <ErrorState message={error} />;
  if (!thread) return <LoadingState />;
  return (
    <div className="space-y-8">
      <div><p className="text-sm text-slate-400">{thread.participant_emails.join(", ")}</p><h1 className="mt-1 text-3xl font-bold text-white">{thread.subject || "(no subject)"}</h1></div>
      <section className="space-y-4">
        {thread.messages.map((message) => (
          <article key={message.id} className={`panel ${message.direction === "outgoing" ? "ml-auto border-blue-800 bg-blue-950/30 lg:w-4/5" : "mr-auto lg:w-4/5"}`}>
            <div className="flex flex-wrap justify-between gap-3 border-b border-white/10 pb-3">
              <div><p className="font-semibold text-white">{message.sender_name || message.sender_email || "Unknown sender"}</p><p className="text-xs text-slate-500">To: {message.recipient_emails.join(", ")}</p></div>
              <time className="text-xs text-slate-500">{new Date(message.received_at ?? message.sent_at ?? "").toLocaleString()}</time>
            </div>
            {message.html_body ? (
              <div className="prose prose-invert mt-4 max-w-none text-slate-200" dangerouslySetInnerHTML={{ __html: message.html_body }} />
            ) : <pre className="mt-4 whitespace-pre-wrap font-sans text-slate-200">{message.text_body || "(empty message)"}</pre>}
            {message.attachments.length > 0 && <div className="mt-5 flex flex-wrap gap-2">{message.attachments.map((attachment) => <span key={attachment.id} className="rounded-lg bg-slate-950 px-3 py-2 text-xs text-slate-300">{attachment.filename} · {attachment.mime_type} · {attachment.size_bytes} bytes</span>)}</div>}
          </article>
        ))}
      </section>
      <AIEmailPanels threadId={threadId} latestIncomingMessageId={[...thread.messages].reverse().find((message) => message.direction === "incoming")?.id ?? null} />
      <form className="panel" onSubmit={saveDraft}>
        <h2 className="text-xl font-bold text-white">Manual reply</h2>
        <p className="mt-1 text-sm text-slate-400">Saving creates a local draft. Nothing is sent until you explicitly click Send.</p>
        <div className="mt-5 space-y-4">
          <label><span className="label">Recipients</span><input className="field" value={values.recipients} onChange={(event) => { setValues({ ...values, recipients: event.target.value }); setDraft(null); }} />{validation.recipients && <span className="error">{validation.recipients}</span>}</label>
          <label><span className="label">Subject</span><input className="field" value={values.subject} onChange={(event) => { setValues({ ...values, subject: event.target.value }); setDraft(null); }} />{validation.subject && <span className="error">{validation.subject}</span>}</label>
          <label><span className="label">Reply</span><textarea className="field min-h-40" value={values.text_body} onChange={(event) => { setValues({ ...values, text_body: event.target.value }); setDraft(null); }} />{validation.text_body && <span className="error">{validation.text_body}</span>}</label>
          {sendError && <ErrorState message={sendError} />}
          {draft?.status === "sent" ? <p className="rounded-lg bg-emerald-950/50 p-3 text-emerald-300">Email sent successfully.</p> : (
            <div className="flex flex-wrap gap-3"><button className="button-secondary">Save local draft</button>{draft && <button className="button" type="button" disabled={sending} onClick={send}>{sending ? "Sending…" : "Send email"}</button>}</div>
          )}
        </div>
      </form>
    </div>
  );
}
