"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity, Bell, Check, CheckCircle2, ChevronRight, CirclePlus, Clock3,
  EllipsisVertical, ExternalLink, Inbox, Link2,
  LockKeyhole, Mail, Plus, RefreshCw, Search, Send, ShieldCheck, UserRoundCheck, X,
} from "lucide-react";

import { api } from "@/services/api-client";
import type { GmailStatus, SyncStats } from "@/types/api";

type Provider = "Gmail" | "Outlook" | "Zoho Mail" | "Custom IMAP";
type Account = {
  id:string; provider:Provider; email:string; date:string; emails:number; folders:number;
  lastSync:string; frequency:string; scopes:string; primary?:boolean; real?:boolean;
};

function relativeTime(value:string|null) {
  if(!value)return "Never";
  const seconds=Math.max(0,Math.floor((Date.now()-new Date(value).getTime())/1000));
  if(seconds<60)return "Just now";
  if(seconds<3600)return `${Math.floor(seconds/60)} min ago`;
  if(seconds<86400)return `${Math.floor(seconds/3600)} hr ago`;
  return `${Math.floor(seconds/86400)} day${seconds<172800?"":"s"} ago`;
}

function ProviderMark({provider}:{provider:Provider}) {
  const config = {
    Gmail:["M","bg-white text-red-500 ring-slate-200"],
    Outlook:["O","bg-blue-600 text-white ring-blue-100"],
    "Zoho Mail":["Z","bg-red-500 text-white ring-red-100"],
    "Custom IMAP":["✉","bg-blue-600 text-white ring-blue-100"],
  } as const;
  const [letter,style]=config[provider];
  return <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl text-sm font-extrabold shadow-sm ring-1 ${style}`} aria-hidden="true">{letter}</span>;
}

function StatCard({icon:Icon,label,value,caption,link,tone}:{icon:typeof Mail;label:string;value:React.ReactNode;caption:string;link:string;tone:string}) {
  return <article className="flex min-h-[150px] flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_8px_30px_rgba(15,23,42,.035)]">
    <div className="flex items-start gap-4"><span className={`grid h-12 w-12 shrink-0 place-items-center rounded-xl ${tone}`}><Icon size={23}/></span><div><p className="text-xs font-medium text-slate-600">{label}</p><div className="mt-1 text-[22px] font-bold tracking-tight text-slate-950">{value}</div><p className="mt-2 text-[11px] text-slate-500">{caption}</p></div></div>
    <button className="mt-auto flex items-center gap-2 pt-4 text-left text-xs font-semibold text-indigo-600 hover:text-indigo-800">{link}<ChevronRight size={14}/></button>
  </article>;
}

function AccountCard({account,syncing,onSync,onDisconnect}:{account:Account;syncing:boolean;onSync:()=>void;onDisconnect:()=>void}) {
  const [menu,setMenu]=useState(false);
  return <article className="relative overflow-visible rounded-xl border border-slate-200 bg-white">
    <div className="flex flex-wrap items-center gap-4 p-4">
      <ProviderMark provider={account.provider}/>
      <div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><strong className="truncate text-xs text-slate-950">{account.email}</strong>{account.primary&&<span className="rounded-md bg-violet-50 px-2 py-1 text-[9px] font-semibold text-violet-600">Primary</span>}</div><p className="mt-1 text-[10px] text-slate-500">{account.provider} <span className="px-1">•</span> Connected on {account.date}</p></div>
      <div className="ml-auto flex items-center gap-2"><span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-[9px] font-semibold text-emerald-600"><i className="h-1.5 w-1.5 rounded-full bg-emerald-500"/>Connected</span><button disabled={syncing} onClick={onSync} className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-indigo-200 px-3 text-[9px] font-semibold text-indigo-600 hover:bg-indigo-50 disabled:opacity-50"><RefreshCw size={12} className={syncing?"animate-spin":""}/>{syncing?"Syncing":"Sync Now"}</button><button onClick={()=>setMenu(value=>!value)} className="grid h-8 w-8 place-items-center rounded-lg border border-slate-200 text-slate-500" aria-label={`Manage ${account.email}`}><EllipsisVertical size={14}/></button></div>
    </div>
    {menu&&<div className="absolute right-3 top-14 z-20 w-44 rounded-xl border border-slate-200 bg-white p-1.5 text-[11px] shadow-xl"><button className="w-full rounded-lg px-3 py-2 text-left hover:bg-slate-50">View account details</button><button className="w-full rounded-lg px-3 py-2 text-left hover:bg-slate-50">Change sync frequency</button><button className="w-full rounded-lg px-3 py-2 text-left hover:bg-slate-50">Pause synchronization</button><button onClick={onDisconnect} className="w-full rounded-lg px-3 py-2 text-left text-rose-600 hover:bg-rose-50">{account.real?"Disconnect account":"Remove connection"}</button></div>}
    <div className="grid border-t border-slate-200 bg-slate-50/30 px-4 py-3 text-[9px] sm:grid-cols-5">
      {[["Emails synced",account.emails.toLocaleString()],["Folders synced",String(account.folders)],["Last synced",account.lastSync],["Sync frequency",account.frequency],["Scopes",account.scopes]].map(([label,value],index)=><div key={label} className={`px-3 py-1 ${index?"border-l border-slate-200":""}`}><span className="block text-slate-500">{label}</span><strong className={`mt-1 block text-[10px] ${label==="Last synced"?"text-emerald-600":"text-slate-800"}`}>{label==="Sync frequency"&&<Clock3 size={12} className="mr-1.5 inline"/>}{label==="Scopes"&&<ShieldCheck size={12} className="mr-1.5 inline"/>}{value}</strong></div>)}
    </div>
  </article>;
}

function SideCard({children}:{children:React.ReactNode}) {
  return <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_8px_30px_rgba(15,23,42,.035)]">{children}</section>;
}

function ConnectionDialog({open,onClose,onGmail,gmailConnected}:{open:boolean;onClose:()=>void;onGmail:()=>void;gmailConnected:boolean}) {
  const [provider,setProvider]=useState<Provider|null>(null);
  const [tested,setTested]=useState(false);
  if(!open)return null;
  const providers:Provider[]=["Gmail","Outlook","Zoho Mail","Custom IMAP"];
  return <div className="fixed inset-0 z-[80] grid place-items-center bg-slate-950/35 p-4" role="dialog" aria-modal="true" aria-labelledby="connect-email-title" onMouseDown={event=>event.target===event.currentTarget&&onClose()}>
    <section className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
      <div className="flex items-start justify-between"><div><h2 id="connect-email-title" className="text-xl font-bold">Connect Email Account</h2><p className="mt-1 text-sm text-slate-500">Choose a provider to securely connect your business inbox.</p></div><button onClick={onClose} aria-label="Close connection dialog" className="rounded-lg p-2 hover:bg-slate-100"><X size={18}/></button></div>
      {!provider?<div className="mt-6 grid gap-3 sm:grid-cols-2">{providers.map(item=>{const isConnected=item==="Gmail"&&gmailConnected;return <button key={item} onClick={()=>setProvider(item)} className="flex items-center gap-4 rounded-xl border border-slate-200 p-4 text-left transition hover:border-indigo-300 hover:bg-indigo-50/30"><ProviderMark provider={item}/><span><strong className="block text-sm">{item}</strong><small className={`mt-1 block font-semibold ${isConnected?"text-emerald-600":"text-slate-500"}`}>{isConnected?"Connected":"Not connected"}</small></span><ChevronRight size={16} className="ml-auto text-slate-400"/></button>})}</div>:<>
        <button onClick={()=>setProvider(null)} className="mt-5 text-xs font-semibold text-indigo-600">← Choose another provider</button>
        {provider!=="Custom IMAP"?<div className="mt-5 rounded-xl border border-slate-200 p-5"><div className="flex items-center gap-3"><ProviderMark provider={provider}/><div><h3 className="font-bold">Continue with {provider}</h3><p className="text-xs text-slate-500">You will be redirected to the provider&apos;s secure authorization page.</p></div></div><div className="mt-5 space-y-2 rounded-xl bg-slate-50 p-4 text-xs text-slate-600"><p className="flex gap-2"><Check size={14} className="text-emerald-600"/>Read business email required for synchronization</p><p className="flex gap-2"><Check size={14} className="text-emerald-600"/>Create and send email only after explicit approval</p><p className="flex gap-2"><LockKeyhole size={14} className="text-indigo-600"/>Your provider password is never requested or stored</p></div><button onClick={provider==="Gmail"?onGmail:()=>setTested(true)} className="mt-5 w-full rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 py-3 text-sm font-semibold text-white">{tested?"Provider connection is not enabled in this environment":`Continue to ${provider}`}</button></div>:
        <form onSubmit={(event:FormEvent)=>{event.preventDefault();setTested(true);}} className="mt-5 grid gap-4 sm:grid-cols-2">{[["Email address","email"],["IMAP host","text"],["IMAP port","number"],["SMTP host","text"],["SMTP port","number"],["Username","text"],["App password","password"]].map(([label,type],index)=><label key={label} className={index===6?"sm:col-span-2":""}><span className="mb-1.5 block text-xs font-semibold">{label}</span><input required type={type} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10"/></label>)}<label className="flex items-center gap-2 text-xs font-semibold sm:col-span-2"><input type="checkbox" defaultChecked/> Use SSL/TLS</label><div className="flex gap-2 sm:col-span-2"><button type="button" onClick={()=>setTested(true)} className="flex-1 rounded-xl border border-slate-200 py-3 text-xs font-semibold">Test Connection</button><button className="flex-1 rounded-xl bg-indigo-600 py-3 text-xs font-semibold text-white">Connect Account</button></div>{tested&&<p className="text-xs text-emerald-600 sm:col-span-2">Connection details accepted for this UI preview. No password was stored.</p>}</form>}
      </>}
    </section>
  </div>;
}

export default function EmailSettingsPage() {
  const [status,setStatus]=useState<GmailStatus|null>(null);
  const [error,setError]=useState("");
  const [search,setSearch]=useState("");
  const [syncing,setSyncing]=useState<string|null>(null);
  const [stats,setStats]=useState<SyncStats|null>(null);
  const [modal,setModal]=useState(false);
  const [toast,setToast]=useState("");
  const load=useCallback(()=>api<GmailStatus>("/integrations/gmail/status").then(result=>{setStatus(result);setError("");}).catch(reason=>setError(reason instanceof Error?reason.message:"Unable to load email connection.")),[]);
  useEffect(()=>{const oauthError=new URLSearchParams(window.location.search).get("error");if(oauthError)setError(oauthError);void load();},[load]);
  async function connectGmail(){setError("");try{const result=await api<{authorization_url:string}>("/integrations/gmail/connect");window.location.assign(result.authorization_url);}catch(reason){setError(reason instanceof Error?reason.message:"Unable to begin Gmail connection.");}}
  async function sync(id:string){setSyncing(id);setError("");try{const result=await api<SyncStats>("/email/sync",{method:"POST"});setStats(result);setToast(`Sync completed: ${result.created} created, ${result.updated} updated.`);await load();}catch(reason){setError(reason instanceof Error?reason.message:"Synchronization failed.");}finally{setSyncing(null);}}
  async function disconnect(account:Account){if(!confirm(`Disconnect ${account.email}? Synchronized messages will remain in the workspace.`))return;try{await api("/integrations/gmail/disconnect",{method:"POST"});setToast("Gmail account disconnected.");await load();}catch(reason){setError(reason instanceof Error?reason.message:"Unable to disconnect Gmail.");}}
  const gmail:Account|null=status?.connected&&status.email_address?{id:"gmail",provider:"Gmail",email:status.email_address,date:"Connected account",emails:stats?.fetched??0,folders:0,lastSync:relativeTime(status.last_synced_at),frequency:"On demand / worker",scopes:status.scopes.join(", ")||"Provider scopes",primary:true,real:true}:null;
  const accounts=useMemo(()=>[...(gmail?[gmail]:[])].filter(account=>`${account.email} ${account.provider}`.toLowerCase().includes(search.toLowerCase())),[gmail,search]);
  const connected=status?.connected??false;
  const healthRows=[
    ["Gmail API","M",connected?"Connected":"Not connected",connected],
    ["Microsoft Graph API","O","Not connected",false],
    ["IMAP/SMTP Service","I","Not connected",false],
    ["Email Sync Service","S",connected?"Ready":"Unavailable",connected],
  ] as const;
  const recentActivity=stats
    ? [[RefreshCw,"Gmail synchronization completed",relativeTime(status?.last_synced_at??null)],[Mail,`${stats.created} new messages created`,relativeTime(status?.last_synced_at??null)]] as const
    : [];

  if(!status&&!error)return <div className="grid min-h-[60vh] place-items-center text-sm text-slate-500"><RefreshCw className="mb-3 animate-spin"/>Loading email connections…</div>;
  return <div className="space-y-4 text-slate-950">
    <header className="flex flex-wrap items-start justify-between gap-4"><div><h1 className="text-[27px] font-bold tracking-tight">Email Connections</h1><p className="mt-1 text-sm text-slate-500">Connect and manage your email accounts for automated communication.</p></div><div className="flex w-full flex-wrap gap-3 xl:w-auto"><label className="relative min-w-64 flex-1 xl:w-72"><Search size={16} className="absolute left-3 top-3 text-slate-400"/><input value={search} onChange={event=>setSearch(event.target.value)} className="h-10 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-12 text-xs outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10" placeholder="Search accounts, domains…"/><kbd className="absolute right-3 top-2 rounded border border-slate-200 px-1.5 py-0.5 text-[10px] text-slate-500">⌘ K</kbd></label><button className="relative grid h-10 w-10 place-items-center rounded-xl border border-slate-200 bg-white"><Bell size={17}/><span className="absolute -right-1 -top-1 grid h-4 w-4 place-items-center rounded-full bg-rose-500 text-[9px] text-white">5</span></button><button onClick={()=>setModal(true)} className="inline-flex h-10 items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 text-xs font-semibold text-white shadow-lg shadow-indigo-500/20"><Plus size={16}/> Connect Email Account</button></div></header>
    {error&&<div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">{error}</div>}
    {toast&&<div className="flex items-center rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-700"><CheckCircle2 size={15} className="mr-2"/>{toast}<button className="ml-auto" onClick={()=>setToast("")} aria-label="Dismiss"><X size={14}/></button></div>}

    <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
      <StatCard icon={Mail} label="Connected Accounts" value={gmail?1:0} caption="Active email accounts" link="View all accounts" tone="bg-violet-50 text-violet-600"/>
      <StatCard icon={RefreshCw} label="Last Sync" value={gmail?relativeTime(status?.last_synced_at??null):"Never"} caption={connected?"All accounts are up to date":"Connect Gmail to synchronize"} link="View sync logs" tone="bg-emerald-50 text-emerald-600"/>
      <StatCard icon={Inbox} label="Last Sync Fetched" value={stats?.fetched??0} caption="Messages reported by the last sync" link="View activity" tone="bg-orange-50 text-orange-500"/>
      <StatCard icon={Send} label="Messages Created" value={stats?.created??0} caption="New messages from the last sync" link="View inbox" tone="bg-blue-50 text-blue-600"/>
      <StatCard icon={Activity} label="Health Status" value={<span className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-sm ${connected?"bg-emerald-50 text-emerald-700":"bg-amber-50 text-amber-700"}`}>{connected?"Connected":"Not connected"} <CheckCircle2 size={14}/></span>} caption={connected?"Gmail API connection is active":"Connect Gmail to enable synchronization"} link="View health details" tone="bg-violet-50 text-violet-600"/>
    </section>

    <section className="grid items-start gap-4 xl:grid-cols-[minmax(0,1.8fr)_minmax(340px,.95fr)]">
      <section className="rounded-2xl border border-slate-200 bg-white p-3 shadow-[0_8px_30px_rgba(15,23,42,.035)]">
        <div className="flex flex-wrap items-center gap-3 px-1 pb-4"><div><h2 className="text-sm font-bold">Connected Accounts</h2><p className="mt-1 text-[11px] text-slate-500">Manage your connected email accounts and synchronization settings.</p></div><button onClick={()=>sync("all")} disabled={Boolean(syncing)||!connected} className="ml-auto inline-flex h-8 items-center gap-2 rounded-lg border border-indigo-200 px-3 text-[9px] font-semibold text-indigo-600 disabled:cursor-not-allowed disabled:opacity-50"><RefreshCw size={12} className={syncing==="all"?"animate-spin":""}/>Sync All Now</button><button aria-label="More account actions" className="grid h-8 w-8 place-items-center rounded-lg border border-slate-200"><EllipsisVertical size={14}/></button></div>
        <div className="space-y-2">{accounts.length?accounts.map(account=><AccountCard key={account.id} account={account} syncing={syncing===account.id} onSync={()=>sync(account.id)} onDisconnect={()=>disconnect(account)}/>):<div className="rounded-xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500">No email connections match your search.</div>}</div>
        <button onClick={()=>setModal(true)} className="mt-2 flex w-full items-center gap-3 rounded-xl border border-dashed border-indigo-300 bg-indigo-50/30 p-3 text-left"><span className="grid h-8 w-8 place-items-center rounded-lg border border-indigo-300 text-indigo-600"><CirclePlus size={16}/></span><span><strong className="block text-xs text-indigo-700">Connect Another Email Account</strong><small className="mt-1 block text-[10px] text-slate-500">Add another email account to automate your communication workflow.</small></span></button>
      </section>
      <aside className="space-y-4">
        <SideCard><div className="flex items-start justify-between"><div><h2 className="text-sm font-bold">Connection Health</h2><p className="mt-1 text-[10px] text-slate-500">{connected?"Gmail is connected":"No email provider is connected"}</p></div><span className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-[9px] font-semibold ${connected?"bg-emerald-50 text-emerald-600":"bg-amber-50 text-amber-700"}`}>{connected?"Connected":"Not connected"}</span></div><div className="mt-4 divide-y divide-slate-100">{healthRows.map(([name,icon,label,active])=><div key={name} className="flex items-center py-3 text-[10px]"><span className="mr-3 grid h-7 w-7 place-items-center rounded-lg bg-slate-50 font-bold text-indigo-600">{icon}</span><strong>{name}</strong><span className={`ml-auto font-semibold ${active?"text-emerald-600":"text-slate-500"}`}>{label}</span><span className={`ml-3 h-2 w-2 rounded-full ${active?"bg-emerald-500":"bg-slate-300"}`}/></div>)}</div></SideCard>
        <SideCard><h2 className="text-sm font-bold">Security &amp; Permissions</h2><div className="mt-4 space-y-4">{[[LockKeyhole,"Your data is encrypted","All connections use 256-bit encryption"],[ShieldCheck,"We never store your password","Authentication is handled securely by Google/Microsoft"],[UserRoundCheck,"You’re in control","You can remove access anytime"]].map(([Icon,title,note],index)=><div key={String(title)} className="flex gap-3"><span className={`grid h-8 w-8 shrink-0 place-items-center rounded-lg ${index===2?"bg-emerald-50 text-emerald-600":"bg-indigo-50 text-indigo-600"}`}><Icon size={15}/></span><div><p className="text-[10px] font-semibold">{String(title)}</p><p className="mt-1 text-[9px] text-slate-500">{String(note)}</p></div></div>)}</div></SideCard>
        <SideCard><div className="flex items-center"><h2 className="text-sm font-bold">Recent Activity</h2></div><div className="mt-3 divide-y divide-slate-100">{recentActivity.length?recentActivity.map(([Icon,title,time])=><div key={String(title)} className="flex items-center py-3"><span className="grid h-7 w-7 place-items-center rounded-lg bg-emerald-50 text-emerald-600"><Icon size={13}/></span><strong className="ml-3 text-[9px]">{String(title)}</strong><time className="ml-auto text-[9px] text-slate-500">{String(time)}</time></div>):<p className="py-6 text-center text-[10px] text-slate-500">No synchronization activity yet.</p>}</div></SideCard>
      </aside>
    </section>
    <ConnectionDialog open={modal} onClose={()=>setModal(false)} onGmail={connectGmail} gmailConnected={connected}/>
  </div>;
}
