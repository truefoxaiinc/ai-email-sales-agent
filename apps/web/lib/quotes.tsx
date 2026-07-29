import type { Quote, QuoteStatus, UserRole } from "@/types/api";
export function claimQuoteAction(state:{current:boolean}){if(state.current)return false;state.current=true;return true}
export function validQuantity(value:string){return value.trim()!==""&&Number.isFinite(Number(value))&&Number(value)>0}
export function quoteActions(status:QuoteStatus){return {edit:status==="draft"||status==="awaiting_approval",submit:status==="draft",approve:status==="awaiting_approval",reject:status==="awaiting_approval",pdf:status==="approved",email:status==="approved",revision:["approved","rejected","sent","expired"].includes(status)}}
export function validCommercialReason(value:string){return value.trim().length>0}
export function quotePermissions(role:UserRole,status:QuoteStatus,creatorId:string,currentUserId:string,allowSelfApproval=false){
 const state=quoteActions(status);const editor=["admin","sales_manager","sales_agent"].includes(role);const elevated=["admin","sales_manager"].includes(role);const reviewer=["admin","sales_manager","reviewer"].includes(role);const selfBlocked=!allowSelfApproval&&creatorId===currentUserId;
 return {view:true,edit:editor&&state.edit,submit:editor&&state.submit,approve:reviewer&&state.approve&&!selfBlocked,reject:reviewer&&state.reject,commercialOverrides:elevated,pdf:state.pdf,email:editor&&state.email,revision:editor&&state.revision};
}
export function QuoteCalculation({quote}:{quote:Quote}){return <div><h2>Authoritative calculation</h2><dl><dt>Subtotal</dt><dd>{quote.currency} {quote.subtotal}</dd><dt>Discounts</dt><dd>{quote.currency} {quote.item_discount_total} + {quote.order_discount_total}</dd><dt>Delivery</dt><dd>{quote.currency} {quote.delivery_total}</dd><dt>Tax</dt><dd>{quote.currency} {quote.tax_total}</dd><dt>Grand total</dt><dd>{quote.currency} {quote.grand_total}</dd></dl></div>}
