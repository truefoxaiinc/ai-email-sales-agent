"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";
import { BookOpen, Bot, LayoutDashboard, Users, Inbox, Zap, FileType2, Link2, FileText, Package, Building2, UserRoundCog, Settings, PanelLeftClose, Menu, X, MailCheck } from "lucide-react";
import { hasSession } from "@/services/api-client";

const groups = [
  { label: "", items: [{href:"/dashboard",label:"Dashboard",icon:LayoutDashboard},{href:"/copilot",label:"Sales Copilot",icon:Bot}] },
  { label: "CUSTOMERS", items: [{href:"/customers",label:"Customers",icon:Users}] },
  { label: "EMAIL", items: [{href:"/inbox",label:"Inbox",icon:Inbox,badge:"12"},{href:"/automations",label:"Automations",icon:Zap},{href:"/templates",label:"Templates",icon:FileType2},{href:"/settings/email",label:"Email Connections",icon:Link2}] },
  { label: "QUOTES", items: [{href:"/quotations",label:"Quotations",icon:FileText},{href:"/products",label:"Products & Services",icon:Package},{href:"/knowledge",label:"Knowledge",icon:BookOpen}] },
  { label: "MANAGEMENT", items: [{href:"/settings/organization",label:"Organization",icon:Building2},{href:"/settings/users",label:"Users & Roles",icon:UserRoundCog},{href:"/settings",label:"Settings",icon:Settings}] },
];

export function AppShell({children}:{children:ReactNode}) {
  const pathname=usePathname(); const router=useRouter(); const [ready,setReady]=useState(false); const [menu,setMenu]=useState(false);
  useEffect(()=>{if(!hasSession())router.replace("/login");else setReady(true);},[router]);
  if(!ready)return <main className="grid min-h-screen place-items-center bg-[#F8FAFC] text-slate-500">Checking your session…</main>;
  return <div className="min-h-screen bg-[#F8FAFC] lg:grid lg:grid-cols-[250px_1fr]">
    {menu&&<button className="fixed inset-0 z-40 bg-slate-950/40 lg:hidden" aria-label="Close navigation" onClick={()=>setMenu(false)}/>}
    <aside className={`fixed inset-y-0 left-0 z-50 flex w-[250px] flex-col border-r border-[#E5E7EB] bg-white transition-transform lg:sticky lg:top-0 lg:h-screen ${menu?"translate-x-0":"-translate-x-full lg:translate-x-0"}`}>
      <div className="flex items-center gap-3 px-5 py-5"><span className="grid h-12 w-12 place-items-center rounded-xl bg-violet-50 text-indigo-600"><Bot size={30}/></span><div><strong className="block text-lg text-[#0F172A]">AI Sales Agent</strong><span className="block text-xs leading-5 text-[#64748B]">Email Automation &amp;<br/>Quote Generation</span></div><button className="ml-auto lg:hidden" onClick={()=>setMenu(false)} aria-label="Close menu"><X size={20}/></button></div>
      <nav className="flex-1 overflow-y-auto px-4 pb-4">{groups.map(group=><div key={group.label||"main"} className="mt-4">{group.label&&<p className="mb-2 px-2 text-[10px] font-bold tracking-[.14em] text-slate-500">{group.label}</p>}<div className="space-y-1">{group.items.map(item=>{const Icon=item.icon;const active=pathname.startsWith(item.href)||(item.href==="/quotations"&&pathname.startsWith("/quotes"));return <Link key={item.href} href={item.href} onClick={()=>setMenu(false)} className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${active?"bg-indigo-50 text-indigo-600":"text-slate-600 hover:bg-slate-50 hover:text-slate-950"}`}><Icon size={19}/><span>{item.label}</span>{"badge" in item&&item.badge&&<span className="ml-auto rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-600">{item.badge}</span>}</Link>})}</div></div>)}</nav>
      <div className="m-4 rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-500 p-4 text-white shadow-lg shadow-indigo-500/15"><div className="flex items-start justify-between"><h3 className="max-w-32 text-sm font-bold leading-5">Boost productivity with Automations</h3><span className="grid h-10 w-10 place-items-center rounded-xl bg-white/15"><MailCheck size={22}/></span></div><p className="mt-3 text-[11px] leading-5 text-indigo-100">Create workflows to save time and never miss an opportunity.</p><Link href="/automations" className="mt-4 flex items-center justify-center rounded-lg border border-white/30 px-3 py-2 text-xs font-semibold hover:bg-white/10">Create Automation <span className="ml-auto">→</span></Link></div>
      <button className="flex items-center gap-3 border-t border-slate-100 px-7 py-4 text-sm text-slate-600" title="Collapse sidebar"><PanelLeftClose size={18}/> Collapse</button>
    </aside>
    <div className="min-w-0"><button className="fixed left-4 top-4 z-30 grid h-10 w-10 place-items-center rounded-xl border bg-white shadow lg:hidden" onClick={()=>setMenu(true)} aria-label="Open navigation"><Menu size={20}/></button><main className="mx-auto max-w-[1600px] p-4 pt-16 sm:p-6 sm:pt-16 lg:p-8">{children}</main></div>
  </div>;
}
