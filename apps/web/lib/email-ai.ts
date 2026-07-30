export interface InboxAIFilters {
  category: string;
  urgency: string;
  analysisStatus: string;
  requiresReply: boolean;
  salesRelated: boolean;
  humanReview: boolean;
}

export function appendAIFilters(query: URLSearchParams, filters: InboxAIFilters): URLSearchParams {
  if (filters.category) query.set("category", filters.category);
  if (filters.urgency) query.set("urgency", filters.urgency);
  if (filters.analysisStatus) query.set("analysis_status", filters.analysisStatus);
  if (filters.requiresReply) query.set("requires_reply", "true");
  if (filters.salesRelated) query.set("sales_related", "true");
  if (filters.humanReview) query.set("requires_human_review", "true");
  return query;
}

export function gmailDraftButtonLabel(
  status: "draft" | "ready" | "sent" | "failed" | "cancelled" | null,
  busy: boolean,
): string {
  if (status === "ready") return "Saved in Gmail Drafts";
  if (busy) return "Saving to Gmail…";
  return "Save to Gmail Drafts";
}
