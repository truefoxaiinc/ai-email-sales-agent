import {renderToStaticMarkup} from "react-dom/server";import {describe,expect,it} from "vitest";
import {claimQuoteAction,QuoteCalculation,quoteActions,validQuantity} from "@/lib/quotes";import type {Quote} from "@/types/api";
const quote={id:"q",organization_id:"o",sales_requirement_id:"r",customer_id:null,customer_contact_id:null,email_thread_id:"t",quote_number:"Q-2026-000001",version_number:1,status:"approved",currency:"USD",issue_date:"2026-01-01",valid_until:"2026-02-01",subtotal:"100.00",item_discount_total:"10.00",order_discount_total:"5.00",delivery_total:"2.00",tax_total:"7.18",grand_total:"94.18",payment_terms:null,delivery_terms:null,warranty_terms:null,internal_notes:null,customer_notes:null,calculation_snapshot:{},created_by_user_id:"u",approved_by_user_id:"a",rejection_reason:null,email_draft_id:null,created_at:"",updated_at:"",items:[]} as Quote;
describe("Phase 5 quotation UI",()=>{
 it("renders backend totals and currency without calculating",()=>{const html=renderToStaticMarkup(<QuoteCalculation quote={quote}/>);expect(html).toContain("USD 94.18");expect(html).toContain("Authoritative calculation")});
 it("validates quantities",()=>{expect(validQuantity("2.5")).toBe(true);expect(validQuantity("0")).toBe(false);expect(validQuantity("-1")).toBe(false)});
 it("shows state-specific actions",()=>{expect(quoteActions("draft").submit).toBe(true);expect(quoteActions("awaiting_approval").approve).toBe(true);expect(quoteActions("rejected").pdf).toBe(false);expect(quoteActions("approved").email).toBe(true)});
 it("prevents duplicate clicks",()=>{const gate={current:false};expect(claimQuoteAction(gate)).toBe(true);expect(claimQuoteAction(gate)).toBe(false)});
 it("contains no prohibited controls",()=>{const source=renderToStaticMarkup(<QuoteCalculation quote={quote}/>);expect(source).not.toMatch(/RAG|semantic|automatic send/i)});
});
