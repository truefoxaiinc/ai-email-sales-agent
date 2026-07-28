import uuid
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.customer import Customer
from app.models.product import Product, ProductPrice
from app.models.quote import CustomerDiscountRule, CustomerPrice, DeliveryRule, DeliveryRuleType, DiscountType, OrderDiscountRule, QuantityDiscountRule, Quote, QuoteItem, TaxRule

CENT=Decimal("0.01"); VERSION="quote-calculation-v1"
def money(value:Decimal)->Decimal:return value.quantize(CENT,rounding=ROUND_HALF_UP)
def amount(value:Decimal)->str:return f"{money(value):.2f}"
def discount(base:Decimal,kind:DiscountType|None,value:Decimal|None)->Decimal:
    if kind is None or value is None:return Decimal(0)
    result=money(base*value/Decimal(100)) if kind==DiscountType.PERCENTAGE else money(value)
    return min(max(result,Decimal(0)),base)
def active(model,quote):return (model.organization_id==quote.organization_id,model.is_active.is_(True),model.effective_from<=quote.issue_date,or_(model.effective_until.is_(None),model.effective_until>=quote.issue_date))

async def resolve_price(db,item,quote):
    if item.product_id and quote.customer_id:
        row=await db.scalar(select(CustomerPrice).where(*active(CustomerPrice,quote),CustomerPrice.customer_id==quote.customer_id,CustomerPrice.product_id==item.product_id,CustomerPrice.currency==quote.currency,CustomerPrice.minimum_quantity<=item.quantity).order_by(CustomerPrice.minimum_quantity.desc(),CustomerPrice.effective_from.desc()))
        if row:return row.unit_price,"customer_price",str(row.id),str(row.effective_from),str(row.effective_until) if row.effective_until else None
    if item.product_id:
        row=await db.scalar(select(ProductPrice).where(ProductPrice.organization_id==quote.organization_id,ProductPrice.product_id==item.product_id,ProductPrice.currency==quote.currency,ProductPrice.is_active.is_(True),ProductPrice.effective_from<=quote.issue_date,or_(ProductPrice.effective_until.is_(None),ProductPrice.effective_until>=quote.issue_date),ProductPrice.minimum_quantity<=item.quantity).order_by(ProductPrice.minimum_quantity.desc(),ProductPrice.effective_from.desc()))
        if row:return row.unit_price,"organization_product_price",str(row.id),str(row.effective_from),str(row.effective_until) if row.effective_until else None
    if item.manual_unit_price is not None:
        if not item.manual_price_reason:raise ValueError("Manual price requires a reason")
        return item.manual_unit_price,"manual",None,None,None
    raise ValueError("No active price exists for this currency, quantity, and issue date")

async def _line_rules(db,quote,item,product,base):
    q=select(QuantityDiscountRule).where(*active(QuantityDiscountRule,quote),QuantityDiscountRule.minimum_quantity<=item.quantity,or_(QuantityDiscountRule.maximum_quantity.is_(None),QuantityDiscountRule.maximum_quantity>=item.quantity),or_(QuantityDiscountRule.product_id==item.product_id,and_(QuantityDiscountRule.product_id.is_(None),QuantityDiscountRule.product_category==product.category))).order_by(QuantityDiscountRule.priority.desc(),QuantityDiscountRule.created_at.asc())
    qr=await db.scalar(q); qd=discount(base,qr.discount_type,qr.discount_value) if qr else Decimal(0); after=money(base-qd)
    cr=None; cd=Decimal(0)
    if quote.customer_id:
        cr=await db.scalar(select(CustomerDiscountRule).where(*active(CustomerDiscountRule,quote),CustomerDiscountRule.customer_id==quote.customer_id,or_(CustomerDiscountRule.product_id==item.product_id,and_(CustomerDiscountRule.product_id.is_(None),or_(CustomerDiscountRule.product_category.is_(None),CustomerDiscountRule.product_category==product.category)))).order_by(CustomerDiscountRule.priority.desc(),CustomerDiscountRule.created_at.asc()))
        if cr:
            cd=discount(after,cr.discount_type,cr.discount_value)
            if cr.maximum_discount is not None:cd=min(cd,cr.maximum_discount)
    after=money(after-cd); md=discount(after,item.discount_type,item.discount_value)
    if md and not item.manual_discount_reason:raise ValueError("Manual line discount requires a reason")
    return qd,cd,md,qr,cr

async def _delivery(db,quote,net):
    if quote.manual_delivery_charge is not None:
        if not quote.manual_delivery_reason:raise ValueError("Manual delivery charge requires a reason")
        return money(quote.manual_delivery_charge),{"source":"manual","reason":quote.manual_delivery_reason}
    if quote.delivery_method in {"pickup","no_delivery"}:return Decimal(0),{"source":quote.delivery_method}
    rules=list((await db.scalars(select(DeliveryRule).where(*active(DeliveryRule,quote),DeliveryRule.currency==quote.currency).order_by(DeliveryRule.priority.desc(),DeliveryRule.created_at.asc()))).all())
    matches=[]
    for r in rules:
        if r.rule_type==DeliveryRuleType.FIXED:matches.append(r)
        elif r.rule_type==DeliveryRuleType.FREE_THRESHOLD and r.free_threshold is not None and net>=r.free_threshold:matches.append(r)
        elif r.rule_type==DeliveryRuleType.LOCATION and quote.delivery_location and r.location_pattern and r.location_pattern.casefold()==quote.delivery_location.casefold():matches.append(r)
        elif r.rule_type==DeliveryRuleType.POSTCODE and quote.delivery_postcode and r.postcode_pattern and r.postcode_pattern.casefold()==quote.delivery_postcode.casefold():matches.append(r)
    if not matches:return Decimal(0),{"source":"no_matching_rule"}
    top=max(r.priority for r in matches); top_matches=[r for r in matches if r.priority==top]
    if len(top_matches)>1:raise ValueError("Multiple delivery rules match at the same priority")
    r=top_matches[0]; value=Decimal(0) if r.rule_type==DeliveryRuleType.FREE_THRESHOLD else money(r.fixed_fee or Decimal(0))
    return value,{"source":"delivery_rule","rule_id":str(r.id),"rule_type":r.rule_type.value}

async def calculate_quote(db:AsyncSession,quote:Quote)->dict:
    items=list((await db.scalars(select(QuoteItem).where(QuoteItem.organization_id==quote.organization_id,QuoteItem.quote_id==quote.id).order_by(QuoteItem.sort_order))).all())
    if not items:raise ValueError("At least one quotation item is required")
    rows=[];subtotal=Decimal(0);item_discounts=Decimal(0);line_nets=[];products=[]
    for item in items:
        product=await db.scalar(select(Product).where(Product.id==item.product_id,Product.organization_id==quote.organization_id)) if item.product_id else None
        if not product and item.manual_unit_price is None:raise ValueError("Catalog product is unavailable")
        price,source,source_id,effective_from,effective_until=await resolve_price(db,item,quote)
        base=money(item.quantity*price);qd,cd,md,qr,cr=await _line_rules(db,quote,item,product or Product(category=None),base)
        total_discount=money(qd+cd+md);net=money(base-total_discount)
        item.unit_price=price;item.price_source_id=uuid.UUID(source_id) if source_id else None;item.price_source=source;item.line_subtotal=base;item.discount_amount=total_discount;item.taxable_amount=net
        subtotal+=base;item_discounts+=total_discount;line_nets.append(net);products.append(product)
        rows.append({"item_id":str(item.id),"product_id":str(item.product_id) if item.product_id else None,"sku":item.sku_snapshot,"name":item.name_snapshot,"quantity":str(item.quantity),"unit":item.unit,"unit_price":amount(price),"price_source":source,"price_record_id":source_id,"price_effective_from":effective_from,"price_effective_until":effective_until,"base_amount":amount(base),"discounts":{"quantity":{"rule_id":str(qr.id) if qr else None,"amount":amount(qd)},"customer":{"rule_id":str(cr.id) if cr else None,"amount":amount(cd)},"manual":{"amount":amount(md),"reason":item.manual_discount_reason}}})
    net_lines=sum(line_nets,Decimal(0))
    order_rule=await db.scalar(select(OrderDiscountRule).where(*active(OrderDiscountRule,quote),OrderDiscountRule.currency==quote.currency,OrderDiscountRule.minimum_subtotal<=net_lines).order_by(OrderDiscountRule.priority.desc(),OrderDiscountRule.created_at.asc()))
    automatic_order=discount(net_lines,order_rule.discount_type,order_rule.discount_value) if order_rule else Decimal(0)
    after_auto=money(net_lines-automatic_order);manual_order=discount(after_auto,quote.order_discount_type,quote.order_discount_value)
    if manual_order and not quote.manual_order_discount_reason:raise ValueError("Manual order discount requires a reason")
    order_total=money(automatic_order+manual_order)
    delivery,delivery_step=await _delivery(db,quote,money(net_lines-order_total))
    customer=await db.scalar(select(Customer).where(Customer.id==quote.customer_id,Customer.organization_id==quote.organization_id)) if quote.customer_id else None
    tax_exempt=bool(customer and customer.is_tax_exempt and customer.tax_exemption_evidence)
    tax_rule=None if tax_exempt else await db.scalar(select(TaxRule).where(*active(TaxRule,quote),TaxRule.product_category.is_(None)).order_by(TaxRule.priority.desc(),TaxRule.created_at.asc()))
    tax_rate=tax_rule.rate if tax_rule else Decimal(0);taxable_lines=money(net_lines-order_total);tax_base=money(taxable_lines+(delivery if tax_rule and tax_rule.delivery_taxable else Decimal(0)));tax=money(tax_base*tax_rate/Decimal(100));grand=money(taxable_lines+delivery+tax)
    for item,row,net,product in zip(items,rows,line_nets,products,strict=True):
        allocated_order=money(order_total*(net/net_lines)) if net_lines else Decimal(0);line_taxable=money(net-allocated_order)
        taxable=bool(not tax_exempt and tax_rule and (product is None or product.is_taxable));line_tax=money(line_taxable*tax_rate/Decimal(100)) if taxable else Decimal(0)
        item.taxable_amount=line_taxable;item.tax_rate=tax_rate if taxable else Decimal(0);item.tax_amount=line_tax;item.line_total=money(line_taxable+line_tax)
        row.update({"order_discount_allocation":amount(allocated_order),"taxable_amount":amount(line_taxable),"tax_rule_id":str(tax_rule.id) if taxable else None,"tax_rate":str(item.tax_rate),"tax_amount":amount(line_tax),"line_total":amount(item.line_total)})
    snapshot={"currency":quote.currency,"items":rows,"subtotal":amount(subtotal),"item_discount_total":amount(item_discounts),"order_discount_total":amount(order_total),"order_discount":{"automatic_rule_id":str(order_rule.id) if order_rule else None,"automatic_amount":amount(automatic_order),"manual_amount":amount(manual_order),"manual_reason":quote.manual_order_discount_reason},"delivery_total":amount(delivery),"delivery":delivery_step,"tax_total":amount(tax),"tax":{"rule_id":str(tax_rule.id) if tax_rule else None,"rate":str(tax_rate),"taxable_base":amount(tax_base),"delivery_taxable":bool(tax_rule and tax_rule.delivery_taxable),"customer_exempt":tax_exempt},"grand_total":amount(grand),"rounding_policy":"ROUND_HALF_UP","currency_precision":2,"calculation_version":VERSION}
    quote.subtotal=money(subtotal);quote.item_discount_total=money(item_discounts);quote.order_discount_total=order_total;quote.delivery_total=delivery;quote.tax_total=tax;quote.grand_total=grand;quote.tax_rate=tax_rate;quote.calculation_snapshot=snapshot
    await db.flush();return snapshot
