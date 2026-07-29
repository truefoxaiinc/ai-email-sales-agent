"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ChevronDown, ChevronLeft, ChevronRight, CircleDollarSign, Download,
  Ellipsis, Filter, Mail, Search, SlidersHorizontal, Star, UserRound,
  UserRoundCheck, UsersRound, X,
} from "lucide-react";

import { api } from "@/services/api-client";
import type { Customer, Page, Quote } from "@/types/api";

type DisplayCustomer = Customer & {
  leadScore: number;
  tag: "Enterprise" | "Partner" | "Lead" | "Customer" | "Prospect";
  status: "Active" | "Prospect" | "New" | "Inactive";
  activity: string;
  activityType: string;
  quotes: number;
  spent: number;
  owner: string;
};

const tags: DisplayCustomer["tag"][] = ["Enterprise", "Partner", "Lead", "Customer", "Enterprise", "Lead", "Prospect", "Customer", "Lead", "Partner"];

function enrich(customer: Customer, quotes: Quote[]): DisplayCustomer {
  const customerQuotes=quotes.filter(quote=>quote.customer_id===customer.id);
  return {
    ...customer,
    leadScore: Math.min(100,customerQuotes.length*20),
    tag: customerQuotes.length ? "Customer" : "Prospect",
    status: customer.is_active ? "Active" : "Inactive",
    activity: new Date(customer.updated_at).toLocaleDateString(),
    activityType: "Customer updated",
    quotes: customerQuotes.length,
    spent: customerQuotes.filter(quote=>quote.status==="approved"||quote.status==="sent").reduce((sum,quote)=>sum+Number(quote.grand_total),0),
    owner: "—",
  };
}

function StatCard({ icon: Icon, label, value, trend, tone }: {
  icon: typeof UsersRound; label: string; value: string; trend: string; tone: "indigo" | "green" | "amber" | "blue" | "purple";
}) {
  const tones = {
    indigo: "bg-indigo-50 text-indigo-600", green: "bg-emerald-50 text-emerald-600",
    amber: "bg-amber-50 text-amber-500", blue: "bg-blue-50 text-blue-600", purple: "bg-purple-50 text-purple-600",
  };
  return (
    <article className="flex min-h-[116px] items-start gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_8px_30px_rgba(15,23,42,.035)] transition hover:-translate-y-0.5 hover:shadow-md">
      <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-xl ${tones[tone]}`}><Icon size={23} /></span>
      <div className="min-w-0">
        <p className="text-xs font-medium text-slate-600">{label}</p>
        <p className="mt-1 whitespace-nowrap text-[23px] font-bold tracking-tight text-slate-950">{value}</p>
        <p className="mt-3 whitespace-nowrap text-[11px] text-slate-500"><span className="font-semibold text-emerald-600">↑ {trend}</span> from last 7 days</p>
      </div>
    </article>
  );
}

function StatusBadge({ status }: { status: DisplayCustomer["status"] }) {
  const styles = {
    Active: "bg-emerald-50 text-emerald-600", Prospect: "bg-blue-50 text-blue-600",
    New: "bg-violet-50 text-violet-600", Inactive: "bg-rose-50 text-rose-600",
  };
  return <span className={`inline-flex rounded-lg px-3 py-1 text-[11px] font-semibold ${styles[status]}`}>{status}</span>;
}

function LeadScore({ score }: { score: number }) {
  const color = score >= 70 ? "bg-emerald-50 text-emerald-600" : score >= 48 ? "bg-amber-50 text-amber-600" : "bg-rose-50 text-rose-600";
  const stars = Math.max(1, Math.round(score / 20));
  return (
    <div>
      <span className={`rounded-md px-2 py-1 text-[11px] font-bold ${color}`}>{score}</span>
      <div className="mt-1 flex gap-0.5" aria-label={`${stars} of 5 lead score stars`}>
        {[1, 2, 3, 4, 5].map(value => <Star key={value} size={12} className={value <= stars ? "fill-emerald-500 text-emerald-500" : "text-slate-300"} />)}
      </div>
    </div>
  );
}

function AddCustomerModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [values, setValues] = useState({ company_name: "", customer_code: "", email: "" });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  if (!open) return null;
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!values.company_name.trim() || !values.customer_code.trim()) return setError("Company name and customer code are required.");
    setSaving(true); setError("");
    try {
      await api("/customers", { method: "POST", body: JSON.stringify({ ...values, email: values.email || null, is_active: true }) });
      setValues({ company_name: "", customer_code: "", email: "" }); onCreated(); onClose();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to create customer."); }
    finally { setSaving(false); }
  }
  return (
    <div className="fixed inset-0 z-[70] grid place-items-center bg-slate-950/30 p-4" role="dialog" aria-modal="true" aria-labelledby="add-customer-title" onMouseDown={event => event.target === event.currentTarget && onClose()}>
      <form onSubmit={submit} className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between"><div><h2 id="add-customer-title" className="text-xl font-bold text-slate-950">Add Customer</h2><p className="mt-1 text-sm text-slate-500">Create a customer record for email and quote activities.</p></div><button type="button" onClick={onClose} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" aria-label="Close"><X size={18}/></button></div>
        <div className="mt-6 space-y-4">
          {([["company_name", "Company name"], ["customer_code", "Customer code"], ["email", "Email address"]] as const).map(([name, label]) => <label key={name} className="block"><span className="mb-1.5 block text-sm font-semibold text-slate-700">{label}</span><input type={name === "email" ? "email" : "text"} className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10" value={values[name]} onChange={event => setValues(current => ({...current, [name]: event.target.value}))}/></label>)}
        </div>
        {error && <p className="mt-4 text-sm text-rose-600">{error}</p>}
        <div className="mt-6 flex justify-end gap-2"><button type="button" onClick={onClose} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50">Cancel</button><button disabled={saving} className="rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-500/20 disabled:opacity-60">{saving ? "Creating…" : "Add Customer"}</button></div>
      </form>
    </div>
  );
}

export default function CustomersPage() {
  const [source, setSource] = useState<Page<Customer> | null>(null);
  const [quotes,setQuotes]=useState<Quote[]>([]);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("all");
  const [lead, setLead] = useState("all");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [page, setPage] = useState(1);
  const [modal, setModal] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setError("");
    return Promise.all([api<Page<Customer>>("/customers?page=1&page_size=100"),api<Page<Quote>>("/quotes?page=1&page_size=100")]).then(([customers,quotePage])=>{setSource(customers);setQuotes(quotePage.items);}).catch(reason => setError(reason instanceof Error ? reason.message : "Unable to load customers."));
  }, []);
  useEffect(() => { void load(); }, [load]);

  const customers = useMemo(() => (source?.items ?? []).map(customer=>enrich(customer,quotes)), [source,quotes]);
  const filtered = useMemo(() => customers.filter(customer => {
    const term = search.toLowerCase();
    const matchesSearch = !term || [customer.company_name, customer.email, customer.customer_code].some(value => value?.toLowerCase().includes(term));
    const matchesStatus = status === "all" || customer.status.toLowerCase() === status;
    const matchesLead = lead === "all" || (lead === "high" ? customer.leadScore >= 70 : lead === "medium" ? customer.leadScore >= 50 && customer.leadScore < 70 : customer.leadScore < 50);
    return matchesSearch && matchesStatus && matchesLead;
  }), [customers, search, status, lead]);
  const pageSize = 10;
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const visible = filtered.slice((page - 1) * pageSize, page * pageSize);
  useEffect(() => setPage(1), [search, status, lead]);
  const allVisibleSelected = visible.length > 0 && visible.every(customer => selected.has(customer.id));
  const toggleAll = () => setSelected(current => {
    const next = new Set(current);
    visible.forEach(customer => allVisibleSelected ? next.delete(customer.id) : next.add(customer.id));
    return next;
  });

  return (
    <div className="space-y-4 text-slate-950">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div><div className="flex items-center gap-3"><h1 className="text-[28px] font-bold tracking-tight">Customers</h1><UsersRound size={22} className="text-slate-500"/></div><p className="mt-1 text-sm text-slate-500">Manage all your customers and their communication &amp; quote activities.</p></div>
        <div className="flex w-full flex-wrap items-center gap-3 xl:w-auto">
          <label className="relative min-w-64 flex-1 xl:w-64"><Search className="absolute left-3 top-2.5 text-slate-400" size={17}/><input className="h-10 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-12 text-xs outline-none focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10" placeholder="Search customers…" value={search} onChange={event => setSearch(event.target.value)}/><kbd className="absolute right-3 top-2 rounded border border-slate-200 px-1.5 py-0.5 text-[10px] text-slate-500">⌘K</kbd></label>
          <button className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-xs font-semibold hover:bg-slate-50"><Filter size={16}/> Filters</button>
          <button className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-xs font-semibold hover:bg-slate-50"><Download size={16}/> Import</button>
          <button onClick={() => setModal(true)} className="inline-flex h-10 items-center gap-3 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 text-xs font-semibold text-white shadow-lg shadow-indigo-500/20 hover:brightness-105"><span className="text-lg">+</span> Add Customer <ChevronDown size={14}/></button>
        </div>
      </header>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard icon={UsersRound} label="Total Customers" value={(source?.total ?? 0).toLocaleString()} trend="Live" tone="indigo"/>
        <StatCard icon={UserRoundCheck} label="Active Customers" value={customers.filter(customer => customer.is_active).length.toLocaleString()} trend="Live" tone="green"/>
        <StatCard icon={Star} label="Prospects" value={customers.filter(customer => customer.tag === "Prospect").length.toLocaleString()} trend="Live" tone="amber"/>
        <StatCard icon={Mail} label="Customers With Quotes" value={customers.filter(customer => customer.quotes > 0).length.toLocaleString()} trend="Live" tone="blue"/>
        <StatCard icon={CircleDollarSign} label="Approved Quote Value" value={`₹${customers.reduce((sum, customer) => sum + customer.spent, 0).toLocaleString("en-IN")}`} trend="Live" tone="purple"/>
      </section>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_8px_30px_rgba(15,23,42,.035)]">
        <div className="flex flex-wrap gap-3 border-b border-slate-200 bg-slate-50/40 p-3">
          <label className="relative min-w-64 flex-[2]"><Search className="absolute left-3 top-2.5 text-slate-400" size={16}/><input className="h-10 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-3 text-xs outline-none focus:border-indigo-500" placeholder="Search by name, email, domain…" value={search} onChange={event => setSearch(event.target.value)}/></label>
          <select aria-label="Customer status" className="h-10 min-w-36 flex-1 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold outline-none" value={status} onChange={event => setStatus(event.target.value)}><option value="all">All Status</option><option value="active">Active</option><option value="prospect">Prospect</option><option value="new">New</option><option value="inactive">Inactive</option></select>
          <select aria-label="Customer tags" className="h-10 min-w-36 flex-1 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold outline-none"><option>All Tags</option>{tags.slice(0,5).map(tag => <option key={tag}>{tag}</option>)}</select>
          <select aria-label="Lead score" className="h-10 min-w-40 flex-1 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold outline-none" value={lead} onChange={event => setLead(event.target.value)}><option value="all">All Lead Scores</option><option value="high">High (70+)</option><option value="medium">Medium (50–69)</option><option value="low">Low (&lt;50)</option></select>
          <button className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-xs font-semibold hover:bg-slate-50"><SlidersHorizontal size={15}/> More Filters</button>
          <button onClick={() => {setSearch("");setStatus("all");setLead("all");}} className="ml-auto px-2 text-xs font-semibold text-indigo-600 hover:text-indigo-800">Clear</button>
        </div>

        {error ? <div className="p-10 text-center text-sm text-rose-600">{error}</div> : !source ? <div className="p-10 text-center text-sm text-slate-500">Loading customers…</div> : !visible.length ? <div className="p-10 text-center text-sm text-slate-500">No customers match these filters.</div> : (
          <div className="overflow-x-auto">
            <table className="min-w-[1180px] w-full text-left text-[11px]">
              <thead className="border-b border-slate-200 bg-white text-slate-600"><tr>
                <th className="w-10 px-4 py-3"><input type="checkbox" aria-label="Select all visible customers" checked={allVisibleSelected} onChange={toggleAll}/></th>
                {["Customer","Company","Email","Lead Score","Status","Last Activity","Total Quotes","Total Spent","Owner","Actions"].map(label => <th key={label} className="whitespace-nowrap px-3 py-3 font-semibold">{label}</th>)}
              </tr></thead>
              <tbody className="divide-y divide-slate-100">
                {visible.map((customer, index) => (
                  <tr key={customer.id} className="h-[61px] transition hover:bg-indigo-50/30">
                    <td className="px-4"><input type="checkbox" aria-label={`Select ${customer.company_name}`} checked={selected.has(customer.id)} onChange={() => setSelected(current => {const next=new Set(current);next.has(customer.id)?next.delete(customer.id):next.add(customer.id);return next;})}/></td>
                    <td className="px-3"><Link href={`/customers/${customer.id}`} className="flex items-center gap-3"><span className={`grid h-7 w-7 shrink-0 place-items-center rounded-lg text-[10px] font-bold text-white ${["bg-violet-500","bg-sky-500","bg-indigo-400","bg-emerald-500","bg-amber-500"][index%5]}`}>{customer.company_name.slice(0,2).toUpperCase()}</span><span><strong className="block whitespace-nowrap text-slate-900">{customer.company_name}</strong><small className="mt-0.5 inline-block rounded bg-indigo-50 px-1.5 text-[9px] text-indigo-600">{customer.tag}</small></span></Link></td>
                    <td className="whitespace-nowrap px-3 text-slate-700">{customer.company_name.replace(/ (Corporation|Systems|Solutions|Ltd\.)/,"")}</td>
                    <td className="whitespace-nowrap px-3 text-slate-700">{customer.email ?? "Not provided"}</td>
                    <td className="px-3"><LeadScore score={customer.leadScore}/></td>
                    <td className="px-3"><StatusBadge status={customer.status}/></td>
                    <td className="whitespace-nowrap px-3"><strong className="block text-slate-800">{customer.activity}</strong><span className="mt-1 block text-slate-500">{customer.activityType}</span></td>
                    <td className="px-3 text-center font-medium">{customer.quotes}</td>
                    <td className="whitespace-nowrap px-3 font-semibold">₹{customer.spent.toLocaleString("en-IN")}</td>
                    <td className="px-3"><span className={`grid h-7 w-7 place-items-center rounded-full text-[10px] font-bold text-white ${customer.owner==="MF"?"bg-indigo-600":"bg-amber-400"}`}>{customer.owner}</span></td>
                    <td className="px-3"><button className="rounded-lg border border-slate-200 p-2 hover:bg-slate-50" aria-label={`Actions for ${customer.company_name}`}><Ellipsis size={15}/></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-4 py-3 text-xs text-slate-500">
          <p>Showing {filtered.length ? (page-1)*pageSize+1 : 0} to {Math.min(page*pageSize,filtered.length)} of {filtered.length} customers</p>
          <div className="flex items-center gap-2">
            <button aria-label="Previous page" disabled={page===1} onClick={() => setPage(value=>value-1)} className="grid h-8 w-8 place-items-center rounded-lg border border-slate-200 disabled:opacity-40"><ChevronLeft size={15}/></button>
            {[...Array(Math.min(pages,3))].map((_,index) => <button key={index+1} onClick={()=>setPage(index+1)} className={`grid h-8 w-8 place-items-center rounded-lg border text-xs font-semibold ${page===index+1?"border-indigo-300 bg-indigo-50 text-indigo-600":"border-slate-200"}`}>{index+1}</button>)}
            {pages>3&&<><span>…</span><button onClick={()=>setPage(pages)} className="grid h-8 min-w-8 place-items-center rounded-lg border border-slate-200 px-2">{pages}</button></>}
            <button aria-label="Next page" disabled={page===pages} onClick={() => setPage(value=>value+1)} className="grid h-8 w-8 place-items-center rounded-lg border border-slate-200 disabled:opacity-40"><ChevronRight size={15}/></button>
            <span className="ml-3 rounded-lg border border-slate-200 px-3 py-2">10 / page <ChevronDown size={12} className="ml-2 inline"/></span>
          </div>
        </footer>
      </section>
      <AddCustomerModal open={modal} onClose={()=>setModal(false)} onCreated={load}/>
    </div>
  );
}
