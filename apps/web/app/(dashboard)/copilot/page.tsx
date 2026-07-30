"use client";


import Link from "next/link";
import { useEffect, useState } from "react";
import { Bot, Plus, RefreshCw } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/page-state";
import { createCopilotSession, listCopilotSessions, type CopilotSessionLink } from "@/services/copilot";
import type { CopilotSession } from "@/types/api";

function queryLinks():CopilotSessionLink {
  if(typeof window==="undefined")return {};
  const query=new URLSearchParams(window.location.search);
  const links:CopilotSessionLink={};
  for(const key of ["customer_id","email_thread_id","sales_requirement_id","quotation_id"] as const){
    const value=query.get(key);if(value)links[key]=value;
  }
  return links;
}

export default function CopilotDashboardPage(){
  const [sessions,setSessions]=useState<CopilotSession[]|null>(null);const [error,setError]=useState("");const [busy,setBusy]=useState(false);const [links,setLinks]=useState<CopilotSessionLink>({});
  async function load(){setError("");try{setSessions(await listCopilotSessions());}catch(reason){setError(reason instanceof Error?reason.message:"Unable to load Copilot sessions.");}}
  useEffect(()=>{setLinks(queryLinks());load();},[]);
  async function createLinked(){setBusy(true);setError("");try{const session=await createCopilotSession("Sales Copilot review",links);window.location.assign(`/copilot/${session.id}`);}catch(reason){setError(reason instanceof Error?reason.message:"Unable to create session.");}finally{setBusy(false);}}
  if(!sessions&&!error)return <LoadingState/>;
  const linked=Object.keys(links).length>0;
  return <div className="space-y-6"><header className="flex flex-wrap items-center gap-4"><span className="grid h-12 w-12 place-items-center rounded-xl bg-indigo-50 text-indigo-700"><Bot size={24}/></span><div><p className="text-xs font-bold uppercase tracking-[.14em] text-indigo-600">Human-supervised workspace</p><h1 className="page-title mt-1">Sales Copilot</h1><p className="muted mt-1 text-sm">Review evidence, recommendations, and confirmed actions.</p></div><button onClick={load} className="button-secondary ml-auto" aria-label="Refresh Copilot sessions"><RefreshCw size={16}/>Refresh</button>{linked&&<button onClick={createLinked} disabled={busy} className="button"><Plus size={16}/>{busy?"Creating…":"Create linked session"}</button>}</header>{linked&&<div className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-sm text-indigo-800">A linked business record was supplied. Creating the session is still an explicit user action.</div>}{error&&<ErrorState message={error}/>} {!error&&sessions?.length===0&&<EmptyState message="No Copilot sessions yet. Open Copilot from a customer, email, requirement, or quotation."/>}<div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{sessions?.map(session=><Link key={session.id} href={`/copilot/${session.id}`} className="dashboard-card group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"><div className="flex items-center gap-3"><strong className="min-w-0 flex-1 truncate">{session.title}</strong><span className="rounded-full bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold capitalize text-indigo-700">{session.status.replaceAll("_"," ")}</span></div><p className="mt-3 line-clamp-2 text-sm text-slate-600">{session.objective||"Human review required before any business change."}</p><p className="mt-5 text-xs text-slate-500">Updated {new Date(session.updated_at).toLocaleString()}</p><span className="mt-4 inline-flex text-sm font-semibold text-indigo-700 group-hover:underline">Open review workspace →</span></Link>)}</div></div>;
}
