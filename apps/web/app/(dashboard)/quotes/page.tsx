"use client";
import Link from "next/link"; import {useEffect,useState} from "react";
import {api} from "@/services/api-client"; import type {Page,Quote,QuoteStatus} from "@/types/api";
import {ErrorState,LoadingState} from "@/components/page-state";
export default function QuotesPage(){const [data,setData]=useState<Page<Quote>|null>(null);const [error,setError]=useState("");const [status,setStatus]=useState("");
 useEffect(()=>{api<Page<Quote>>(`/quotes${status?`?status=${status}`:""}`).then(setData).catch(e=>setError(e.message))},[status]);
 if(error)return <ErrorState message={error}/>; if(!data)return <LoadingState/>;
 return <div className="space-y-6"><div><h1 className="text-3xl font-bold">Quotations</h1><p className="text-slate-400">Backend-calculated commercial quotations.</p></div>
 <select aria-label="Quote status" className="field max-w-xs" value={status} onChange={e=>setStatus(e.target.value)}><option value="">All statuses</option>{["draft","awaiting_approval","approved","rejected","expired","sent","cancelled"].map(x=><option key={x}>{x}</option>)}</select>
 <div className="panel overflow-x-auto"><table className="w-full text-left"><thead><tr className="text-slate-400"><th>Quote</th><th>Status</th><th>Version</th><th>Total</th><th>Valid until</th></tr></thead><tbody>{data.items.map(q=><tr className="border-t border-white/10" key={q.id}><td className="py-3"><Link className="text-blue-300" href={`/quotes/${q.id}`}>{q.quote_number}</Link></td><td>{q.status}</td><td>{q.version_number}</td><td>{q.currency} {q.grand_total}</td><td>{q.valid_until}</td></tr>)}</tbody></table>{!data.items.length&&<p className="text-slate-400">No quotations found.</p>}</div></div>}
