import type { Quote, User } from "@/types/api";

const makeItem = (id:string,name:string,description:string,price:string,sort:number) => ({
  id, product_id:null, sku_snapshot:null, name_snapshot:name, description_snapshot:description,
  quantity:"1", unit:"unit", currency:"USD", unit_price:price, manual_unit_price:null,
  manual_price_reason:null, price_source:"organization_price", discount_type:null,
  discount_value:null, discount_amount:"0.00", taxable_amount:price, tax_rate:"0.00",
  tax_amount:"0.00", line_subtotal:price, line_total:price, sort_order:sort,
});

export const referenceQuote: Quote = {
  id:"QT-1026",organization_id:"reference",sales_requirement_id:"reference",customer_id:null,
  customer_contact_id:null,email_thread_id:"reference",quote_number:"QT-1026",version_number:1,
  status:"approved",currency:"USD",issue_date:"2025-05-18",valid_until:"2025-05-31",
  subtotal:"12450.00",item_discount_total:"0.00",order_discount_total:"0.00",
  delivery_total:"0.00",tax_total:"0.00",grand_total:"12450.00",payment_terms:"Due within 30 days",
  delivery_terms:"Delivery schedule to be confirmed",warranty_terms:"Standard service warranty",
  internal_notes:null,customer_notes:null,calculation_snapshot:{},created_by_user_id:"reference-user",
  approved_by_user_id:"reference-user",rejection_reason:null,email_draft_id:null,
  created_at:"2025-05-18T10:00:00Z",updated_at:"2025-05-20T10:00:00Z",
  items:[
    makeItem("item-1","AI Email Automation","Automate personalized emails and follow-ups","4000.00",1),
    makeItem("item-2","Quote Generation","Create accurate and professional quotes in seconds","3000.00",2),
    makeItem("item-3","CRM Integration","Seamless integration with your CRM system","3500.00",3),
    makeItem("item-4","Advanced Analytics","Track performance and get actionable insights","1950.00",4),
  ],
};

export const referenceUser: User = {
  id:"reference-user",organization_id:"reference",full_name:"Rahul Sharma",email:"rahul@acme.com",
  role:"admin",is_active:true,created_at:"2025-05-01T00:00:00Z",updated_at:"2025-05-01T00:00:00Z",
};
