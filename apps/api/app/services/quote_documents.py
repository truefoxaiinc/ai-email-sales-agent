import hashlib, html, io, uuid
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.core.config import get_settings
from app.models.quote import Quote

class LocalQuoteStorage:
    def __init__(self):self.root=Path(get_settings().quotation_storage_path).resolve()
    def save(self,organization_id:uuid.UUID,data:bytes):
        folder=(self.root/str(organization_id)).resolve()
        if self.root not in folder.parents:raise ValueError("Invalid storage path")
        folder.mkdir(parents=True,exist_ok=True);name=f"{uuid.uuid4()}.pdf";path=folder/name;path.write_bytes(data)
        return str(path.relative_to(self.root)),hashlib.sha256(data).hexdigest(),len(data)
    def read(self,relative,expected_hash):
        path=(self.root/relative).resolve()
        if self.root not in path.parents or not path.is_file():raise FileNotFoundError
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected_hash:raise ValueError("Document integrity check failed")
        return data

def _p(value,style):return Paragraph(html.escape(str(value or "")).replace("\n","<br/>"),style)
def _lines(*values):return "<br/>".join(html.escape(str(value or "")) for value in values)
def render_quote_pdf(quote:Quote,organization=None,customer=None,contact=None)->bytes:
    buffer=io.BytesIO();styles=getSampleStyleSheet();small=ParagraphStyle("small",parent=styles["BodyText"],fontSize=8,leading=10);right=ParagraphStyle("right",parent=small,alignment=TA_RIGHT)
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont("Helvetica",8);canvas.setFillColor(colors.HexColor("#64748b"));canvas.drawString(18*mm,12*mm,f"{quote.quote_number} - Version {quote.version_number}");canvas.drawRightString(192*mm,12*mm,f"Page {doc.page}");canvas.restoreState()
    doc=SimpleDocTemplate(buffer,pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=16*mm,bottomMargin=20*mm,title=f"Quotation {quote.quote_number}",author=organization.name if organization else "Sales Team")
    story=[]
    logo=None
    if organization and organization.logo_url:
        candidate=Path(organization.logo_url)
        if candidate.is_file() and candidate.suffix.lower() in {".png",".jpg",".jpeg"}:logo=Image(str(candidate),width=30*mm,height=18*mm,kind="proportional")
    org_lines=[_p(organization.name if organization else "Organization",styles["Heading1"]),_p(getattr(organization,"address",None),small),_p(" | ".join(filter(None,[getattr(organization,"email",None),getattr(organization,"phone",None)])),small)]
    header=Table([[logo or "",org_lines,[_p("QUOTATION",right),_p(quote.quote_number,right),_p(f"Version {quote.version_number}",right)]]],colWidths=[32*mm,88*mm,55*mm]);header.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("BOTTOMPADDING",(0,0),(-1,-1),8),("LINEBELOW",(0,0),(-1,-1),1,colors.HexColor("#2563eb"))]));story += [header,Spacer(1,8*mm)]
    customer_name=getattr(customer,"company_name",None) or "Customer"
    customer_address=getattr(customer,"billing_address",None) or "Not provided"
    delivery_address=getattr(customer,"shipping_address",None) or quote.delivery_location or "Not provided"
    details=Table([[Paragraph("<b>Customer</b>",small),Paragraph("<b>Quotation details</b>",small)],[Paragraph(_lines(customer_name,customer_address,getattr(contact,"full_name",None)),small),Paragraph(_lines(f"Issue date: {quote.issue_date}",f"Valid until: {quote.valid_until}",f"Currency: {quote.currency}",f"Delivery: {delivery_address}"),small)]],colWidths=[88*mm,87*mm]);details.setStyle(TableStyle([("BOX",(0,0),(-1,-1),.5,colors.HexColor("#cbd5e1")),("INNERGRID",(0,0),(-1,-1),.25,colors.HexColor("#e2e8f0")),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#eff6ff")),("VALIGN",(0,0),(-1,-1),"TOP"),("PADDING",(0,0),(-1,-1),6)]));story += [details,Spacer(1,7*mm)]
    rows=[["SKU","Description","Qty","Unit","Unit price","Discount","Tax","Line total"]]
    for item in quote.calculation_snapshot.get("items",[]):rows.append([item.get("sku") or "-",item.get("name") or "",item.get("quantity"),item.get("unit"),item.get("unit_price"),item.get("discounts",{}).get("manual",{}).get("amount","0.00"),item.get("tax_amount"),item.get("line_total")])
    table=Table([[_p(cell,small) for cell in row] for row in rows],repeatRows=1,colWidths=[18*mm,53*mm,14*mm,15*mm,22*mm,20*mm,18*mm,22*mm]);table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#1e3a8a")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#cbd5e1")),("VALIGN",(0,0),(-1,-1),"TOP"),("PADDING",(0,0),(-1,-1),4)]));story += [table,Spacer(1,6*mm)]
    s=quote.calculation_snapshot;totals=[["Subtotal",f"{s['subtotal']} {quote.currency}"],["Item discounts",f"{s['item_discount_total']} {quote.currency}"],["Order discount",f"{s['order_discount_total']} {quote.currency}"],["Delivery",f"{s['delivery_total']} {quote.currency}"],["Tax",f"{s['tax_total']} {quote.currency}"],["GRAND TOTAL",f"{s['grand_total']} {quote.currency}"]]
    totals_table=Table([[_p(a,small),_p(b,right)] for a,b in totals],colWidths=[48*mm,42*mm],hAlign="RIGHT");totals_table.setStyle(TableStyle([("LINEABOVE",(0,-1),(-1,-1),1,colors.HexColor("#2563eb")),("BACKGROUND",(0,-1),(-1,-1),colors.HexColor("#eff6ff")),("PADDING",(0,0),(-1,-1),5)]));story += [totals_table,Spacer(1,7*mm)]
    for title,value in (("Payment terms",quote.payment_terms),("Delivery terms",quote.delivery_terms),("Warranty terms",quote.warranty_terms),("Customer notes",quote.customer_notes)):story += [Paragraph(f"<b>{html.escape(title)}</b>",small),_p(value or "Not specified",small),Spacer(1,2*mm)]
    story += [Spacer(1,5*mm),_p(f"Approved by: {quote.approved_by_user_id} on {quote.approved_at}",small)]
    doc.build(story,onFirstPage=footer,onLaterPages=footer);return buffer.getvalue()
