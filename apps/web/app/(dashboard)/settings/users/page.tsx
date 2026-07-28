"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { ErrorState, LoadingState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { User, UserRole } from "@/types/api";

export default function UsersSettingsPage() {
  const [users, setUsers] = useState<User[] | null>(null);
  const [error, setError] = useState("");
  const [values, setValues] = useState({ full_name: "", email: "", password: "", role: "sales_agent" as UserRole });
  const load = useCallback(() => api<User[]>("/organization/users").then(setUsers).catch((reason) => setError(reason.message)), []);
  useEffect(() => { load(); }, [load]);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api("/organization/users", { method: "POST", body: JSON.stringify(values) });
      setValues({ full_name: "", email: "", password: "", role: "sales_agent" });
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to create user.");
    }
  }
  if (error && !users) return <ErrorState message={error} />;
  if (!users) return <LoadingState />;
  return (
    <div className="space-y-8">
      <h1 className="text-3xl font-bold text-white">Organization users</h1>
      <form className="panel grid gap-4 md:grid-cols-4" onSubmit={submit}>
        <label><span className="label">Full name</span><input required minLength={2} className="field" value={values.full_name} onChange={(event) => setValues({ ...values, full_name: event.target.value })} /></label>
        <label><span className="label">Email</span><input required type="email" className="field" value={values.email} onChange={(event) => setValues({ ...values, email: event.target.value })} /></label>
        <label><span className="label">Temporary password</span><input required minLength={10} type="password" className="field" value={values.password} onChange={(event) => setValues({ ...values, password: event.target.value })} /></label>
        <label><span className="label">Role</span><select className="field" value={values.role} onChange={(event) => setValues({ ...values, role: event.target.value as UserRole })}><option value="admin">Admin</option><option value="sales_manager">Sales manager</option><option value="sales_agent">Sales agent</option><option value="reviewer">Reviewer</option></select></label>
        {error && <p className="error md:col-span-4">{error}</p>}
        <div className="md:col-span-4"><button className="button">Add user</button></div>
      </form>
      <div className="panel overflow-x-auto p-0"><table className="w-full text-left"><thead className="text-sm text-slate-400"><tr><th className="p-4">Name</th><th className="p-4">Email</th><th className="p-4">Role</th><th className="p-4">Status</th></tr></thead><tbody>{users.map((user) => <tr key={user.id} className="border-t border-white/10"><td className="p-4">{user.full_name}</td><td className="p-4">{user.email}</td><td className="p-4">{user.role.replaceAll("_", " ")}</td><td className="p-4">{user.is_active ? "Active" : "Inactive"}</td></tr>)}</tbody></table></div>
    </div>
  );
}
