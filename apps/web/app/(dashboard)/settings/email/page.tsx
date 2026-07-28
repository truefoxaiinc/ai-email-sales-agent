"use client";

import { useEffect, useState } from "react";

import { ErrorState, LoadingState } from "@/components/page-state";
import { api } from "@/services/api-client";
import type { GmailStatus, SyncStats } from "@/types/api";

export default function EmailSettingsPage() {
  const [status, setStatus] = useState<GmailStatus | null>(null);
  const [error, setError] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [stats, setStats] = useState<SyncStats | null>(null);
  const load = () => api<GmailStatus>("/integrations/gmail/status").then((result) => { setStatus(result); setError(""); }).catch((reason) => setError(reason.message));
  useEffect(() => {
    const oauthError = new URLSearchParams(window.location.search).get("error");
    if (oauthError) setError(oauthError);
    load();
  }, []);
  async function connect() {
    setError("");
    try {
      const result = await api<{ authorization_url: string }>("/integrations/gmail/connect");
      window.location.assign(result.authorization_url);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to begin Gmail connection.");
    }
  }
  async function sync() {
    setSyncing(true);
    setError("");
    try {
      setStats(await api<SyncStats>("/email/sync", { method: "POST" }));
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Synchronization failed.");
    } finally {
      setSyncing(false);
    }
  }
  if (!status && !error) return <LoadingState />;
  return (
    <div>
      <h1 className="text-3xl font-bold text-white">Email connection</h1>
      <p className="mt-2 text-slate-400">Connect a business Gmail account using Google OAuth. Your Gmail password is never requested.</p>
      <section className="panel mt-8">
        {error && <div className="mb-5"><ErrorState message={error} /></div>}
        {status?.status === "needs_reconnection" && <div className="mb-5 rounded-lg border border-amber-700 bg-amber-950/40 p-4 text-amber-200">Gmail authorization expired. Reconnect the account to continue.</div>}
        {status?.email_address ? (
          <div className="space-y-2">
            <p className="text-lg font-semibold text-white">{status.email_address}</p>
            <p className="text-sm text-slate-400">Status: {status.status?.replaceAll("_", " ")}</p>
            <p className="text-sm text-slate-400">Last synchronized: {status.last_synced_at ? new Date(status.last_synced_at).toLocaleString() : "Never"}</p>
          </div>
        ) : <p className="text-slate-400">No Gmail account connected.</p>}
        <div className="mt-6 flex flex-wrap gap-3">
          <button className="button" onClick={connect}>{status?.email_address ? "Reconnect Gmail" : "Connect Gmail"}</button>
          {status?.connected && <button className="button-secondary" disabled={syncing} onClick={sync}>{syncing ? "Synchronizing…" : "Sync inbox"}</button>}
          {status?.email_address && <button className="button-secondary" onClick={async () => {
            setError("");
            try {
              await api("/integrations/gmail/disconnect", { method: "POST" });
              setStats(null);
              await load();
            } catch (reason) {
              setError(reason instanceof Error ? reason.message : "Unable to disconnect Gmail.");
            }
          }}>Disconnect</button>}
        </div>
        {stats && <div className="mt-6 rounded-lg bg-slate-950 p-4 text-sm text-slate-300">Fetched {stats.fetched}, created {stats.created}, updated {stats.updated}, skipped {stats.skipped}, failed {stats.failed}.</div>}
      </section>
    </div>
  );
}
