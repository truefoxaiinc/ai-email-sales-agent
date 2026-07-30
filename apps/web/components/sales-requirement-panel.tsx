"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import { ErrorState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { AIReplyDraft, RequestedItem, SalesRequirement } from "@/types/api";

export const provided = (value: unknown) =>
  value === null || value === undefined || value === "" ? "Not provided" : String(value);

export function claimOperation(state: { current: boolean }): boolean {
  if (state.current) return false;
  state.current = true;
  return true;
}

export function validateRequirementEdit(values: {
  items: RequestedItem[]; services: unknown[]; budget: string; currency: string;
}): string | null {
  if (!values.items.length && !values.services.length) return "At least one requested item or service is required.";
  if (values.items.some((item) => item.quantity !== null && Number(item.quantity) <= 0)) return "Quantities must be positive.";
  if (values.budget && !/^[A-Za-z]{3}$/.test(values.currency)) return "Budget currency must be a three-letter code.";
  return null;
}

export function SalesRequirementCard({ requirement }: { requirement: SalesRequirement }) {
  return (
    <div className="grid gap-3 text-sm md:grid-cols-2">
      <div className="md:col-span-2"><Link className="inline-flex rounded-lg bg-indigo-50 px-3 py-2 font-semibold text-indigo-700" href={`/copilot?sales_requirement_id=${requirement.id}`}>Open in Sales Copilot</Link></div>
      <p><span className="text-slate-400">Enquiry type:</span> {requirement.enquiry_type.replaceAll("_", " ")}</p>
      <p><span className="text-slate-400">Review status:</span> {requirement.status}</p>
      <p><span className="text-slate-400">Customer:</span> {provided(requirement.customer_name)}</p>
      <p><span className="text-slate-400">Company:</span> {provided(requirement.company_name)}</p>
      <p><span className="text-slate-400">Delivery:</span> {provided(requirement.delivery_location)}</p>
      <p><span className="text-slate-400">Required date:</span> {provided(requirement.requested_delivery_date)}</p>
      <p><span className="text-slate-400">Budget:</span> {requirement.budget_amount ? `${requirement.budget_amount} ${requirement.budget_currency ?? ""}` : "Not provided"}</p>
      <p><span className="text-slate-400">Installation:</span> {requirement.installation_required == null ? "Not provided" : requirement.installation_required ? "Required" : "Not required"}</p>
      <div className="md:col-span-2"><span className="text-slate-400">Requested items:</span>
        {requirement.requested_items.length ? <ul className="mt-2 list-disc pl-5">{requirement.requested_items.map((item, index) => <li key={`${item.raw_description}-${index}`}>{item.raw_description} — {provided(item.quantity)} {provided(item.unit)}; {Object.entries(item.specifications).map(([key, value]) => `${key}: ${value}`).join(", ") || "No specifications"}</li>)}</ul> : <span> Not provided</span>}
      </div>
      <p className="md:col-span-2"><span className="text-slate-400">Missing fields:</span> {requirement.missing_fields.join(", ") || "None"}</p>
      <p className="md:col-span-2"><span className="text-slate-400">Ambiguities:</span> {requirement.ambiguities.join(", ") || "None"}</p>
      <p><span className="text-slate-400">Quotation readiness:</span> {requirement.quotation_readiness.replaceAll("_", " ")}</p>
      <p><span className="text-slate-400">Confidence:</span> {Math.round(requirement.confidence * 100)}%</p>
    </div>
  );
}

export function SalesRequirementPanel({ messageId, isSalesRelated }: { messageId: string; isSalesRelated: boolean }) {
  const [requirement, setRequirement] = useState<SalesRequirement | null>(null);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<AIReplyDraft | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const [form, setForm] = useState({ customer_name: "", company_name: "", customer_phone: "", delivery_location: "", delivery_postcode: "", requested_delivery_date: "", budget_amount: "", budget_currency: "", payment_terms_requested: "", installation_required: "", warranty_requested: "", items: "[]", services: "[]", special_conditions: "", missing_fields: "", ambiguities: "" });

  useEffect(() => {
    if (!isSalesRelated) return;
    api<SalesRequirement[]>(`/email/messages/${messageId}/sales-requirements`)
      .then((values) => setRequirement(values[0] ?? null))
      .catch((reason) => setError(reason instanceof Error ? reason.message : "Unable to load sales requirements."));
  }, [isSalesRelated, messageId]);

  async function action(run: () => Promise<void>) {
    if (!claimOperation(inFlight)) return;
    setBusy(true); setError(""); setSuccess("");
    try { await run(); } catch (reason) { setError(reason instanceof Error ? reason.message : "Sales requirement operation failed."); }
    finally { inFlight.current = false; setBusy(false); }
  }
  function beginEdit(value: SalesRequirement) {
    setForm({
      customer_name: value.customer_name ?? "", company_name: value.company_name ?? "", customer_phone: value.customer_phone ?? "",
      delivery_location: value.delivery_location ?? "", delivery_postcode: value.delivery_postcode ?? "", requested_delivery_date: value.requested_delivery_date ?? "",
      budget_amount: value.budget_amount ?? "", budget_currency: value.budget_currency ?? "", installation_required: value.installation_required == null ? "" : String(value.installation_required),
      warranty_requested: value.warranty_requested == null ? "" : String(value.warranty_requested), items: JSON.stringify(value.requested_items, null, 2),
      payment_terms_requested: value.payment_terms_requested ?? "", services: JSON.stringify(value.service_requirements, null, 2),
      special_conditions: value.special_conditions.join(", "), missing_fields: value.missing_fields.join(", "), ambiguities: value.ambiguities.join(", "),
    });
    setEditing(true);
  }
  async function save() {
    let items: RequestedItem[]; let services: unknown[];
    try { items = JSON.parse(form.items); services = JSON.parse(form.services); } catch { setError("Requested items and services must contain valid JSON arrays."); return; }
    if (!Array.isArray(items) || !Array.isArray(services)) { setError("Requested items and services must be arrays."); return; }
    const validation = validateRequirementEdit({ items, services, budget: form.budget_amount, currency: form.budget_currency });
    if (validation) { setError(validation); return; }
    await action(async () => {
      const updated = await api<SalesRequirement>(`/sales-requirements/${requirement!.id}`, { method: "PATCH", body: JSON.stringify({
        customer_name: form.customer_name || null, company_name: form.company_name || null, customer_phone: form.customer_phone || null,
        delivery_location: form.delivery_location || null, delivery_postcode: form.delivery_postcode || null, requested_delivery_date: form.requested_delivery_date || null,
        budget_amount: form.budget_amount || null, budget_currency: form.budget_currency || null,
        payment_terms_requested: form.payment_terms_requested || null,
        installation_required: form.installation_required === "" ? null : form.installation_required === "true",
        warranty_requested: form.warranty_requested === "" ? null : form.warranty_requested === "true",
        requested_items: items, service_requirements: services,
        special_conditions: form.special_conditions.split(",").map((v) => v.trim()).filter(Boolean),
        missing_fields: form.missing_fields.split(",").map((v) => v.trim()).filter(Boolean),
        ambiguities: form.ambiguities.split(",").map((v) => v.trim()).filter(Boolean),
      }) });
      setRequirement(updated); setEditing(false); setSuccess("Requirements saved. Review status reset to edited.");
    });
  }
  if (!isSalesRelated) return null;
  return (
    <section className="panel">
      <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-xl font-bold text-white">Sales Requirements</h2><p className="text-xs text-slate-500">Review extracted details before any downstream sales work.</p></div>
        <button className="button-secondary" disabled={busy} onClick={() => action(async () => { const value = await api<SalesRequirement>(`/ai/email/messages/${messageId}/extract-sales-requirements`, { method: "POST", body: JSON.stringify({ force: Boolean(requirement) }) }); setRequirement(value); setSuccess(requirement ? "Requirements re-extracted." : "Requirements extracted."); })}>{requirement ? "Re-run extraction" : "Extract requirements"}</button>
      </div>
      <div className="mt-5">{requirement ? <SalesRequirementCard requirement={requirement} /> : <p className="text-slate-400">No requirements have been extracted.</p>}</div>
      {requirement && !editing && requirement.status !== "rejected" && <div className="mt-5 flex flex-wrap gap-3">
        <Link className="button-secondary" href="/knowledge">Search approved knowledge</Link>
        {requirement.status === "reviewed" && requirement.quotation_readiness === "ready_for_product_matching" && <Link className="button" href={`/quotes/new?requirement=${requirement.id}`}>Create quotation</Link>}
        <button className="button-secondary" disabled={busy} onClick={() => beginEdit(requirement)}>Edit extraction</button>
        <button className="button" disabled={busy} onClick={() => action(async () => { setRequirement(await api(`/sales-requirements/${requirement.id}/review`, { method: "POST" })); setSuccess("Requirements marked reviewed."); })}>Mark reviewed</button>
        <button className="button-secondary" disabled={busy} onClick={() => action(async () => { setRequirement(await api(`/sales-requirements/${requirement.id}/reject`, { method: "POST", body: JSON.stringify({ reason: "Rejected during human review" }) })); setSuccess("Requirements rejected."); })}>Reject</button>
        {requirement.quotation_readiness !== "ready_for_product_matching" && <button className="button-secondary" disabled={busy} onClick={() => action(async () => { setDraft(await api(`/sales-requirements/${requirement.id}/generate-clarification-draft`, { method: "POST" })); setSuccess("Clarification draft created for review. It has not been sent."); })}>Generate clarification draft</button>}
      </div>}
      {editing && <div className="mt-5 grid gap-4 md:grid-cols-2">
        {(["customer_name","company_name","customer_phone","delivery_location","delivery_postcode","requested_delivery_date","budget_amount","budget_currency","payment_terms_requested"] as const).map((key) => <label key={key}><span className="label">{key.replaceAll("_", " ")}</span><input className="field" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} /></label>)}
        {(["installation_required","warranty_requested"] as const).map((key) => <label key={key}><span className="label">{key.replaceAll("_", " ")}</span><select className="field" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })}><option value="">Not provided</option><option value="true">Yes</option><option value="false">No</option></select></label>)}
        <label className="md:col-span-2"><span className="label">Requested items (structured JSON)</span><textarea className="field min-h-48 font-mono text-xs" value={form.items} onChange={(e) => setForm({ ...form, items: e.target.value })} /></label>
        <label className="md:col-span-2"><span className="label">Service requirements (structured JSON)</span><textarea className="field min-h-32 font-mono text-xs" value={form.services} onChange={(e) => setForm({ ...form, services: e.target.value })} /></label>
        <label><span className="label">Special conditions</span><input className="field" value={form.special_conditions} onChange={(e) => setForm({ ...form, special_conditions: e.target.value })} /></label>
        <label><span className="label">Missing fields</span><input className="field" value={form.missing_fields} onChange={(e) => setForm({ ...form, missing_fields: e.target.value })} /></label>
        <label><span className="label">Ambiguities</span><input className="field" value={form.ambiguities} onChange={(e) => setForm({ ...form, ambiguities: e.target.value })} /></label>
        <div className="md:col-span-2 flex gap-3"><button className="button" disabled={busy} onClick={save}>Save changes</button><button className="button-secondary" disabled={busy} onClick={() => setEditing(false)}>Cancel</button></div>
      </div>}
      {draft && <div className="mt-4 rounded bg-blue-950/40 p-3 text-blue-200"><p>Clarification draft created with status: {draft.approval_status.replaceAll("_", " ")}. It has not been sent.</p><p className="mt-2 font-semibold">{draft.subject}</p><pre className="mt-2 whitespace-pre-wrap font-sans text-sm">{draft.text_body}</pre></div>}
      {success && <p className="mt-4 rounded bg-emerald-950/40 p-3 text-emerald-200">{success}</p>}
      {error && <div className="mt-4"><ErrorState message={error} /></div>}
    </section>
  );
}
