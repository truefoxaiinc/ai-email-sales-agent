"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Bell, CalendarDays, ChevronDown, Plus, RefreshCw } from "lucide-react";
import { AIInsightsCard, AutomationPerformanceCard, EmailPerformanceChart, MetricCard, QuotesOverviewChart, RecentEmailActivity, RecentQuoteActivity, type EmailActivityPoint } from "@/components/dashboard-widgets";
import { api } from "@/services/api-client";
import type { Customer, DashboardSummary, EmailThread, Page, Quote } from "@/types/api";

export default function DashboardPage() {
  const [dateOpen,setDateOpen]=useState(false); const [refreshing,setRefreshing]=useState(false);
  const [summary,setSummary]=useState<DashboardSummary|null>(null); const [error,setError]=useState("");
  const [threads,setThreads]=useState<EmailThread[]>([]);const [quotes,setQuotes]=useState<Quote[]>([]);const [customers,setCustomers]=useState<Customer[]>([]);
  const refresh=useCallback(async()=>{setRefreshing(true);try{const [summaryData,threadPage,quotePage,customerPage]=await Promise.all([api<DashboardSummary>("/dashboard/summary"),api<Page<EmailThread>>("/email/threads?page=1&page_size=100"),api<Page<Quote>>("/quotes?page=1&page_size=100"),api<Page<Customer>>("/customers?page=1&page_size=100")]);setSummary(summaryData);setThreads(threadPage.items);setQuotes(quotePage.items);setCustomers(customerPage.items);setError("");}catch(reason){setError(reason instanceof Error?reason.message:"Unable to load dashboard.");}finally{setRefreshing(false);}},[]);
  useEffect(()=>{void refresh();},[refresh]);
  const acceptedValue=new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:0}).format(summary?.approved_quote_value??0);
  const initials=summary?.current_user.full_name.split(" ").map(part=>part[0]).join("").slice(0,2).toUpperCase()||"U";
  const emailActivity:EmailActivityPoint[]=Array.from({length:7},(_,index)=>{const day=new Date();day.setDate(day.getDate()-(6-index));const key=day.toISOString().slice(0,10);return {date:day.toLocaleDateString("en-US",{month:"short",day:"numeric"}),received:threads.filter(thread=>thread.last_message_at.slice(0,10)===key).length};});
  const statusConfig=[["Draft","draft","#94A3B8"],["Pending","awaiting_approval","#F59E0B"],["Approved","approved","#16A34A"],["Sent","sent","#2563EB"],["Expired","expired","#EF4444"]] as const;
  const quoteStatuses=statusConfig.map(([name,status,color])=>({name,value:quotes.filter(quote=>quote.status===status).length,color}));
  const customerNames=new Map(customers.map(customer=>[customer.id,customer.company_name]));
  const recentEmailRows=threads.slice(0,5).map(thread=>({id:thread.id,sender:thread.participant_emails[0]??"Unknown sender",subject:thread.subject,status:thread.unread?"Needs Reply":"Read",time:new Date(thread.last_message_at).toLocaleString()}));
  const recentQuoteRows=quotes.slice(0,5).map(quote=>({id:quote.id,customer:(quote.customer_id&&customerNames.get(quote.customer_id))||"Unassigned customer",status:quote.status,total:new Intl.NumberFormat("en-US",{style:"currency",currency:quote.currency}).format(Number(quote.grand_total)),time:new Date(quote.updated_at).toLocaleString()}));
  return <div className="space-y-5 text-[#0F172A]">
    <header className="flex flex-wrap items-start justify-between gap-4"><div><h1 className="text-3xl font-bold tracking-tight">Dashboard ðŸ‘‹</h1><p className="mt-3 text-sm text-[#64748B]">Here&apos;s what&apos;s happening with your emails and quotations today.</p></div><div className="flex flex-wrap items-center gap-2">
      <div className="relative"><button aria-expanded={dateOpen} onClick={()=>setDateOpen(v=>!v)} className="flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-xs font-semibold shadow-sm"><CalendarDays size={16}/> Last 7 days <ChevronDown size={14}/></button>{dateOpen&&<div className="absolute right-0 z-20 mt-2 w-48 rounded-xl border border-slate-200 bg-white p-2 text-xs shadow-xl"><button className="w-full rounded-lg p-2 text-left hover:bg-slate-50" onClick={()=>setDateOpen(false)}>Last 7 days</button><button className="w-full rounded-lg p-2 text-left hover:bg-slate-50" onClick={()=>setDateOpen(false)}>Last 30 days</button></div>}</div>
      <button onClick={refresh} title="Refresh dashboard" aria-label="Refresh dashboard" className="grid h-10 w-10 place-items-center rounded-xl border border-slate-200 bg-white shadow-sm hover:bg-slate-50"><RefreshCw size={17} className={refreshing?"animate-spin":""}/></button>
      <button title="Notifications" aria-label="Notifications" className="relative grid h-10 w-10 place-items-center rounded-xl border border-slate-200 bg-white shadow-sm hover:bg-slate-50"><Bell size={17}/>{(summary?.unread_threads??0)>0&&<span className="absolute -right-1 -top-1 grid h-4 w-4 place-items-center rounded-full bg-red-500 text-[9px] font-bold text-white">{summary?.unread_threads}</span>}</button>
      <button className="flex items-center gap-3 rounded-xl px-2 py-1 text-left hover:bg-white"><span className="grid h-10 w-10 place-items-center rounded-full bg-gradient-to-br from-indigo-600 to-violet-500 text-sm font-semibold text-white">{initials}</span><span className="hidden md:block"><strong className="block text-xs">{summary?.current_user.full_name??"Loading…"}</strong><small className="capitalize text-slate-500">{summary?.current_user.role.replaceAll("_"," ")??""}</small></span><ChevronDown size={14}/></button>
      <Link href="/quotations/new" className="flex h-10 items-center rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 text-xs font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:-translate-y-0.5"><Plus size={17} className="mr-2"/> New Quote <ChevronDown size={14} className="ml-3"/></Link>
    </div></header>

    <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-5">
      <MetricCard label="Emails Received" value={String(summary?.total_emails??0)} trend="Live" color="purple" icon="mail"/>
      <MetricCard label="Needs Reply" value={String(summary?.unread_threads??0)} trend="Live" color="orange" icon="message"/>
      <MetricCard label="Active Products" value={String(summary?.active_products??0)} trend="Live" color="blue" icon="zap"/>
      <MetricCard label="Quotes Generated" value={String(summary?.total_quotes??0)} trend="Live" color="green" icon="file"/>
      <MetricCard label="Accepted Quote Value" value={acceptedValue} trend="Live" color="purple" icon="rupee"/>
    </section>
    {error&&<p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">{error}</p>}
    <section className="grid grid-cols-1 gap-4 xl:grid-cols-12"><EmailPerformanceChart data={emailActivity}/><QuotesOverviewChart data={quoteStatuses}/><AutomationPerformanceCard/></section>
    <section className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3"><RecentEmailActivity rows={recentEmailRows}/><RecentQuoteActivity rows={recentQuoteRows}/><AIInsightsCard unread={summary?.unread_threads??0} totalQuotes={summary?.total_quotes??0}/></section>
  </div>;
}


