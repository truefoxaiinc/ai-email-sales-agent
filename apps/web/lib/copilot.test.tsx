import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApplyDialog,
  ConflictCard,
  CopilotReviewWorkspace,
  EvidenceList,
  MissingCard,
  ProductTable,
  RecommendationCard,
  RequirementFieldCard,
  latestRun,
  recommendationAction,
  safeBusinessValues,
  sortedCandidates,
} from "@/components/copilot-review-workspace";
import { EmptyState, LoadingState } from "@/components/page-state";
import {
  acceptCopilotRecommendation,
  applyCopilotRecommendation,
  friendlyCopilotError,
} from "@/services/copilot";
import type {
  CopilotEvidence, CopilotProductResult, CopilotRecommendation,
  CopilotRequirementField, CopilotWorkspace,
} from "@/types/api";

const evidence:CopilotEvidence={
  source_type:"email_message",source_resource_id:"hidden-resource",source_title:"Customer enquiry",
  supporting_excerpt:"We need five industrial pumps.",supports_field:"quantity",organization_id:"hidden-org",
};
const field:CopilotRequirementField={
  field_name:"quantity",value:5,normalized_value:5,status:"confirmed",confidence_label:"high",
  requires_human_confirmation:false,evidence:[evidence],warnings:[],
};
const productResult:CopilotProductResult={
  blocked:false,blocking_reasons:[],source_requirement_run_id:"hidden-run",
  scoring_weights:{technical:35},
  candidates:[
    {product_id:"p2",sku:"B-2",name:"Standard Pump",manufacturer:null,compatibility_summary:"Partial match",matching_requirements:["product_name"],unmatched_requirements:["voltage"],missing_information:[],technical_warnings:["Voltage not supported"],confidence:"medium",evidence:[evidence],score_components:{technical:60},overall_score:61,human_confirmation_required:true},
    {product_id:"p1",sku:"A-1",name:"Advanced Pump",manufacturer:null,compatibility_summary:"Strong match",matching_requirements:["product_name","voltage"],unmatched_requirements:[],missing_information:[],technical_warnings:[],confidence:"high",evidence:[evidence],score_components:{technical:100},overall_score:95,human_confirmation_required:true},
  ],
};
const recommendation:CopilotRecommendation={
  id:"rec",organization_id:"hidden-org",session_id:"session",run_id:"run",recommendation_type:"product_candidate",
  status:"accepted",title:"Review Advanced Pump",summary:"Strong grounded candidate",rationale:"Deterministic comparison",
  confidence_label:"high",assumptions_json:[productResult.candidates[1]],warnings_json:[],missing_information_json:[],
  evidence_json:[evidence],reviewed_by_user_id:"hidden-user",reviewed_at:"2026-01-01T00:00:00Z",rejection_reason:null,
  created_at:"2026-01-01T00:00:00Z",updated_at:"2026-01-01T00:00:00Z",
};
const workspace:CopilotWorkspace={
  session:{id:"session",organization_id:"hidden-org",created_by_user_id:"hidden-user",customer_id:"customer",customer_contact_id:null,email_thread_id:"thread",sales_requirement_id:"requirement",quotation_id:null,status:"awaiting_review",title:"Pump enquiry review",objective:"Review requirements",model:"advisory",prompt_version:"phase7-v1",context_snapshot_json:{},created_at:"2026-01-01T00:00:00Z",updated_at:"2026-01-01T00:00:00Z",completed_at:null,archived_at:null},
  linked_resources:{customer:{label:"Acme Industries",type:"customer"},email_thread:{label:"Pump enquiry",type:"email_thread"},sales_requirement:{label:"Quotation request",type:"sales_requirement"},quotation:null},
  runs:[{id:"run",organization_id:"hidden-org",session_id:"session",run_type:"product_retrieval",status:"completed",structured_output_json:productResult as unknown as Record<string,unknown>,validation_result_json:{valid:true},evidence_json:[],created_at:"2026-01-01T00:00:00Z",completed_at:"2026-01-01T00:00:01Z"}],
  recommendations:[recommendation],actions:[],audit_timeline:[{event:"copilot_product_retrieval_completed",created_at:"2026-01-01T00:00:01Z"}],
};

describe("Phase 7 Copilot review workspace",()=>{
  afterEach(()=>vi.restoreAllMocks());

  it("renders the session dashboard without exposing internal identifiers",()=>{
    const html=renderToStaticMarkup(<CopilotReviewWorkspace workspace={workspace} onRefresh={()=>undefined}/>);
    expect(html).toContain("Pump enquiry review");
    expect(html).toContain("Acme Industries");
    expect(html).toContain("Action history");
    expect(html).toContain('role="tablist"');
    expect(html).toContain('aria-selected="true"');
    expect(html).not.toContain("hidden-org");
    expect(html).not.toContain("hidden-user");
  });

  it("renders requirement evidence, missing information, and copy accessibility",()=>{
    const requirementHtml=renderToStaticMarkup(<RequirementFieldCard field={field}/>);
    expect(requirementHtml).toContain("quantity");
    expect(requirementHtml).toContain("confirmed");
    expect(requirementHtml).toContain('aria-expanded="false"');
    const missingHtml=renderToStaticMarkup(<MissingCard item={{field_name:"voltage",importance:"required",reason:"Needed for compatibility",suggested_customer_question:"What voltage is required?",blocks_product_search:true,blocks_quotation:true,related_evidence:[],requires_human_review:true}}/>);
    expect(missingHtml).toContain("What voltage is required?");
    expect(missingHtml).toContain("Product search: Blocked");
    expect(missingHtml).toContain('aria-label="Copy question for voltage"');
    expect(renderToStaticMarkup(<EvidenceList items={[evidence]}/>)).toContain("We need five industrial pumps.");
    const conflictHtml=renderToStaticMarkup(<ConflictCard item={{field_name:"quantity",value_a:2,source_a:evidence,value_b:5,source_b:{...evidence,source_title:"Structured requirement"},preferred_authoritative_source:null,requires_human_resolution:true,explanation:"The sources disagree on quantity."}}/>);
    expect(conflictHtml).toContain("The sources disagree on quantity.");
    expect(conflictHtml).toContain("Human review required");
    expect(conflictHtml).not.toContain("hidden-org");
    expect(conflictHtml).not.toContain("hidden-resource");
  });

  it("sorts and renders deterministic product comparison with warnings and evidence",()=>{
    expect(sortedCandidates(productResult).map(item=>item.sku)).toEqual(["A-1","B-2"]);
    const html=renderToStaticMarkup(<ProductTable result={productResult}/>);
    expect(html.indexOf("Advanced Pump")).toBeLessThan(html.indexOf("Standard Pump"));
    expect(html).toContain("95.0");
    expect(html).toContain("Voltage not supported");
    expect(html).toContain("1 source(s)");
  });

  it("renders accepted recommendation separately from explicit apply confirmation",()=>{
    const card=renderToStaticMarkup(<RecommendationCard item={recommendation} workspace={workspace} onRefresh={()=>undefined} onApplied={()=>undefined}/>);
    expect(card).toContain("Apply Recommendation");
    expect(card).toContain("Current value");
    expect(card).toContain("Suggested value");
    const dialog=renderToStaticMarkup(<ApplyDialog recommendation={recommendation} workspace={workspace} onClose={()=>undefined} onApplied={()=>undefined}/>);
    expect(dialog).toContain("Explicit confirmation required");
    expect(dialog).toContain("Before");
    expect(dialog).toContain("After");
    expect(dialog).toContain("Confirm and Apply");
    expect(dialog).toContain('role="dialog"');
    expect(dialog).toContain('aria-modal="true"');
  });

  it("integrates accept and confirmed apply without automatic application",async()=>{
    const fetchMock=vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(recommendation),{status:200,headers:{"Content-Type":"application/json"}}))
      .mockResolvedValueOnce(new Response(JSON.stringify({action_id:"a1",recommendation_id:"rec",action_type:"apply_selected_product",status:"executed",updated_entity_type:"sales_requirement",updated_entity_id:"r1",applied_fields:["requested_items"],before_values:{},after_values:{},applied_at:"2026-01-01T00:00:00Z",applied_by_user_id:"u1",warnings:[]}),{status:200,headers:{"Content-Type":"application/json"}}));
    vi.stubGlobal("fetch",fetchMock);
    await acceptCopilotRecommendation("rec");
    expect(fetchMock.mock.calls[0][1]?.method).toBe("POST");
    expect(String(fetchMock.mock.calls[0][0])).toContain("/recommendations/rec/accept");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await applyCopilotRecommendation("rec",{confirmed:true,idempotency_key:"explicit-key",action_type:"apply_selected_product",quantity:"2"});
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toMatchObject({confirmed:true,idempotency_key:"explicit-key"});
  });

  it("handles loading, empty, provider, rate-limit, stale, and safe tenant-isolation errors",()=>{
    expect(renderToStaticMarkup(<LoadingState/>)).toContain("Loading");
    expect(renderToStaticMarkup(<EmptyState message="No sessions"/>)).toContain("No sessions");
    expect(friendlyCopilotError(404,"details")).toContain("unavailable");
    expect(friendlyCopilotError(404,"secret tenant metadata")).not.toContain("secret");
    expect(friendlyCopilotError(429,"limited")).toContain("Wait");
    expect(friendlyCopilotError(503,"provider")).toContain("provider");
    expect(friendlyCopilotError(409,"Product changed")).toContain("stale");
  });

  it("finds only completed runs and keeps quotation application explicit",()=>{
    expect(latestRun<CopilotProductResult>(workspace,"product_retrieval")?.candidates).toHaveLength(2);
    const quoteWorkspace={...workspace,session:{...workspace.session,quotation_id:"quote"}};
    expect(recommendationAction(recommendation,quoteWorkspace).action_type).toBe("add_quotation_line");
    expect(recommendationAction(recommendation,workspace).action_type).toBe("apply_selected_product");
    const safe=safeBusinessValues({organization_id:"hidden-org",requested_items:[{product_id:"hidden-resource",sku:"A-1",quantity:2}]});
    expect(safe).toContain("sku: A-1");
    expect(safe).not.toContain("hidden-org");
    expect(safe).not.toContain("hidden-resource");
  });
});
