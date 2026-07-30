"use client";

import { useMemo, useState } from "react";
import {
  AlertTriangle, Check, CheckCircle2, ChevronDown, ChevronUp, Clipboard,
  ExternalLink, FileSearch, History, PackageSearch, ShieldCheck, Sparkles, X,
} from "lucide-react";

import {
  acceptCopilotRecommendation,
  applyCopilotRecommendation,
  rejectCopilotRecommendation,
} from "@/services/copilot";
import type {
  CopilotApplyResult, CopilotEvidence, CopilotMissingInformation,
  CopilotProductCandidate, CopilotProductResult, CopilotRecommendation,
  CopilotRequirementAnalysis, CopilotRequirementConflict, CopilotRequirementField, CopilotWorkspace,
} from "@/types/api";

type WorkspaceTab="overview"|"analysis"|"missing"|"products"|"recommendations"|"audit";

export function readable(value:unknown):string {
  if(value===null||value===undefined||value==="")return "Not provided";
  if(typeof value==="string"||typeof value==="number"||typeof value==="boolean")return String(value);
  if(Array.isArray(value))return value.map(readable).join(", ");
  return Object.entries(value as Record<string,unknown>).map(([key,item])=>`${key.replaceAll("_"," ")}: ${readable(item)}`).join("; ");
}

export function safeBusinessValues(value:unknown):string {
  if(value===null||value===undefined||value==="")return "Not provided";
  if(typeof value==="string"||typeof value==="number"||typeof value==="boolean")return String(value);
  if(Array.isArray(value))return value.map(safeBusinessValues).join(", ");
  const entries=Object.entries(value as Record<string,unknown>).filter(([key])=>key!=="id"&&!key.endsWith("_id"));
  return entries.length
    ?entries.map(([key,item])=>`${key.replaceAll("_"," ")}: ${safeBusinessValues(item)}`).join("; ")
    :"No displayable business fields";
}

export function latestRun<T>(workspace:CopilotWorkspace,type:string):T|null {
  const run=workspace.runs.find(item=>item.run_type===type&&item.status.startsWith("completed"));
  return run?(run.structured_output_json as T):null;
}

export function sortedCandidates(result:CopilotProductResult|null):CopilotProductCandidate[] {
  return [...(result?.candidates||[])].sort((a,b)=>b.overall_score-a.overall_score||a.sku.localeCompare(b.sku));
}

export function recommendationAction(
  recommendation:CopilotRecommendation,
  workspace:CopilotWorkspace,
):{action_type:string;affected:string;after:string} {
  if(recommendation.recommendation_type==="product_candidate"){
    const candidate=(recommendation.assumptions_json[0]||{}) as Partial<CopilotProductCandidate>;
    return {
      action_type:workspace.session.quotation_id?"add_quotation_line":"apply_selected_product",
      affected:workspace.session.quotation_id?"Draft quotation lines":"Structured sales requirement",
      after:`Add ${candidate.name||recommendation.title} for human-confirmed quantity`,
    };
  }
  if(recommendation.recommendation_type==="customer_requirement_metadata"){
    return {action_type:"update_customer_requirement_metadata",affected:"Customer requirement metadata",after:recommendation.summary};
  }
  return {action_type:"update_sales_requirement",affected:"Structured sales requirement",after:recommendation.summary};
}

function tone(status:string):string {
  if(status==="applied"||status==="accepted"||status==="confirmed")return "bg-emerald-50 text-emerald-700 border-emerald-200";
  if(status==="rejected"||status==="failed")return "bg-rose-50 text-rose-700 border-rose-200";
  if(status.includes("warning")||status==="ambiguous"||status==="conflicting")return "bg-amber-50 text-amber-700 border-amber-200";
  return "bg-indigo-50 text-indigo-700 border-indigo-200";
}

function Badge({children}:{children:string}) {
  return <span className={`inline-flex rounded-full border px-2.5 py-1 text-[11px] font-semibold capitalize ${tone(children)}`}>{children.replaceAll("_"," ")}</span>;
}

export function EvidenceList({items}:{items:CopilotEvidence[]}) {
  if(!items.length)return <p className="text-sm text-slate-500">No inspectable evidence attached.</p>;
  return <ul className="space-y-3" aria-label="Supporting evidence">{items.map((item,index)=><li key={`${item.source_title}-${index}`} className="rounded-xl border border-slate-200 bg-slate-50 p-4"><div className="flex flex-wrap items-center gap-2"><ShieldCheck size={15} className="text-emerald-600"/><strong className="text-xs">{item.source_title}</strong><span className="text-[11px] capitalize text-slate-500">{item.source_type.replaceAll("_"," ")}</span></div><blockquote className="mt-2 border-l-2 border-indigo-300 pl-3 text-sm leading-6 text-slate-600">{item.supporting_excerpt}</blockquote></li>)}</ul>;
}

export function RequirementFieldCard({field}:{field:CopilotRequirementField}) {
  const [open,setOpen]=useState(false);
  return <article className="rounded-xl border border-slate-200 bg-white">
    <button aria-expanded={open} onClick={()=>setOpen(value=>!value)} className="flex w-full items-center gap-3 p-4 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500">
      <span className="min-w-0 flex-1"><strong className="block capitalize">{field.field_name.replaceAll("_"," ")}</strong><span className="mt-1 block truncate text-sm text-slate-600">{readable(field.normalized_value??field.value)}{field.unit?` ${field.unit}`:""}</span></span>
      <Badge>{field.status}</Badge><span className="text-xs capitalize text-slate-500">{field.confidence_label.replaceAll("_"," ")}</span>{open?<ChevronUp size={17}/>:<ChevronDown size={17}/>}
    </button>
    {open&&<div className="border-t border-slate-100 p-4"><div className="mb-3 flex flex-wrap gap-3 text-xs text-slate-500"><span>{field.evidence.length} evidence item(s)</span>{field.requires_human_confirmation&&<span className="font-semibold text-amber-700">Human confirmation required</span>}</div><EvidenceList items={field.evidence}/>{field.warnings.map(item=><p key={item} className="mt-2 text-xs text-amber-700">{item}</p>)}</div>}
  </article>;
}

export function MissingCard({item}:{item:CopilotMissingInformation}) {
  const [copied,setCopied]=useState(false);
  async function copy(){await navigator.clipboard?.writeText(item.suggested_customer_question);setCopied(true);}
  return <article className="rounded-xl border border-slate-200 bg-white p-4"><div className="flex items-center gap-3"><strong className="capitalize">{item.field_name.replaceAll("_"," ")}</strong><Badge>{item.importance}</Badge></div><p className="mt-3 text-sm text-slate-600">{item.reason}</p><div className="mt-4 rounded-lg bg-slate-50 p-3 text-sm">{item.suggested_customer_question}</div><div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500"><span>Product search: {item.blocks_product_search?"Blocked":"Not blocked"}</span><span>Quotation: {item.blocks_quotation?"Blocked":"Not blocked"}</span><button onClick={copy} className="ml-auto inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 font-semibold text-indigo-700" aria-label={`Copy question for ${item.field_name}`}><Clipboard size={14}/>{copied?"Copied":"Copy question"}</button></div></article>;
}

export function ConflictCard({item}:{item:CopilotRequirementConflict}) {
  return <article className="mt-3 rounded-lg border border-amber-200 bg-white/70 p-3 text-sm text-amber-900">
    <div className="flex flex-wrap items-center gap-2">
      <strong className="capitalize">{item.field_name.replaceAll("_"," ")}</strong>
      {item.requires_human_resolution&&<Badge>Human review required</Badge>}
    </div>
    <dl className="mt-2 grid gap-2 sm:grid-cols-2">
      <div><dt className="text-xs font-semibold text-amber-700">{item.source_a.source_title}</dt><dd>{readable(item.value_a)}</dd></div>
      <div><dt className="text-xs font-semibold text-amber-700">{item.source_b.source_title}</dt><dd>{readable(item.value_b)}</dd></div>
    </dl>
    <p className="mt-2 leading-6">{item.explanation}</p>
  </article>;
}

export function ProductTable({result}:{result:CopilotProductResult|null}) {
  const candidates=sortedCandidates(result);
  if(result?.blocked)return <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800"><strong>Product retrieval blocked</strong><ul className="mt-2 list-disc pl-5">{result.blocking_reasons.map(item=><li key={item}>{item}</li>)}</ul></div>;
  if(!candidates.length)return <p className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">No product candidates are available yet.</p>;
  return <div className="overflow-x-auto rounded-xl border border-slate-200"><table className="w-full min-w-[900px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="p-4">Product</th><th className="p-4">Score</th><th className="p-4">Matches</th><th className="p-4">Missing / unmatched</th><th className="p-4">Confidence</th><th className="p-4">Evidence</th></tr></thead><tbody>{candidates.map(candidate=><tr key={candidate.product_id} className="border-t border-slate-100 align-top"><td className="p-4"><strong>{candidate.name}</strong><span className="mt-1 block text-xs text-slate-500">{candidate.sku}</span><p className="mt-2 max-w-xs text-xs leading-5 text-slate-600">{candidate.compatibility_summary}</p></td><td className="p-4"><strong className="text-lg text-indigo-700">{candidate.overall_score.toFixed(1)}</strong><span className="block text-xs text-slate-500">of 100</span></td><td className="p-4"><ul className="space-y-1 text-xs">{candidate.matching_requirements.map(item=><li key={item} className="text-emerald-700">✓ {item.replaceAll("_"," ")}</li>)}</ul></td><td className="p-4"><ul className="space-y-1 text-xs">{[...candidate.unmatched_requirements,...candidate.missing_information].map(item=><li key={item} className="text-amber-700">• {item.replaceAll("_"," ")}</li>)}</ul>{candidate.technical_warnings.map(item=><p key={item} className="mt-2 max-w-xs text-xs text-rose-600">{item}</p>)}</td><td className="p-4"><Badge>{candidate.confidence}</Badge></td><td className="p-4"><details><summary className="cursor-pointer font-semibold text-indigo-700">{candidate.evidence.length} source(s)</summary><div className="mt-3 w-80"><EvidenceList items={candidate.evidence}/></div></details></td></tr>)}</tbody></table></div>;
}

export function ApplyDialog({recommendation,workspace,onClose,onApplied}:{recommendation:CopilotRecommendation;workspace:CopilotWorkspace;onClose:()=>void;onApplied:(result:CopilotApplyResult)=>void}) {
  const proposal=recommendationAction(recommendation,workspace);
  const [quantity,setQuantity]=useState("1");const [busy,setBusy]=useState(false);const [error,setError]=useState("");
  async function confirmApply(){
    setBusy(true);setError("");
    try{
      const result=await applyCopilotRecommendation(recommendation.id,{
        confirmed:true,
        idempotency_key:globalThis.crypto?.randomUUID?.()||`apply-${Date.now()}`,
        action_type:proposal.action_type,
        ...(recommendation.recommendation_type==="product_candidate"?{quantity}:{}),
        ...(proposal.action_type==="add_quotation_line"&&workspace.session.quotation_id?{target_quote_id:workspace.session.quotation_id}:{}),
      });
      onApplied(result);
    }catch(reason){setError(reason instanceof Error?reason.message:"Unable to apply recommendation.");}
    finally{setBusy(false);}
  }
  return <div className="fixed inset-0 z-[100] grid place-items-center bg-slate-950/45 p-4" role="dialog" aria-modal="true" aria-labelledby="apply-title"><section className="w-full max-w-xl rounded-2xl bg-white p-6 shadow-2xl"><div className="flex items-center"><h2 id="apply-title" className="text-xl font-bold">Apply Recommendation</h2><button onClick={onClose} className="ml-auto rounded-lg p-2 focus-visible:ring-2 focus-visible:ring-indigo-500" aria-label="Close apply confirmation"><X size={19}/></button></div><div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"><strong>Explicit confirmation required</strong><p className="mt-1">This action changes one business record. Nothing is sent or approved automatically.</p></div><dl className="mt-5 grid gap-4 text-sm"><div><dt className="font-semibold text-slate-500">Affected record</dt><dd className="mt-1">{proposal.affected}</dd></div><div><dt className="font-semibold text-slate-500">Before</dt><dd className="mt-1">Current record values, revalidated and locked when you confirm.</dd></div><div><dt className="font-semibold text-slate-500">After</dt><dd className="mt-1">{proposal.after}</dd></div></dl>{recommendation.recommendation_type==="product_candidate"&&<label className="mt-5 block text-sm font-semibold">Confirmed quantity<input aria-label="Confirmed quantity" className="field mt-2" type="number" min="0.0001" value={quantity} onChange={event=>setQuantity(event.target.value)}/></label>}{error&&<p role="alert" className="mt-4 text-sm text-rose-600">{error}</p>}<div className="mt-6 flex justify-end gap-3"><button onClick={onClose} className="button-secondary">Cancel</button><button onClick={confirmApply} disabled={busy||Number(quantity)<=0} className="button">{busy?"Applying…":"Confirm and Apply"}</button></div></section></div>;
}

export function RecommendationCard({item,workspace,onRefresh,onApplied}:{item:CopilotRecommendation;workspace:CopilotWorkspace;onRefresh:()=>void;onApplied:(result:CopilotApplyResult)=>void}) {
  const [busy,setBusy]=useState(false);const [detail,setDetail]=useState(false);const [apply,setApply]=useState(false);const [error,setError]=useState("");
  const proposed=item.recommendation_type==="product_candidate"?readable((item.assumptions_json[0] as Record<string,unknown>|undefined)?.name):item.summary;
  async function accept(){setBusy(true);setError("");try{await acceptCopilotRecommendation(item.id);onRefresh();}catch(reason){setError(reason instanceof Error?reason.message:"Unable to accept.");}finally{setBusy(false);}}
  async function reject(){const reason=window.prompt("Reason for rejecting this recommendation:");if(!reason?.trim())return;setBusy(true);try{await rejectCopilotRecommendation(item.id,reason);onRefresh();}catch(value){setError(value instanceof Error?value.message:"Unable to reject.");}finally{setBusy(false);}}
  return <article className="rounded-xl border border-slate-200 bg-white p-5"><div className="flex flex-wrap items-start gap-3"><div className="min-w-0 flex-1"><h3 className="font-bold">{item.title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{item.summary}</p></div><Badge>{item.status}</Badge></div><dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2"><div><dt className="text-xs font-semibold text-slate-500">Current value</dt><dd className="mt-1">Current linked business record</dd></div><div><dt className="text-xs font-semibold text-slate-500">Suggested value</dt><dd className="mt-1">{proposed}</dd></div><div><dt className="text-xs font-semibold text-slate-500">Confidence</dt><dd className="mt-1 capitalize">{item.confidence_label.replaceAll("_"," ")}</dd></div><div><dt className="text-xs font-semibold text-slate-500">Evidence</dt><dd className="mt-1">{item.evidence_json.length} validated source(s)</dd></div></dl>{item.warnings_json.length>0&&<div className="mt-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">{item.warnings_json.map(readable).join(" • ")}</div>}{error&&<p role="alert" className="mt-3 text-sm text-rose-600">{error}</p>}<div className="mt-5 flex flex-wrap gap-2"><button onClick={()=>setDetail(value=>!value)} className="button-secondary">{detail?"Hide details":"View details"}</button>{item.status==="pending_review"&&<><button disabled={busy} onClick={accept} className="button"><Check size={15}/>Accept</button><button disabled={busy} onClick={reject} className="button-secondary border-rose-200 text-rose-700">Reject</button></>}{item.status==="accepted"&&<button onClick={()=>setApply(true)} className="button"><ExternalLink size={15}/>Apply Recommendation</button>}</div>{detail&&<div className="mt-5 border-t border-slate-100 pt-5"><p className="mb-3 text-sm">{item.rationale}</p><EvidenceList items={item.evidence_json}/></div>}{apply&&<ApplyDialog recommendation={item} workspace={workspace} onClose={()=>setApply(false)} onApplied={result=>{setApply(false);onApplied(result);}}/>}</article>;
}

export function CopilotReviewWorkspace({workspace,onRefresh}:{workspace:CopilotWorkspace;onRefresh:()=>void}) {
  const [tab,setTab]=useState<WorkspaceTab>("overview");const [lastAction,setLastAction]=useState<CopilotApplyResult|null>(null);
  const analysis=latestRun<CopilotRequirementAnalysis>(workspace,"requirement_analysis");
  const products=latestRun<CopilotProductResult>(workspace,"product_retrieval");
  const tabs:Array<[WorkspaceTab,string]>=[["overview","Overview"],["analysis","Requirement analysis"],["missing","Missing information"],["products","Product comparison"],["recommendations","Recommendations"],["audit","Audit timeline"]];
  const counts=useMemo(()=>({pending:workspace.recommendations.filter(item=>item.status==="pending_review").length,accepted:workspace.recommendations.filter(item=>item.status==="accepted").length,applied:workspace.recommendations.filter(item=>item.status==="applied").length}),[workspace.recommendations]);
  return <div className="space-y-6">
    <header className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"><div className="flex flex-wrap items-start gap-4"><span className="grid h-12 w-12 place-items-center rounded-xl bg-indigo-50 text-indigo-700"><Sparkles size={23}/></span><div><p className="text-xs font-bold uppercase tracking-[.14em] text-indigo-600">Human-supervised Sales Copilot</p><h1 className="mt-1 text-2xl font-extrabold text-slate-950">{workspace.session.title}</h1><p className="mt-2 text-sm text-slate-600">{workspace.session.objective||"Review evidence and explicitly confirm every business action."}</p></div><div className="ml-auto"><Badge>{workspace.session.status}</Badge><p className="mt-2 text-xs text-slate-500">Updated {new Date(workspace.session.updated_at).toLocaleString()}</p></div></div><div className="mt-5 flex flex-wrap gap-2">{Object.entries(workspace.linked_resources).filter(([,value])=>value).map(([key,value])=><span key={key} className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"><strong className="capitalize">{key.replaceAll("_"," ")}:</strong> {value?.label}</span>)}</div></header>
    <nav role="tablist" aria-label="Copilot workspace views" className="flex overflow-x-auto rounded-xl border border-slate-200 bg-white p-1">{tabs.map(([value,label])=><button key={value} role="tab" aria-selected={tab===value} onClick={()=>setTab(value)} className={`shrink-0 rounded-lg px-4 py-3 text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${tab===value?"bg-indigo-600 text-white":"text-slate-600 hover:bg-slate-50"}`}>{label}</button>)}</nav>
    {lastAction&&<section role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-5"><div className="flex items-center gap-2 font-bold text-emerald-800"><CheckCircle2 size={18}/>Business change applied after confirmation</div><div className="mt-3 grid gap-3 text-sm sm:grid-cols-2"><div><strong>Before</strong><pre className="mt-1 whitespace-pre-wrap font-sans text-xs">{safeBusinessValues(lastAction.before_values)}</pre></div><div><strong>After</strong><pre className="mt-1 whitespace-pre-wrap font-sans text-xs">{safeBusinessValues(lastAction.after_values)}</pre></div></div></section>}
    {tab==="overview"&&<div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">{[["Latest run",workspace.runs[0]?.run_type?.replaceAll("_"," ")||"No runs"],["Pending review",String(counts.pending)],["Accepted",String(counts.accepted)],["Applied changes",String(counts.applied)]].map(([label,value])=><article key={label} className="dashboard-card"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p><strong className="mt-3 block text-xl capitalize">{value}</strong></article>)}<section className="panel md:col-span-2 xl:col-span-4"><h2 className="font-bold">Action history</h2>{workspace.actions.length?<ul className="mt-4 space-y-3">{workspace.actions.map(item=><li key={item.id} className="flex items-center gap-3 rounded-lg bg-slate-50 p-3 text-sm"><History size={16}/><span className="capitalize">{item.action_type.replaceAll("_"," ")}</span><span className="ml-auto"><Badge>{item.status}</Badge></span></li>)}</ul>:<p className="mt-3 text-sm text-slate-500">No business changes have been applied.</p>}</section></div>}
    {tab==="analysis"&&<section className="panel"><div className="flex items-center gap-3"><FileSearch className="text-indigo-600"/><div><h2 className="text-lg font-bold">Requirement analysis</h2><p className="text-sm text-slate-500">{analysis?.summary||"No completed analysis is available."}</p></div></div>{analysis&&<><div className="mt-5 rounded-xl bg-indigo-50 p-4"><p className="text-xs font-semibold uppercase text-indigo-600">Customer objective</p><p className="mt-2">{readable(analysis.customer_objective.value)}</p><p className="mt-2 text-xs capitalize text-slate-500">{analysis.customer_objective.confidence_label.replaceAll("_"," ")} confidence • {analysis.customer_objective.evidence.length} evidence source(s)</p></div><div className="mt-5 grid gap-3">{analysis.requirements.map(item=><RequirementFieldCard key={item.field_name} field={item}/>)}</div>{analysis.conflicts.length>0&&<div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4"><div className="flex gap-2 font-bold text-amber-800"><AlertTriangle size={18}/>Conflicts requiring review</div>{analysis.conflicts.map((item,index)=><ConflictCard key={`${item.field_name}-${index}`} item={item}/>)}</div>}{analysis.warnings.map(item=><p key={item} className="mt-3 text-sm text-amber-700">{item}</p>)}</>}</section>}
    {tab==="missing"&&<section className="panel"><h2 className="text-lg font-bold">Missing information</h2><p className="mt-1 text-sm text-slate-500">Copy questions for manual customer follow-up. No email is generated.</p><div className="mt-5 grid gap-4 lg:grid-cols-2">{analysis?.missing_information.length?analysis.missing_information.sort((a,b)=>({required:0,important:1,optional:2}[a.importance]-{required:0,important:1,optional:2}[b.importance])).map(item=><MissingCard key={item.field_name} item={item}/>):<p className="text-sm text-slate-500">No missing-information items were reported.</p>}</div></section>}
    {tab==="products"&&<section className="panel"><div className="flex items-center gap-3"><PackageSearch className="text-indigo-600"/><div><h2 className="text-lg font-bold">Product comparison</h2><p className="text-sm text-slate-500">Deterministic scores only. No product is selected automatically.</p></div></div><div className="mt-5"><ProductTable result={products}/></div></section>}
    {tab==="recommendations"&&<section className="space-y-4">{workspace.recommendations.length?workspace.recommendations.map(item=><RecommendationCard key={item.id} item={item} workspace={workspace} onRefresh={onRefresh} onApplied={result=>{setLastAction(result);onRefresh();}}/>):<p className="panel text-sm text-slate-500">No recommendations are available for review.</p>}</section>}
    {tab==="audit"&&<section className="panel"><h2 className="text-lg font-bold">Sanitized audit timeline</h2><p className="mt-1 text-sm text-slate-500">Only event names and timestamps are displayed.</p>{workspace.audit_timeline.length?<ol className="mt-5 space-y-4">{workspace.audit_timeline.map((item,index)=><li key={`${item.event}-${index}`} className="flex gap-4"><span className="mt-1 h-3 w-3 shrink-0 rounded-full bg-indigo-500"/><div><strong className="text-sm capitalize">{item.event.replaceAll("copilot_","").replaceAll("_"," ")}</strong><time className="mt-1 block text-xs text-slate-500">{new Date(item.created_at).toLocaleString()}</time></div></li>)}</ol>:<p className="mt-4 text-sm text-slate-500">No Copilot audit events are available.</p>}</section>}
  </div>;
}
