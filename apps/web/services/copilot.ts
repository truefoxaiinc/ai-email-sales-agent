import { api } from "@/services/api-client";
import type {
  CopilotApplyResult,
  CopilotRecommendation,
  CopilotSession,
  CopilotWorkspace,
} from "@/types/api";

export type CopilotSessionLink = Partial<Pick<
  CopilotSession,
  "customer_id"|"email_thread_id"|"sales_requirement_id"|"quotation_id"
>>;

export function listCopilotSessions(): Promise<CopilotSession[]> {
  return api<CopilotSession[]>("/copilot/sessions");
}

export function createCopilotSession(
  title:string,
  links:CopilotSessionLink,
):Promise<CopilotSession> {
  return api<CopilotSession>("/copilot/sessions",{
    method:"POST",
    body:JSON.stringify({title,...links}),
  });
}

export function loadCopilotWorkspace(sessionId:string):Promise<CopilotWorkspace> {
  return api<CopilotWorkspace>(`/copilot/sessions/${sessionId}/workspace`);
}

export function acceptCopilotRecommendation(id:string):Promise<CopilotRecommendation> {
  return api<CopilotRecommendation>(`/copilot/recommendations/${id}/accept`,{method:"POST"});
}

export function rejectCopilotRecommendation(id:string,reason:string):Promise<CopilotRecommendation> {
  return api<CopilotRecommendation>(`/copilot/recommendations/${id}/reject`,{
    method:"POST",
    body:JSON.stringify({reason}),
  });
}

export function applyCopilotRecommendation(
  id:string,
  payload:{
    confirmed:true;
    idempotency_key:string;
    action_type:string;
    quantity?:string;
    target_quote_id?:string;
  },
):Promise<CopilotApplyResult> {
  return api<CopilotApplyResult>(`/copilot/recommendations/${id}/apply`,{
    method:"POST",
    body:JSON.stringify(payload),
  });
}

export function friendlyCopilotError(status:number,message:string):string {
  if(status===404)return "This Copilot session is unavailable or you do not have access.";
  if(status===409)return message.includes("stale")||message.includes("changed")
    ?"This recommendation is stale. Regenerate it before applying."
    :message;
  if(status===429)return "Too many Copilot requests. Wait a moment and retry.";
  if(status===503)return "The AI provider is temporarily unavailable. Retry when service is restored.";
  if(status===422)return "The request could not be validated. Review the required fields.";
  return message||"Unable to load the Copilot workspace.";
}
