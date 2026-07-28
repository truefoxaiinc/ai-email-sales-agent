"use client";

import { FormEvent, useState } from "react";

import { validatePrice, type ValidationErrors } from "@/lib/validation";
import { api } from "@/services/api-client";

export function PriceForm({ productId, onSaved }: { productId: string; onSaved: () => void }) {
  const [values, setValues] = useState({ currency: "USD", unit_price: "", minimum_quantity: 1, effective_from: new Date().toISOString().slice(0, 10), effective_until: "" });
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [apiError, setApiError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    const nextErrors = validatePrice(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    try {
      await api(`/products/${productId}/prices`, { method: "POST", body: JSON.stringify({ ...values, effective_until: values.effective_until || null }) });
      setValues({ ...values, unit_price: "", effective_until: "" });
      onSaved();
    } catch (error) {
      setApiError(error instanceof Error ? error.message : "Unable to save price.");
    }
  }
  return (
    <form className="mt-5 grid gap-4 md:grid-cols-5" onSubmit={submit}>
      <label><span className="label">Currency</span><input className="field uppercase" value={values.currency} onChange={(event) => setValues({ ...values, currency: event.target.value })} />{errors.currency && <span className="error">{errors.currency}</span>}</label>
      <label><span className="label">Unit price</span><input className="field" type="number" min="0" step="0.0001" value={values.unit_price} onChange={(event) => setValues({ ...values, unit_price: event.target.value })} />{errors.unit_price && <span className="error">{errors.unit_price}</span>}</label>
      <label><span className="label">Minimum qty</span><input className="field" type="number" min="1" value={values.minimum_quantity} onChange={(event) => setValues({ ...values, minimum_quantity: Number(event.target.value) })} /></label>
      <label><span className="label">Effective from</span><input className="field" type="date" value={values.effective_from} onChange={(event) => setValues({ ...values, effective_from: event.target.value })} /></label>
      <label><span className="label">Effective until</span><input className="field" type="date" value={values.effective_until} onChange={(event) => setValues({ ...values, effective_until: event.target.value })} />{errors.effective_until && <span className="error">{errors.effective_until}</span>}</label>
      {apiError && <p className="error md:col-span-5">{apiError}</p>}
      <div className="md:col-span-5"><button className="button">Add price</button></div>
    </form>
  );
}
