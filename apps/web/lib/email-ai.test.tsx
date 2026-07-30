import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { AIAnalysisCard, approvalControls, markDraftEdited } from "@/components/ai-email-panels";
import { appendAIFilters, gmailDraftButtonLabel } from "@/lib/email-ai";
import type { AIReplyDraft, EmailAnalysis } from "@/types/api";

const analysis: EmailAnalysis = {
  id: "a1", email_message_id: "m1", thread_id: "t1",
  category: "sales_enquiry", confidence: 0.91, urgency: "high",
  sentiment: "positive", language: "English", requires_reply: true,
  requires_human_review: true, summary: "Buyer requests product details.",
  requested_actions: ["Share available models"], detected_customer_name: "Alex Morgan",
  detected_customer_email: "alex@example.com", detected_customer_id: null,
  sales_probability: 0.88, reasoning_summary: "Clear buying intent.",
  security_warning: "Review suspicious instructions.", model_provider: "fake",
  model_name: "fake-model", prompt_version: "classification-v1",
  processing_status: "completed", error_message: null,
  analyzed_at: "2026-01-01T00:00:00Z", created_at: "2026-01-01T00:00:00Z",
};

describe("Phase 3 email UI", () => {
  it("renders analysis fields and security warnings", () => {
    const html = renderToStaticMarkup(<AIAnalysisCard analysis={analysis} />);
    expect(html).toContain("sales enquiry");
    expect(html).toContain("91%");
    expect(html).toContain("Alex Morgan");
    expect(html).toContain("Review suspicious instructions.");
  });

  it("builds category and safety filters", () => {
    const query = appendAIFilters(new URLSearchParams(), {
      category: "sales_enquiry", urgency: "high", analysisStatus: "completed",
      requiresReply: true, salesRelated: true, humanReview: true,
    });
    expect(query.get("category")).toBe("sales_enquiry");
    expect(query.get("requires_human_review")).toBe("true");
    expect(query.get("sales_related")).toBe("true");
  });

  it("keeps send disabled until approved", () => {
    expect(approvalControls("pending_review").canSend).toBe(false);
    expect(approvalControls("edited").canSend).toBe(false);
    expect(approvalControls("rejected").canSend).toBe(false);
    expect(approvalControls("approved").canSend).toBe(true);
    expect(approvalControls("sent").canSend).toBe(false);
  });

  it("prevents editing rejected and sent drafts", () => {
    expect(approvalControls("rejected").canEdit).toBe(false);
    expect(approvalControls("sent").canEdit).toBe(false);
    expect(approvalControls("pending_review").canEdit).toBe(true);
  });

  it("returns an approved draft to edited state before it can be sent", () => {
    const approved: AIReplyDraft = {
      id: "d1", thread_id: "t1", reply_to_message_id: "m1",
      email_analysis_id: "a1", recipient_emails: ["alex@example.com"],
      cc_emails: [], subject: "Re: Request", text_body: "Original",
      html_body: "<p>Original</p>", tone: "professional", language: "English",
      generation_status: "completed", approval_status: "approved",
      generated_by_ai: true, rejection_reason: null, error_message: null,
      sent_at: null, created_at: "", updated_at: "",
    };
    const edited = markDraftEdited(approved, { text_body: "Changed" });
    expect(edited.approval_status).toBe("edited");
    expect(approvalControls(edited.approval_status).canSend).toBe(false);
  });

  it("labels the explicit Gmail Drafts workflow without implying automatic sending", () => {
    expect(gmailDraftButtonLabel(null, false)).toBe("Save to Gmail Drafts");
    expect(gmailDraftButtonLabel("draft", true)).toBe("Saving to Gmail…");
    expect(gmailDraftButtonLabel("ready", false)).toBe("Saved in Gmail Drafts");
  });
});
