"use client";

import { FormEvent, useEffect, useState } from "react";

import { ErrorState, LoadingState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { Organization } from "@/types/api";

export default function OrganizationSettingsPage() {
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => {
    api<Organization>("/organization").then(setOrganization).catch((reason) => setError(reason.message));
  }, []);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!organization) return;
    try {
      setOrganization(await api<Organization>("/organization", { method: "PATCH", body: JSON.stringify(organization) }));
      setMessage("Organization updated.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to update organization.");
    }
  }
  if (error && !organization) return <ErrorState message={error} />;
  if (!organization) return <LoadingState />;
  return (
    <div>
      <h1 className="mb-6 text-3xl font-bold text-white">Organization settings</h1>
      <form className="panel grid gap-5 md:grid-cols-2" onSubmit={submit}>
        {(["name", "email", "phone", "default_currency"] as const).map((field) => <label key={field}><span className="label">{field.replaceAll("_", " ")}</span><input className="field" value={organization[field] ?? ""} onChange={(event) => setOrganization({ ...organization, [field]: event.target.value })} /></label>)}
        <label className="md:col-span-2"><span className="label">Address</span><textarea className="field" value={organization.address ?? ""} onChange={(event) => setOrganization({ ...organization, address: event.target.value })} /></label>
        {error && <p className="error md:col-span-2">{error}</p>}{message && <p className="text-emerald-300 md:col-span-2">{message}</p>}
        <div className="md:col-span-2"><button className="button">Save settings</button></div>
      </form>
    </div>
  );
}
