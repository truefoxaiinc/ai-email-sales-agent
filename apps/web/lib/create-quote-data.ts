export interface BuilderItem {
  id:string; name:string; description:string; unitPriceCents:number; quantity:number;
  discountPercent:number; taxPercent:number; color:string;
}

export const catalogItems:BuilderItem[]=[
  {id:"email-automation",name:"AI Email Automation",description:"Automate personalized emails and follow-ups",unitPriceCents:400000,quantity:1,discountPercent:0,taxPercent:0,color:"bg-violet-600"},
  {id:"quote-generation",name:"Quote Generation",description:"Create accurate and professional quotes in seconds",unitPriceCents:300000,quantity:1,discountPercent:0,taxPercent:0,color:"bg-emerald-500"},
  {id:"crm-integration",name:"CRM Integration",description:"Seamless integration with your CRM system",unitPriceCents:350000,quantity:1,discountPercent:0,taxPercent:0,color:"bg-blue-600"},
  {id:"advanced-analytics",name:"Advanced Analytics",description:"Track performance and get actionable insights",unitPriceCents:195000,quantity:1,discountPercent:0,taxPercent:0,color:"bg-orange-500"},
];

export function lineValues(item:BuilderItem){
  const subtotal=item.quantity*item.unitPriceCents;
  const discount=Math.round(subtotal*item.discountPercent/100);
  const taxable=subtotal-discount;
  const tax=Math.round(taxable*item.taxPercent/100);
  return {subtotal,discount,tax,total:taxable+tax};
}
export const formatCents=(cents:number)=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(cents/100);
