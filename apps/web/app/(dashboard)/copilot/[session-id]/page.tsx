"use client";


import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw } from "lucide-react";

import { CopilotReviewWorkspace } from "@/components/copilot-review-workspace";
import { ErrorState, LoadingState } from "@/components/page-state";
import { ApiError } from "@/services/api-client";
import { friendlyCopilotError, loadCopilotWorkspace } from "@/services/copilot";
import type { CopilotWorkspace } from "@/types/api";

export default function CopilotSessionPage(){
  const {"session-id":sessionId}=useParams<{"session-id":string}>();
  const [workspace,setWorkspace]=useState<CopilotWorkspace|null>(null);const [error,setError]=useState("");const [loading,setLoading]=useState(true);
  async function load(){setLoading(true);setError("");try{setWorkspace(await loadCopilotWorkspace(sessionId));}catch(reason){setWorkspace(null);setError(reason instanceof ApiError?friendlyCopilotError(reason.status,reason.message):reason instanceof Error?reason.message:"Network error while loading Copilot.");}finally{setLoading(false);}}
  useEffect(()=>{load();},[sessionId]);
  if(loading&&!workspace)return <LoadingState/>;
  if(error&&!workspace)return <div className="space-y-4"><ErrorState message={error}/><div className="flex gap-3"><button onClick={load} className="button"><RefreshCw size={15}/>Retry</button><Link href="/copilot" className="button-secondary">Back to sessions</Link></div></div>;
  if(!workspace)return null;
  return <div><div className="mb-5 flex items-center gap-3"><Link href="/copilot" className="button-secondary" aria-label="Back to Copilot sessions"><ArrowLeft size={16}/>Sessions</Link>{error&&<p role="alert" className="text-sm text-rose-600">{error}</p>}</div><CopilotReviewWorkspace workspace={workspace} onRefresh={load}/></div>;
}
