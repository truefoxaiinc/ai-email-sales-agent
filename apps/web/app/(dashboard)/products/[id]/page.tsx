"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { ErrorState, LoadingState } from "@/components/page-state";
import { PriceForm } from "@/components/price-form";
import { ProductForm } from "@/components/product-form";
import { ProductKnowledgeSection } from "@/components/product-knowledge-section";
import { api } from "@/services/api-client";
import type { KnowledgeSource, Product, ProductPrice } from "@/types/api";

export default function ProductDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [product, setProduct] = useState<Product | null>(null);
  const [prices, setPrices] = useState<ProductPrice[]>([]);
  const [knowledge, setKnowledge] = useState<KnowledgeSource[]>([]);
  const [error, setError] = useState("");
  const loadPrices = useCallback(() => api<ProductPrice[]>(`/products/${id}/prices`).then(setPrices), [id]);
  useEffect(() => {
    api<Product>(`/products/${id}`).then(setProduct).catch((reason) => setError(reason.message));
    loadPrices().catch((reason) => setError(reason.message));
    api<KnowledgeSource[]>(`/products/${id}/knowledge`).then(setKnowledge).catch((reason) => setError(reason.message));
  }, [id, loadPrices]);
  if (error) return <ErrorState message={error} />;
  if (!product) return <LoadingState />;
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between"><h1 className="text-3xl font-bold text-white">{product.name}</h1><button className="button-secondary" onClick={async () => { if (confirm("Delete this product?")) { await api(`/products/${id}`, { method: "DELETE" }); router.push("/products"); } }}>Delete</button></div>
      <ProductForm product={product} />
      <ProductKnowledgeSection sources={knowledge} />
      <section className="panel">
        <h2 className="text-xl font-bold text-white">Price history</h2>
        <PriceForm productId={id} onSaved={loadPrices} />
        <div className="mt-6 overflow-x-auto">{prices.length === 0 ? <p className="text-slate-400">No prices yet.</p> : <table className="w-full text-left"><thead className="text-sm text-slate-400"><tr><th className="py-2">Price</th><th>Minimum</th><th>From</th><th>Until</th><th>Status</th></tr></thead><tbody>{prices.map((price) => <tr key={price.id} className="border-t border-white/10"><td className="py-3">{price.currency} {price.unit_price}</td><td>{price.minimum_quantity}</td><td>{price.effective_from}</td><td>{price.effective_until ?? "Open"}</td><td>{price.is_current ? "Current" : "Historical"}</td></tr>)}</tbody></table>}</div>
      </section>
    </div>
  );
}
