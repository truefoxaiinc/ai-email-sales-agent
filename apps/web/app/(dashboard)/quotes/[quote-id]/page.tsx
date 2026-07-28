"use client";

import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ErrorState, LoadingState } from "@/components/page-state";
import { claimQuoteAction, QuoteCalculation, validQuantity } from "@/lib/quotes";
import { api, downloadApi } from "@/services/api-client";
import type { Page, Product, Quote, QuoteDocument } from "@/types/api";

export default function QuotePage() {
  const { "quote-id": id } = useParams<{ "quote-id": string }>();
  const [quote, setQuote] = useState<Quote | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [product, setProduct] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [documents, setDocuments] = useState<QuoteDocument[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const gate = useRef(false);

  async function load() {
    const [loadedQuote, loadedDocuments, loadedProducts] = await Promise.all([
      api<Quote>(`/quotes/${id}`),
      api<QuoteDocument[]>(`/quotes/${id}/documents`),
      api<Page<Product>>("/products?is_active=true&page_size=100"),
    ]);
    setQuote(loadedQuote);
    setDocuments(loadedDocuments);
    setProducts(loadedProducts.items);
  }

  useEffect(() => {
    load().catch((reason: unknown) =>
      setError(reason instanceof Error ? reason.message : "Unable to load quotation"),
    );
  }, [id]);

  async function act(action: () => Promise<void>) {
    if (!claimQuoteAction(gate)) return;
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Quotation action failed");
    } finally {
      gate.current = false;
      setBusy(false);
    }
  }

  if (error && !quote) return <ErrorState message={error} />;
  if (!quote) return <LoadingState />;
  const editable = quote.status === "draft" || quote.status === "awaiting_approval";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">
          {quote.quote_number} <span className="text-slate-400">v{quote.version_number}</span>
        </h1>
        <p>{quote.status} · valid until {quote.valid_until}</p>
      </div>

      <section className="panel">
        <h2 className="text-xl font-bold">Items</h2>
        {quote.items.map((item) => (
          <div className="mt-3 grid grid-cols-5 gap-2 border-t border-white/10 pt-3" key={item.id}>
            <span>{item.sku_snapshot} {item.name_snapshot}</span>
            <span>{item.quantity} {item.unit}</span>
            <span>
              {quote.currency} {item.unit_price}
              <small className="block text-slate-400">
                {item.price_source?.replaceAll("_", " ") || "Not priced"}
              </small>
            </span>
            <span>Discount {item.discount_amount}</span>
            <span>{quote.currency} {item.line_total}</span>
          </div>
        ))}
        {editable && (
          <div className="mt-5 flex gap-3">
            <select aria-label="Product" className="field" value={product} onChange={(event) => setProduct(event.target.value)}>
              <option value="">Select product manually</option>
              {products.map((entry) => <option value={entry.id} key={entry.id}>{entry.sku} — {entry.name}</option>)}
            </select>
            <input aria-label="Quantity" className="field max-w-32" type="number" min="0.0001" value={quantity} onChange={(event) => setQuantity(event.target.value)} />
            <button className="button" disabled={busy || !product || !validQuantity(quantity)} onClick={() => act(async () => {
              await api(`/quotes/${id}/items`, { method: "POST", body: JSON.stringify({ product_id: product, quantity }) });
              await load();
            })}>Add item</button>
          </div>
        )}
      </section>

      <section className="panel"><QuoteCalculation quote={quote} /></section>
      <div className="flex flex-wrap gap-3">
        {editable && <button className="button-secondary" disabled={busy} onClick={() => act(async () => setQuote(await api(`/quotes/${id}/calculate`, { method: "POST" })))}>Recalculate</button>}
        {quote.status === "draft" && <button className="button" disabled={busy} onClick={() => act(async () => setQuote(await api(`/quotes/${id}/submit-for-approval`, { method: "POST" })))}>Submit for approval</button>}
        {quote.status === "awaiting_approval" && <>
          <button className="button" disabled={busy} onClick={() => act(async () => setQuote(await api(`/quotes/${id}/approve`, { method: "POST" })))}>Approve</button>
          <button className="button-secondary" disabled={busy} onClick={() => act(async () => setQuote(await api(`/quotes/${id}/reject`, { method: "POST", body: JSON.stringify({ reason: "Rejected during review" }) })))}>Reject</button>
        </>}
        {quote.status === "approved" && <>
          <button className="button" disabled={busy} onClick={() => act(async () => { await api(`/quotes/${id}/generate-pdf`, { method: "POST" }); await load(); })}>Generate PDF</button>
          {documents.filter((document) => document.version_number === quote.version_number).map((document) => (
            <button key={document.id} className="button-secondary" disabled={busy} onClick={() => act(() => downloadApi(`/quotes/${id}/documents/${document.id}`, document.file_name))}>Download PDF</button>
          ))}
          <button className="button" disabled={busy} onClick={() => act(async () => { await api(`/quotes/${id}/create-email-draft`, { method: "POST" }); await load(); })}>Create email draft</button>
        </>}
      </div>
      {error && <ErrorState message={error} />}
    </div>
  );
}
