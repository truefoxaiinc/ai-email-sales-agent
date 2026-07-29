"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { validateCustomer, type ValidationErrors } from "@/lib/validation";
import { api } from "@/services/api-client";
import type { Customer } from "@/types/api";

type CustomerValues = {
  company_name: string;
  customer_code: string;
  email: string;
  phone: string;
  billing_address: string;
  shipping_address: string;
  tax_number: string;
  notes: string;
  is_active: boolean;
};

const emptyValues: CustomerValues = {
  company_name: "", customer_code: "", email: "", phone: "",
  billing_address: "", shipping_address: "", tax_number: "", notes: "", is_active: true,
};

export function CustomerForm({ customer }: { customer?: Customer }) {
  const router = useRouter();
  const [values, setValues] = useState<CustomerValues>(
    customer ? { ...emptyValues, ...customer, email: customer.email ?? "", phone: customer.phone ?? "", billing_address: customer.billing_address ?? "", shipping_address: customer.shipping_address ?? "", tax_number: customer.tax_number ?? "", notes: customer.notes ?? "" } : emptyValues,
  );
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [apiError, setApiError] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const nextErrors = validateCustomer(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    setSaving(true);
    setApiError("");
    try {
      const saved = await api<Customer>(customer ? `/customers/${customer.id}` : "/customers", {
        method: customer ? "PATCH" : "POST",
        body: JSON.stringify({ ...values, email: values.email || null }),
      });
      router.push(`/customers/${saved.id}`);
      router.refresh();
    } catch (error) {
      setApiError(error instanceof Error ? error.message : "Unable to save customer.");
    } finally {
      setSaving(false);
    }
  }

  const textField = (name: keyof CustomerValues, label: string, type = "text") => (
    <label>
      <span className="label">{label}</span>
      <input className="field" type={type} value={String(values[name])} onChange={(event) => setValues({ ...values, [name]: event.target.value })} />
      {errors[name] && <span className="error">{errors[name]}</span>}
    </label>
  );

  return (
    <form className="dashboard-card grid gap-5 md:grid-cols-2" onSubmit={submit}>
      <div className="border-b border-slate-200 pb-4 md:col-span-2 dark:border-slate-800"><h2 className="font-bold">Business information</h2><p className="muted mt-1 text-sm">Customer identity, contact details and commercial addresses.</p></div>
      {textField("company_name", "Company name")}
      {textField("customer_code", "Customer code")}
      {textField("email", "Email", "email")}
      {textField("phone", "Phone")}
      {textField("tax_number", "Tax number")}
      <label className="flex items-center gap-3 self-end rounded-xl border border-slate-200 p-3 text-sm font-medium dark:border-slate-700">
        <input type="checkbox" checked={values.is_active} onChange={(event) => setValues({ ...values, is_active: event.target.checked })} /> Active
      </label>
      {(["billing_address", "shipping_address", "notes"] as const).map((name) => (
        <label key={name} className={name === "notes" ? "md:col-span-2" : ""}>
          <span className="label">{name.replaceAll("_", " ")}</span>
          <textarea className="field min-h-24" value={values[name]} onChange={(event) => setValues({ ...values, [name]: event.target.value })} />
        </label>
      ))}
      {apiError && <p className="error md:col-span-2">{apiError}</p>}
      <div className="md:col-span-2"><button className="button" disabled={saving}>{saving ? "Saving…" : "Save customer"}</button></div>
    </form>
  );
}
