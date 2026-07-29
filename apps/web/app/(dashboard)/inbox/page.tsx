"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useMemo, useState } from "react";
import { api } from "@/services/api-client";
import type { EmailThread, Page } from "@/types/api";
import {
  Archive,
  AtSign,
  Bell,
  Bot,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Ellipsis,
  Filter,
  Inbox,
  Mail,
  Menu,
  MoreHorizontal,
  Paperclip,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Send,
  Settings,
  Star,
  Tag,
  Trash2,
  X,
} from "lucide-react";

type Provider = "gmail" | "outlook";
type MailItem = {
  id: string;
  sender: string;
  initials: string;
  subject: string;
  preview: string;
  provider: Provider;
  received: string;
  color: string;
  unread: boolean;
  starred: boolean;
  attachment?: boolean;
};

const initialMail: MailItem[] = [];

const folders = [
  { label: "All Inboxes", icon: Inbox },
  { label: "Unread", icon: Mail },
  { label: "Starred", icon: Star },
  { label: "Snoozed", icon: Clock3 },
  { label: "Sent", icon: Send },
  { label: "Drafts", icon: Pencil },
  { label: "Spam", icon: Bot },
  { label: "Trash", icon: Trash2 },
];

const smartViews = [
  { label: "Today", icon: CalendarDays },
  { label: "Important", icon: Star },
  { label: "Attachments", icon: Paperclip },
  { label: "Mentions", icon: AtSign },
  { label: "Automation Needed", icon: Bot },
];

const labels = [
  ["Sales Inquiries", "bg-blue-500"],
  ["Support", "bg-emerald-500"],
  ["Quotes", "bg-violet-500"],
  ["Partnerships", "bg-amber-500"],
  ["Follow Ups", "bg-pink-500"],
] as const;

function formatReceivedAt(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Recently received";
  const diffMs = Date.now() - date.getTime();
  const diffMinutes = Math.round(diffMs / 60000);
  if (diffMinutes < 60) return `${diffMinutes} min ago`;
  const diffHours = Math.round(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours} hr ago`;
  return date.toLocaleDateString();
}

function toMailItem(thread: EmailThread): MailItem {
  const senderEmail = thread.participant_emails[0] ?? "Unknown sender";
  const senderName = senderEmail.split("@")[0].replace(/[._-]+/g, " ");
  const initials = senderName
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("") || "EM";
  const provider: Provider = senderEmail.includes("outlook") ? "outlook" : "gmail";
  const color = provider === "gmail" ? "bg-violet-100 text-violet-700" : "bg-emerald-100 text-emerald-700";

  return {
    id: thread.id,
    sender: senderName.replace(/^\w/, (char) => char.toUpperCase()),
    initials,
    subject: thread.subject || "No subject",
    preview: thread.snippet || "No preview available",
    provider,
    received: formatReceivedAt(thread.last_message_at),
    color,
    unread: thread.unread,
    starred: false,
    attachment: thread.has_attachments,
  };
}

function IconButton({ label, children, onClick }: { label: string; children: React.ReactNode; onClick?: () => void }) {
  return (
    <button type="button" title={label} aria-label={label} onClick={onClick} className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-[#e1e6ef] bg-white text-[#506087] transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-600 focus:outline-none focus:ring-4 focus:ring-indigo-500/10">
      {children}
    </button>
  );
}

function ProviderIcon({ provider }: { provider: Provider }) {
  if (provider === "gmail") {
    return (
      <span title="Gmail" aria-label="Gmail" className="relative block h-5 w-6">
        <i className="absolute left-0 top-1 h-4 w-[4px] skew-y-[38deg] bg-[#4285f4]" />
        <i className="absolute right-0 top-1 h-4 w-[4px] -skew-y-[38deg] bg-[#34a853]" />
        <i className="absolute left-[3px] top-1 h-[4px] w-[11px] rotate-[36deg] bg-[#ea4335]" />
        <i className="absolute right-[3px] top-1 h-[4px] w-[11px] -rotate-[36deg] bg-[#fbbc04]" />
      </span>
    );
  }
  return (
    <span title="Outlook" aria-label="Outlook" className="relative grid h-5 w-6 place-items-center rounded-sm bg-[#1473e6] text-[8px] font-bold text-white">
      O<i className="absolute -right-1 top-1 h-3 w-3 rounded-sm bg-[#0a5fc1]" />
    </span>
  );
}

function InboxHeader({ search, setSearch, refresh }: { search: string; setSearch: (value: string) => void; refresh: () => void }) {
  return (
    <header className="flex min-h-[105px] flex-wrap items-start gap-4 border-b border-[#e7ebf2] px-7 py-6">
      <div>
        <h1 className="text-[27px] font-extrabold leading-none tracking-tight text-[#10142f]">Inbox</h1>
        <p className="mt-3 text-[13px] text-[#42527b]">Manage and monitor all incoming emails from your connected accounts.</p>
      </div>
      <div className="ml-auto flex items-center gap-3">
        <label className="relative w-[244px]">
          <Search size={15} className="absolute left-3 top-3 text-[#7a86a4]" />
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search emails…" className="h-10 w-full rounded-lg border border-[#dfe5ef] bg-white pl-9 pr-12 text-[12px] outline-none placeholder:text-[#65718e] focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10" />
          <kbd className="absolute right-2 top-2 rounded-md bg-slate-50 px-2 py-1 text-[10px] text-[#65718e]">⌘ K</kbd>
        </label>
        <button type="button" className="inline-flex h-10 items-center gap-2 rounded-lg border border-[#dfe5ef] bg-white px-4 text-[12px] font-semibold text-[#263451]">
          <Inbox size={15} /> All Accounts <ChevronDown size={14} />
        </button>
        <IconButton label="Filter inbox"><Filter size={16} /></IconButton>
        <IconButton label="Refresh inbox" onClick={refresh}><RefreshCw size={16} /></IconButton>
        <button type="button" aria-label="Notifications" className="relative grid h-9 w-9 place-items-center rounded-lg border border-[#e1e6ef] bg-white text-[#506087]">
          <Bell size={17} /><span className="absolute right-1 top-1 grid h-4 w-4 place-items-center rounded-full bg-rose-500 text-[8px] font-bold text-white">6</span>
        </button>
      </div>
    </header>
  );
}

function MailboxSidebar({ active, setActive, compose, total, unread }: { active: string; setActive: (value: string) => void; compose: () => void; total:number; unread:number }) {
  return (
    <aside className="min-h-0 overflow-y-auto rounded-xl border border-[#e1e6ef] bg-white px-3 py-4 shadow-sm">
      <button onClick={compose} className="flex h-10 w-full items-center rounded-lg bg-gradient-to-r from-[#1767ef] to-[#5b2be9] text-[13px] font-semibold text-white shadow-lg shadow-indigo-500/15">
        <span className="flex flex-1 items-center justify-center gap-3"><Pencil size={15} /> Compose</span>
        <span className="grid h-full w-9 place-items-center border-l border-white/15"><ChevronDown size={14} /></span>
      </button>
      <nav className="mt-3 space-y-0.5">
        {folders.map(({ label, icon: Icon }) => {
          const count=label==="All Inboxes"?total:label==="Unread"?unread:0;
          return (
          <button key={label} onClick={() => setActive(label)} className={`flex h-9 w-full items-center gap-3 rounded-md px-2.5 text-[12px] transition ${active === label ? "bg-indigo-50 font-semibold text-indigo-700" : "text-[#344366] hover:bg-slate-50"}`}>
            <Icon size={15} /><span>{label}</span>{label === "Unread" && <i className="h-1.5 w-1.5 rounded-full bg-blue-600" />}{count && <span className="ml-auto text-[10px] text-[#596991]">{count}</span>}
          </button>
        )})}
      </nav>
      <p className="mb-2 mt-5 px-2 text-[10px] font-bold tracking-[.12em] text-[#667392]">SMART VIEWS</p>
      <nav className="space-y-0.5">
        {smartViews.map(({ label, icon: Icon }) => <button key={label} onClick={() => setActive(label)} className={`flex h-9 w-full items-center gap-3 rounded-md px-2.5 text-[12px] ${active === label ? "bg-indigo-50 font-semibold text-indigo-700" : "text-[#344366] hover:bg-slate-50"}`}><Icon size={15} />{label}</button>)}
      </nav>
      <p className="mb-2 mt-5 px-2 text-[10px] font-bold tracking-[.12em] text-[#667392]">LABELS</p>
      <nav className="space-y-0.5">
        {labels.map(([label, color]) => <button key={label} onClick={() => setActive(label)} className={`flex h-9 w-full items-center gap-3 rounded-md px-2.5 text-[12px] ${active === label ? "bg-indigo-50 font-semibold text-indigo-700" : "text-[#344366] hover:bg-slate-50"}`}><i className={`h-2.5 w-2.5 rounded-full ${color}`} />{label}</button>)}
        <button className="flex h-9 w-full items-center gap-3 px-2.5 text-[12px] font-medium text-blue-600"><Plus size={15} />Create Label</button>
      </nav>
    </aside>
  );
}

function MailToolbar({ all, selectedCount, toggleAll, refresh, shown, total }: { all: boolean; selectedCount: number; toggleAll: () => void; refresh: () => void; shown:number; total:number }) {
  return (
    <div className="flex h-[64px] items-center gap-3 border-b border-[#e1e6ef] px-3">
      <button onClick={toggleAll} aria-label="Select all emails" className="flex h-9 items-center gap-3 rounded-lg border border-[#e1e6ef] px-3 text-[#5f6d8c]">
        <span className={`grid h-4 w-4 place-items-center rounded border ${all ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-300"}`}>{all && <Check size={11} />}</span><ChevronDown size={13} />
      </button>
      <IconButton label="Refresh list" onClick={refresh}><RefreshCw size={15} /></IconButton>
      {selectedCount ? <span className="text-[12px] font-semibold text-indigo-600">{selectedCount} selected</span> : <span className="ml-3 text-[12px] font-semibold text-[#42527b]">{shown?`1–${shown}`:"0"} of {total}</span>}
      <div className="ml-auto flex items-center gap-2 text-[12px] text-[#42527b]">
        <button aria-label="Previous page"><ChevronLeft size={15} /></button>
        <button className="grid h-8 w-8 place-items-center rounded-md border border-indigo-200 bg-indigo-50 font-semibold text-indigo-600">1</button>
        <button className="grid h-8 w-8 place-items-center">2</button><button className="grid h-8 w-8 place-items-center">3</button><span>…</span><button className="grid h-8 w-8 place-items-center">25</button>
        <button aria-label="Next page"><ChevronRight size={15} /></button>
        <IconButton label="Table settings"><Settings size={15} /></IconButton>
      </div>
    </div>
  );
}

function MailTable({ mail, selected, setSelected, toggleStar, openMail }: { mail: MailItem[]; selected: Set<string>; setSelected: (value: Set<string>) => void; toggleStar: (id: string) => void; openMail: (id: string) => void }) {
  function toggle(id: string) {
    const next = new Set(selected);
    next.has(id) ? next.delete(id) : next.add(id);
    setSelected(next);
  }
  return (
    <div className="min-w-[860px]">
      <div className="grid h-[46px] grid-cols-[26px_34px_176px_210px_minmax(270px,1fr)_76px_94px_30px] items-center border-b border-[#e1e6ef] px-3 text-[11px] font-semibold text-[#526181]">
        <span /><Star size={14} className="text-slate-300" /><span>From</span><span>Subject</span><span>Preview</span><span>Account</span><span>Received ↓</span><span />
      </div>
      {mail.map((item) => (
        <div key={item.id} className={`grid h-[78px] cursor-pointer grid-cols-[26px_34px_176px_210px_minmax(270px,1fr)_76px_94px_30px] items-center border-b border-[#e7ebf2] px-3 transition hover:bg-slate-50 ${item.unread ? "bg-blue-50/[.16]" : "bg-white"}`} onDoubleClick={() => openMail(item.id)}>
          <input type="checkbox" checked={selected.has(item.id)} onChange={() => toggle(item.id)} aria-label={`Select ${item.subject}`} className="h-4 w-4 rounded border-slate-300 accent-indigo-600" />
          <button onClick={() => toggleStar(item.id)} aria-label={`${item.starred ? "Unstar" : "Star"} ${item.subject}`}><Star size={15} className={item.starred ? "fill-amber-400 text-amber-400" : "text-slate-300"} /></button>
          <button onClick={() => openMail(item.id)} className="flex min-w-0 items-center gap-3 text-left">
            <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-[11px] font-semibold ${item.color}`}>{item.initials}</span>
            <span className={`truncate text-[12px] ${item.unread ? "font-bold text-[#10142f]" : "font-semibold text-[#263451]"}`}>{item.sender}</span>
          </button>
          <button onClick={() => openMail(item.id)} className={`truncate pr-4 text-left text-[12px] ${item.unread ? "font-bold text-[#10142f]" : "font-semibold text-[#263451]"}`}>{item.subject}</button>
          <button onClick={() => openMail(item.id)} className="truncate pr-4 text-left text-[11px] text-[#4d5d82]">{item.preview}</button>
          <ProviderIcon provider={item.provider} />
          <span className="flex items-center gap-3 whitespace-nowrap text-[11px] font-medium text-[#526181]">{item.received}{item.attachment && <Paperclip size={13} />}</span>
          <button aria-label={`More actions for ${item.subject}`} className="text-[#41527a]"><MoreHorizontal size={16} /></button>
        </div>
      ))}
    </div>
  );
}

function ComposeModal({ close }: { close: () => void }) {
  return (
    <div className="fixed inset-0 z-[80] grid place-items-center bg-slate-950/30 p-4" role="dialog" aria-modal="true" aria-labelledby="compose-title">
      <form onSubmit={(event: FormEvent) => { event.preventDefault(); close(); }} className="w-full max-w-2xl rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between"><h2 id="compose-title" className="text-xl font-bold">Compose Email</h2><button type="button" onClick={close} aria-label="Close compose"><X size={20} /></button></div>
        <div className="mt-5 grid gap-3">
          <select aria-label="From account" className="field"><option>Gmail account</option><option>Outlook account</option></select>
          <input aria-label="To" placeholder="To" className="field" /><input aria-label="Subject" placeholder="Subject" className="field" />
          <textarea aria-label="Message" placeholder="Write your message…" className="field min-h-52 resize-none" />
        </div>
        <div className="mt-5 flex items-center gap-3"><button type="button" className="button-secondary"><Paperclip size={16} />Attach</button><button type="button" className="button-secondary">Save Draft</button><button className="button ml-auto"><Send size={16} />Send</button></div>
      </form>
    </div>
  );
}

export default function InboxPage() {
  const router = useRouter();
  const [mail, setMail] = useState(initialMail);
  const [search, setSearch] = useState("");
  const [active, setActive] = useState("All Inboxes");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [compose, setCompose] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [syncWarning,setSyncWarning]=useState<string|null>(null);
  const [total,setTotal]=useState(0);
  const visible = useMemo(() => mail.filter((item) => `${item.sender} ${item.subject} ${item.preview}`.toLowerCase().includes(search.toLowerCase()) && (active !== "Unread" || item.unread) && (active !== "Starred" || item.starred)), [mail, search, active]);
  const all = visible.length > 0 && visible.every((item) => selected.has(item.id));

  const refresh = async () => {
    try {
      setLoading(true);
      setError(null);
      try { await api("/email/sync", { method: "POST" }); setSyncWarning(null); }
      catch (syncError) { setSyncWarning(syncError instanceof Error?syncError.message:"Inbox synchronization failed."); }
      const data = await api<Page<EmailThread>>("/email/threads?page=1&page_size=100");
      setMail(data.items.map(toMailItem));
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load inbox messages");
      setMail([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  const toggleAll = () => setSelected(all ? new Set() : new Set(visible.map((item) => item.id)));
  const toggleStar = (id: string) => setMail((current) => current.map((item) => item.id === id ? { ...item, starred: !item.starred } : item));
  const openMail = (id: string) => router.push(`/inbox/${id}`);

  return (
    <div className="-m-4 min-h-[calc(100vh-2px)] bg-[#f8fafc] text-[#10142f] sm:-m-6 lg:-m-8">
      <InboxHeader search={search} setSearch={setSearch} refresh={refresh} />
      <div className="grid h-[calc(100vh-107px)] min-h-[680px] grid-cols-1 gap-3 p-3 lg:grid-cols-[204px_minmax(0,1fr)]">
        <MailboxSidebar active={active} setActive={setActive} compose={() => setCompose(true)} total={total} unread={mail.filter(item=>item.unread).length}/>
        <section className="min-h-0 overflow-auto rounded-xl border border-[#e1e6ef] bg-white shadow-sm">
          <MailToolbar all={all} selectedCount={selected.size} toggleAll={toggleAll} refresh={() => { void refresh(); }} shown={visible.length} total={total}/>
          {syncWarning&&<div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">{syncWarning}</div>}
          {loading ? (
            <div className="grid h-96 place-items-center text-sm text-slate-500">Loading connected inbox…</div>
          ) : error ? (
            <div className="grid h-96 place-items-center px-6 text-center text-sm text-slate-500">{error}</div>
          ) : visible.length ? (
            <MailTable mail={visible} selected={selected} setSelected={setSelected} toggleStar={toggleStar} openMail={openMail} />
          ) : (
            <div className="grid h-96 place-items-center text-sm text-slate-500">No emails match this view.</div>
          )}
        </section>
      </div>
      {compose && <ComposeModal close={() => setCompose(false)} />}
    </div>
  );
}
