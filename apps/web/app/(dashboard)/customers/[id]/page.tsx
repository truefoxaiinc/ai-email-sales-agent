"use client";

import { useParams, useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";

import { CustomerForm } from "@/components/customer-form";
import { ErrorState, LoadingState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { Customer, CustomerContact } from "@/types/api";

export default function CustomerDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [contacts, setContacts] = useState<CustomerContact[]>([]);
  const [error, setError] = useState("");
  const [contactName, setContactName] = useState("");
  const loadContacts = () => api<CustomerContact[]>(`/customers/${id}/contacts`).then(setContacts);
  useEffect(() => {
    api<Customer>(`/customers/${id}`).then(setCustomer).catch((reason) => setError(reason.message));
    loadContacts().catch((reason) => setError(reason.message));
  }, [id]);
  async function addContact(event: FormEvent) {
    event.preventDefault();
    if (!contactName.trim()) return;
    await api(`/customers/${id}/contacts`, { method: "POST", body: JSON.stringify({ full_name: contactName }) });
    setContactName("");
    await loadContacts();
  }
  if (error) return <ErrorState message={error} />;
  if (!customer) return <LoadingState />;
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4"><div><p className="muted text-sm">Customers <span className="px-2">›</span> Customer profile</p><h1 className="page-title mt-2">{customer.company_name}</h1><p className="muted mt-1 text-sm">{customer.customer_code} · {customer.is_active ? "Active customer" : "Inactive customer"}</p></div><div className="flex gap-3"><Link className="button" href={`/copilot?customer_id=${id}`}>Open Copilot</Link><button className="button-secondary border-rose-200 text-rose-600" onClick={async () => { if (confirm("Delete this customer?")) { await api(`/customers/${id}`, { method: "DELETE" }); router.push("/customers"); } }}>Delete customer</button></div></div>
      <CustomerForm customer={customer} />
      <section className="dashboard-card">
        <h2 className="text-xl font-bold">Customer contacts</h2>
        <p className="muted mt-1 text-sm">People associated with this business account.</p>
        <form className="mt-4 flex gap-3" onSubmit={addContact}><input className="field" placeholder="Contact full name" value={contactName} onChange={(event) => setContactName(event.target.value)} /><button className="button">Add</button></form>
        <div className="mt-5 space-y-2">{contacts.length === 0 ? <p className="text-slate-400">No contacts yet.</p> : contacts.map((contact) => <div key={contact.id} className="flex justify-between rounded-lg bg-slate-950 p-3"><span>{contact.full_name}</span><button className="text-rose-300" onClick={async () => { await api(`/customer-contacts/${contact.id}`, { method: "DELETE" }); await loadContacts(); }}>Remove</button></div>)}</div>
      </section>
    </div>
  );
}
