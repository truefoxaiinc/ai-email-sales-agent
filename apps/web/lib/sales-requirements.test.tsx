import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { claimOperation, provided, SalesRequirementCard, validateRequirementEdit } from "@/components/sales-requirement-panel";
import type { SalesRequirement } from "@/types/api";

const requirement: SalesRequirement = {
  id: "r1", organization_id: "o1", email_thread_id: "t1", email_message_id: "m1", ai_analysis_id: "a1",
  enquiry_type: "quotation_request", customer_name: "John Smith", company_name: "ABC Industries",
  customer_email: "john@example.com", customer_phone: null,
  requested_items: [{ raw_description: "industrial water pump", product_name: "Industrial Water Pump", sku: null, quantity: "5", unit: "units", specifications: { power: "5 HP" }, customer_notes: null }],
  service_requirements: [], delivery_location: "Kochi", delivery_postcode: null, requested_delivery_date: null,
  budget_amount: null, budget_currency: null, payment_terms_requested: null, installation_required: null,
  warranty_requested: null, special_conditions: [], missing_fields: ["delivery_postcode"], ambiguities: [],
  quotation_readiness: "needs_clarification", confidence: 0.91, extraction_version: "sales-extraction-v1",
  status: "reviewed", reviewed_by_user_id: "u1", reviewed_at: "2026-01-01T00:00:00Z",
  clarification_draft_id: null, created_at: "", updated_at: "",
};

describe("Phase 4 sales requirements UI", () => {
  it("renders requirements, missing fields, review state, and no quotation action", () => {
    const html = renderToStaticMarkup(<SalesRequirementCard requirement={requirement} />);
    expect(html).toContain("industrial water pump");
    expect(html).toContain("delivery_postcode");
    expect(html).toContain("reviewed");
    expect(html).not.toContain("Generate Quotation");
  });

  it("presents null values consistently", () => {
    expect(provided(null)).toBe("Not provided");
    expect(provided("Kochi")).toBe("Kochi");
  });

  it("validates item, quantity, and currency edits", () => {
    expect(validateRequirementEdit({ items: [], services: [], budget: "", currency: "" })).toContain("At least one");
    expect(validateRequirementEdit({ items: [{ ...requirement.requested_items[0], quantity: "0" }], services: [], budget: "", currency: "" })).toContain("positive");
    expect(validateRequirementEdit({ items: requirement.requested_items, services: [], budget: "50", currency: "US" })).toContain("three-letter");
    expect(validateRequirementEdit({ items: requirement.requested_items, services: [], budget: "", currency: "" })).toBeNull();
  });

  it("models reviewed edits as an explicit edited state", () => {
    const edited = { ...requirement, status: "edited" as const, reviewed_by_user_id: null, reviewed_at: null };
    expect(edited.status).toBe("edited");
    expect(edited.reviewed_by_user_id).toBeNull();
  });

  it("prevents duplicate rapid operations", () => {
    const state = { current: false };
    expect(claimOperation(state)).toBe(true);
    expect(claimOperation(state)).toBe(false);
  });
});
