export type UserRole = "admin" | "sales_manager" | "sales_agent" | "reviewer";

export interface User {
  id: string;
  organization_id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  user: User;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Customer {
  id: string;
  organization_id: string;
  company_name: string;
  customer_code: string;
  email: string | null;
  phone: string | null;
  billing_address: string | null;
  shipping_address: string | null;
  tax_number: string | null;
  notes: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CustomerContact {
  id: string;
  customer_id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  job_title: string | null;
  is_primary: boolean;
}

export interface Product {
  id: string;
  organization_id: string;
  sku: string;
  name: string;
  description: string | null;
  category: string | null;
  unit: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProductPrice {
  id: string;
  product_id: string;
  currency: string;
  unit_price: string;
  minimum_quantity: number;
  effective_from: string;
  effective_until: string | null;
  is_active: boolean;
  is_current: boolean;
}

export interface Organization {
  id: string;
  name: string;
  email: string | null;
  phone: string | null;
  address: string | null;
  logo_url: string | null;
  default_currency: string;
}

export interface DashboardSummary {
  total_customers: number;
  active_customers: number;
  total_products: number;
  active_products: number;
  current_user: User;
  organization_name: string;
  total_emails: number;
  unread_threads: number;
  total_quotes: number;
  approved_quote_value: number;
}

export type EmailAccountStatus = "connected" | "needs_reconnection" | "disconnected";

export interface GmailStatus {
  connected: boolean;
  email_address: string | null;
  status: EmailAccountStatus | null;
  last_synced_at: string | null;
  scopes: string[];
}

export interface EmailAttachment {
  id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
}

export interface EmailMessage {
  id: string;
  thread_id: string;
  sender_name: string | null;
  sender_email: string | null;
  recipient_emails: string[];
  cc_emails: string[];
  subject: string;
  text_body: string | null;
  html_body: string | null;
  received_at: string | null;
  sent_at: string | null;
  direction: "incoming" | "outgoing";
  unread: boolean;
  has_attachments: boolean;
  attachments: EmailAttachment[];
}

export interface EmailThread {
  id: string;
  subject: string;
  participant_emails: string[];
  last_message_at: string;
  snippet: string;
  unread: boolean;
  has_attachments: boolean;
  analysis: EmailAnalysisSummary | null;
}

export interface EmailThreadDetail extends EmailThread {
  messages: EmailMessage[];
}

export interface EmailDraft {
  id: string;
  thread_id: string;
  recipient_emails: string[];
  cc_emails: string[];
  subject: string;
  text_body: string | null;
  html_body: string | null;
  status: "draft" | "ready" | "sent" | "failed" | "cancelled";
  gmail_response_id: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface SyncStats {
  fetched: number;
  created: number;
  updated: number;
  skipped: number;
  failed: number;
}

export type EmailCategory = "sales_enquiry" | "quotation_request" | "product_enquiry" | "service_enquiry" | "pricing_enquiry" | "bulk_order_enquiry" | "renewal_enquiry" | "customer_support" | "order_status" | "complaint" | "payment_related" | "meeting_request" | "partnership" | "vendor_email" | "job_application" | "spam" | "general_business" | "unknown";
export type EmailUrgency = "low" | "normal" | "high" | "critical";
export type EmailSentiment = "positive" | "neutral" | "negative" | "mixed";
export type AnalysisStatus = "pending" | "processing" | "completed" | "failed" | "skipped";
export type ReplyTone = "professional" | "friendly" | "concise" | "formal" | "apologetic" | "persuasive";
export type ApprovalStatus = "pending_review" | "approved" | "rejected" | "edited" | "sent";

export interface EmailAnalysisSummary {
  category: EmailCategory | null;
  confidence: number | null;
  urgency: EmailUrgency | null;
  sentiment: EmailSentiment | null;
  requires_reply: boolean | null;
  requires_human_review: boolean | null;
  sales_probability: number | null;
  processing_status: AnalysisStatus;
  security_warning: string | null;
}

export interface EmailAnalysis extends EmailAnalysisSummary {
  id: string;
  email_message_id: string;
  thread_id: string;
  language: string | null;
  summary: string | null;
  requested_actions: string[];
  detected_customer_name: string | null;
  detected_customer_email: string | null;
  detected_customer_id: string | null;
  reasoning_summary: string | null;
  model_provider: string;
  model_name: string;
  prompt_version: string;
  error_message: string | null;
  analyzed_at: string | null;
  created_at: string;
}

export interface AIReplyDraft {
  id: string;
  thread_id: string;
  reply_to_message_id: string;
  email_analysis_id: string;
  recipient_emails: string[];
  cc_emails: string[];
  subject: string;
  text_body: string;
  html_body: string;
  tone: ReplyTone;
  language: string;
  generation_status: "pending" | "completed" | "failed";
  approval_status: ApprovalStatus;
  generated_by_ai: boolean;
  rejection_reason: string | null;
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
  updated_at: string;
}

export type SalesEnquiryType = "sales_enquiry" | "quotation_request" | "product_enquiry" | "service_enquiry" | "pricing_enquiry" | "bulk_order_enquiry" | "renewal_enquiry";
export type QuotationReadiness = "not_sales_related" | "insufficient_information" | "needs_clarification" | "ready_for_product_matching" | "manual_review_required";
export type SalesRequirementStatus = "extracted" | "edited" | "reviewed" | "rejected";

export interface RequestedItem {
  raw_description: string;
  product_name: string | null;
  sku: string | null;
  quantity: string | null;
  unit: string | null;
  specifications: Record<string, string>;
  customer_notes: string | null;
}

export interface ServiceRequirement {
  raw_description: string;
  service_name: string | null;
  quantity: string | null;
  unit: string | null;
  specifications: Record<string, string>;
  customer_notes: string | null;
}

export interface SalesRequirement {
  id: string;
  organization_id: string;
  email_thread_id: string;
  email_message_id: string;
  ai_analysis_id: string;
  enquiry_type: SalesEnquiryType;
  customer_name: string | null;
  company_name: string | null;
  customer_email: string | null;
  customer_phone: string | null;
  requested_items: RequestedItem[];
  service_requirements: ServiceRequirement[];
  delivery_location: string | null;
  delivery_postcode: string | null;
  requested_delivery_date: string | null;
  budget_amount: string | null;
  budget_currency: string | null;
  payment_terms_requested: string | null;
  installation_required: boolean | null;
  warranty_requested: boolean | null;
  special_conditions: string[];
  missing_fields: string[];
  ambiguities: string[];
  quotation_readiness: QuotationReadiness;
  confidence: number;
  extraction_version: string;
  status: SalesRequirementStatus;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  clarification_draft_id: string | null;
  created_at: string;
  updated_at: string;
}
export type QuoteStatus = "draft"|"awaiting_approval"|"approved"|"rejected"|"superseded"|"expired"|"sent"|"cancelled";
export interface QuoteItem { id:string; product_id:string|null; sku_snapshot:string|null; name_snapshot:string; description_snapshot:string|null; quantity:string; unit:string; currency:string; unit_price:string; manual_unit_price:string|null; manual_price_reason:string|null; price_source:string|null; discount_type:"percentage"|"fixed_amount"|null; discount_value:string|null; discount_amount:string; taxable_amount:string; tax_rate:string; tax_amount:string; line_subtotal:string; line_total:string; sort_order:number }
export interface Quote { id:string; organization_id:string; sales_requirement_id:string; customer_id:string|null; customer_contact_id:string|null; email_thread_id:string; quote_number:string; version_number:number; status:QuoteStatus; currency:string; issue_date:string; valid_until:string; subtotal:string; item_discount_total:string; order_discount_total:string; delivery_total:string; tax_total:string; grand_total:string; payment_terms:string|null; delivery_terms:string|null; warranty_terms:string|null; internal_notes:string|null; customer_notes:string|null; calculation_snapshot:Record<string,unknown>; created_by_user_id:string; approved_by_user_id:string|null; rejection_reason:string|null; email_draft_id:string|null; created_at:string; updated_at:string; items:QuoteItem[] }
export interface QuoteDocument { id:string; quote_id:string; version_number:number; document_type:string; file_name:string; file_hash:string; file_size:number; generated_at:string; is_final:boolean }
export type KnowledgeSourceStatus = "uploaded"|"pending_review"|"approved"|"processing"|"indexed"|"failed"|"rejected"|"superseded"|"archived";
export interface KnowledgeSource {id:string;source_type:string;title:string;description:string|null;original_filename:string;mime_type:string;file_size:number;file_hash:string;status:KnowledgeSourceStatus;version:number;language:string|null;product_id:string|null;policy_category:string|null;effective_from:string|null;effective_until:string|null;uploaded_by_user_id:string;approved_by_user_id:string|null;approved_at:string|null;rejected_by_user_id:string|null;rejected_at:string|null;rejection_reason:string|null;processing_started_at:string|null;processing_completed_at:string|null;ingestion_error:string|null;supersedes_source_id:string|null;created_at:string;updated_at:string}
export interface KnowledgeSearchResult {chunk_id:string;source_id:string;source_title:string;source_type:string;source_version:number;supporting_excerpt:string;page_number:number|null;section_name:string|null;heading_path:string[];source_row_number:number|null;product_id:string|null;policy_category:string|null;effective_from:string|null;effective_until:string|null;vector_score:number;lexical_score:number;combined_score:number;source_status:KnowledgeSourceStatus}
export interface KnowledgeSearchResponse {query_id:string;results:KnowledgeSearchResult[]}
export interface KnowledgeCitation {source_id:string;source_title:string;source_version:number;chunk_id:string;page_number:number|null;section_name:string|null;source_row_number:number|null;supporting_excerpt:string}
export interface GroundedAnswer {answer_id:string;answer:string;citations:KnowledgeCitation[];grounded:boolean;confidence_label:string;review_status:string}

export type CopilotSessionStatus = "active"|"awaiting_review"|"completed"|"cancelled"|"archived";
export type CopilotRecommendationStatus = "draft"|"pending_review"|"accepted"|"rejected"|"superseded"|"applied";
export interface CopilotSession {
  id:string; organization_id:string; created_by_user_id:string; customer_id:string|null;
  customer_contact_id:string|null; email_thread_id:string|null; sales_requirement_id:string|null;
  quotation_id:string|null; status:CopilotSessionStatus; title:string; objective:string|null;
  model:string; prompt_version:string; context_snapshot_json:Record<string,unknown>;
  created_at:string; updated_at:string; completed_at:string|null; archived_at:string|null;
}
export interface CopilotEvidence {
  source_type:string; source_resource_id:string; source_title:string; message_id?:string|null;
  knowledge_source_id?:string|null; chunk_id?:string|null; page_number?:number|null;
  section?:string|null; supporting_excerpt:string; supports_field:string; organization_id:string;
}
export interface CopilotRequirementField {
  field_name:string; value:unknown; normalized_value?:unknown; unit?:string|null; status:string;
  confidence_label:string; requires_human_confirmation:boolean; evidence:CopilotEvidence[]; warnings:string[];
}
export interface CopilotMissingInformation {
  field_name:string; importance:"required"|"important"|"optional"; reason:string;
  suggested_customer_question:string; blocks_product_search:boolean; blocks_quotation:boolean;
  related_evidence:CopilotEvidence[]; requires_human_review:boolean;
}
export interface CopilotRequirementConflict {
  field_name:string; value_a:unknown; source_a:CopilotEvidence; value_b:unknown;
  source_b:CopilotEvidence; preferred_authoritative_source?:string|null;
  requires_human_resolution:boolean; explanation:string;
}
export interface CopilotRequirementAnalysis {
  summary:string; customer_objective:CopilotRequirementField; requirements:CopilotRequirementField[];
  missing_information:CopilotMissingInformation[]; conflicts:CopilotRequirementConflict[];
  assumptions:string[]; warnings:string[]; ready_for_product_search:boolean; ready_for_quotation:boolean;
}
export interface CopilotProductCandidate {
  product_id:string; sku:string; name:string; manufacturer:string|null; compatibility_summary:string;
  matching_requirements:string[]; unmatched_requirements:string[]; missing_information:string[];
  technical_warnings:string[]; confidence:string; evidence:CopilotEvidence[];
  score_components:Record<string,number>; overall_score:number; human_confirmation_required:boolean;
}
export interface CopilotProductResult {
  candidates:CopilotProductCandidate[]; blocked:boolean; blocking_reasons:string[];
  source_requirement_run_id:string; scoring_weights:Record<string,number>;
}
export interface CopilotRun {
  id:string; organization_id:string; session_id:string; run_type:string; status:string;
  structured_output_json:Record<string,unknown>; validation_result_json:Record<string,unknown>;
  evidence_json:unknown[]; created_at:string; completed_at:string|null;
}
export interface CopilotRecommendation {
  id:string; organization_id:string; session_id:string; run_id:string; recommendation_type:string;
  status:CopilotRecommendationStatus; title:string; summary:string; rationale:string;
  confidence_label:string; assumptions_json:unknown[]; warnings_json:unknown[];
  missing_information_json:unknown[]; evidence_json:CopilotEvidence[]; reviewed_by_user_id:string|null;
  reviewed_at:string|null; rejection_reason:string|null; created_at:string; updated_at:string;
}
export interface CopilotApplyResult {
  action_id:string; recommendation_id:string; action_type:string; status:string;
  updated_entity_type:string; updated_entity_id:string; applied_fields:string[];
  before_values:Record<string,unknown>; after_values:Record<string,unknown>; applied_at:string;
  applied_by_user_id:string; warnings:string[];
}
export interface CopilotActionSummary {
  id:string; status:string; action_type:string; created_at:string; executed_at:string|null;
  result:Partial<CopilotApplyResult>;
}
export interface CopilotWorkspace {
  session:CopilotSession;
  linked_resources:Record<string,{label:string;type:string}|null>;
  runs:CopilotRun[]; recommendations:CopilotRecommendation[]; actions:CopilotActionSummary[];
  audit_timeline:Array<{event:string;created_at:string}>;
}
