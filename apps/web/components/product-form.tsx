"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { validateProduct, type ValidationErrors } from "@/lib/validation";
import { api } from "@/services/api-client";
import type { Product } from "@/types/api";

export function ProductForm({ product }: { product?: Product }) {
  const router = useRouter();
  const [values, setValues] = useState({
    sku: product?.sku ?? "",
    name: product?.name ?? "",
    description: product?.description ?? "",
    category: product?.category ?? "",
    unit: product?.unit ?? "each",
    is_active: product?.is_active ?? true,
  });
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [apiError, setApiError] = useState("");
  const [saving, setSaving] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    const nextErrors = validateProduct(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    setSaving(true);
    try {
      const saved = await api<Product>(product ? `/products/${product.id}` : "/products", {
        method: product ? "PATCH" : "POST",
        body: JSON.stringify(values),
      });
      router.push(`/products/${saved.id}`);
      router.refresh();
    } catch (error) {
      setApiError(error instanceof Error ? error.message : "Unable to save product.");
    } finally {
      setSaving(false);
    }
  }
  const field = (name: "sku" | "name" | "category" | "unit", label: string) => (
    <label><span className="label">{label}</span><input className="field" value={values[name]} onChange={(event) => setValues({ ...values, [name]: event.target.value })} />{errors[name] && <span className="error">{errors[name]}</span>}</label>
  );
  return (
    <form className="panel grid gap-5 md:grid-cols-2" onSubmit={submit}>
      {field("sku", "SKU")}{field("name", "Product name")}{field("category", "Category")}{field("unit", "Unit")}
      <label className="md:col-span-2"><span className="label">Description</span><textarea className="field min-h-24" value={values.description} onChange={(event) => setValues({ ...values, description: event.target.value })} /></label>
      <label className="flex items-center gap-2 text-slate-300"><input type="checkbox" checked={values.is_active} onChange={(event) => setValues({ ...values, is_active: event.target.checked })} /> Active</label>
      {apiError && <p className="error md:col-span-2">{apiError}</p>}
      <div className="md:col-span-2"><button className="button" disabled={saving}>{saving ? "Saving…" : "Save product"}</button></div>
    </form>
  );
}
