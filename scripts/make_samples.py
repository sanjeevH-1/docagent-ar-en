"""Generate the synthetic sample documents in data/samples/.

Every company, person, address, tax number and amount here is made up.
The output PDFs are released under CC0 together with this script, so the
demo never touches real client data.

Run:  python scripts/make_samples.py
Needs: playwright with Chromium, and an Arabic font such as Noto Naskh Arabic
(`apt-get install fonts-noto-core`). Chromium does the Arabic shaping and
right-to-left layout, and the PDFs keep a real text layer.
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "data" / "samples"

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: 'Noto Sans', 'Noto Naskh Arabic', 'DejaVu Sans', sans-serif; font-size: 11pt; color: #111; }
[dir=rtl] body, body[dir=rtl] { font-family: 'Noto Naskh Arabic', 'Noto Sans Arabic', 'DejaVu Sans', serif; font-size: 12pt; }
h1 { font-size: 20pt; margin: 0 0 4mm; }
h2 { font-size: 13pt; margin: 6mm 0 2mm; border-bottom: 1px solid #999; }
table { width: 100%; border-collapse: collapse; margin: 3mm 0; }
th, td { border: 1px solid #888; padding: 2mm; text-align: start; vertical-align: top; }
th { background: #eee; }
.num { text-align: end; }
.meta td { border: none; padding: 0.6mm 2mm 0.6mm 0; }
.page { page-break-after: always; }
.page:last-child { page-break-after: auto; }
.small { font-size: 9pt; color: #444; }
span[dir=rtl] { font-family: 'Noto Naskh Arabic', 'Noto Sans Arabic', serif; unicode-bidi: isolate; }
.cols { display: flex; gap: 8mm; }
.cols > div { flex: 1; }
"""


def html(body: str, lang: str = "en", rtl: bool = False) -> str:
    d = ' dir="rtl"' if rtl else ""
    return f'<!doctype html><html lang="{lang}"{d}><head><meta charset="utf-8"><style>{CSS}</style></head><body{d}>{body}</body></html>'


FOOTER_EN = '<p class="small">SYNTHETIC SAMPLE DOCUMENT - fictional data for demo purposes only.</p>'
FOOTER_AR = '<p class="small">مستند تجريبي مُصطنع - بيانات وهمية لأغراض العرض فقط.</p>'

DOCS: dict[str, str] = {}

# --------------------------------------------------------------------------
# 1. English invoice, 2 pages
# --------------------------------------------------------------------------
DOCS["invoice_en_northwind_INV-2024-0417.pdf"] = html(f"""
<div class="page">
<h1>INVOICE</h1>
<table class="meta">
<tr><td><b>Invoice No:</b></td><td>INV-2024-0417</td></tr>
<tr><td><b>Invoice Date:</b></td><td>12 March 2024</td></tr>
<tr><td><b>Due Date:</b></td><td>11 April 2024</td></tr>
<tr><td><b>PO Number:</b></td><td>PO-88213</td></tr>
</table>
<div class="cols">
<div><h2>From (Supplier)</h2>
Northwind Analytics Ltd.<br>14 Harbour Street, Leeds LS1 4AB, United Kingdom<br>VAT Reg. No: GB 123 4567 89</div>
<div><h2>Bill To (Customer)</h2>
Blue Dune Trading LLC<br>Office 902, Marina Tower, Dubai, UAE<br>TRN: 100234567800003</div>
</div>
<h2>Line Items</h2>
<table>
<tr><th>#</th><th>Description</th><th class="num">Qty</th><th class="num">Unit Price (GBP)</th><th class="num">Amount (GBP)</th></tr>
<tr><td>1</td><td>Data pipeline setup (fixed fee)</td><td class="num">1</td><td class="num">4,500.00</td><td class="num">4,500.00</td></tr>
<tr><td>2</td><td>Dashboard development (hours)</td><td class="num">32</td><td class="num">85.00</td><td class="num">2,720.00</td></tr>
<tr><td>3</td><td>Cloud hosting, March 2024</td><td class="num">1</td><td class="num">380.00</td><td class="num">380.00</td></tr>
</table>
<table class="meta" style="width:55%;margin-left:auto">
<tr><td>Subtotal</td><td class="num">GBP 7,600.00</td></tr>
<tr><td>VAT (20%)</td><td class="num">GBP 1,520.00</td></tr>
<tr><td><b>Total Due</b></td><td class="num"><b>GBP 9,120.00</b></td></tr>
</table>
{FOOTER_EN}
</div>
<div class="page">
<h2>Payment Terms</h2>
<p>Payment is due within 30 days of the invoice date (Net 30). A late payment fee of 1.5% per month
will be charged on overdue balances. Please quote the invoice number INV-2024-0417 as the payment reference.</p>
<h2>Bank Details</h2>
<table class="meta">
<tr><td>Bank:</td><td>Example Commerce Bank plc</td></tr>
<tr><td>Account Name:</td><td>Northwind Analytics Ltd.</td></tr>
<tr><td>IBAN:</td><td>GB00 EXMP 0000 0000 1234 56</td></tr>
<tr><td>SWIFT/BIC:</td><td>EXMPGB2L</td></tr>
</table>
<h2>Notes</h2>
<p>Dashboard hours cover the period 1-29 March 2024. Hosting will be invoiced monthly in arrears.
Questions about this invoice: accounts@northwind.example</p>
{FOOTER_EN}
</div>
""")

# --------------------------------------------------------------------------
# 2. Arabic tax invoice, 2 pages (KSA-style simplified e-invoice layout)
# --------------------------------------------------------------------------
DOCS["invoice_ar_alnakheel_INV-1445-0981.pdf"] = html(f"""
<div class="page">
<h1>فاتورة ضريبية</h1>
<table class="meta">
<tr><td><b>رقم الفاتورة:</b></td><td>INV-1445-0981</td></tr>
<tr><td><b>تاريخ الفاتورة:</b></td><td>2024-05-20</td></tr>
<tr><td><b>تاريخ الاستحقاق:</b></td><td>2024-06-19</td></tr>
</table>
<div class="cols">
<div><h2>المورّد</h2>
شركة النخيل للتقنية المحدودة<br>طريق الملك فهد، الرياض 12271، المملكة العربية السعودية<br>الرقم الضريبي: 300000000000003</div>
<div><h2>العميل</h2>
مؤسسة الواحة للتجارة<br>شارع التحلية، جدة، المملكة العربية السعودية<br>الرقم الضريبي: 310000000000009</div>
</div>
<h2>تفاصيل البنود</h2>
<table>
<tr><th>#</th><th>الوصف</th><th class="num">الكمية</th><th class="num">سعر الوحدة (ريال)</th><th class="num">المبلغ (ريال)</th></tr>
<tr><td>1</td><td>أجهزة حاسب محمول</td><td class="num">10</td><td class="num">3,200.00</td><td class="num">32,000.00</td></tr>
<tr><td>2</td><td>تركيب وإعداد الشبكة</td><td class="num">1</td><td class="num">4,500.00</td><td class="num">4,500.00</td></tr>
<tr><td>3</td><td>دعم فني لمدة سنة</td><td class="num">1</td><td class="num">6,000.00</td><td class="num">6,000.00</td></tr>
</table>
<table class="meta" style="width:55%;margin-right:auto">
<tr><td>المجموع قبل الضريبة</td><td class="num">42,500.00 ريال</td></tr>
<tr><td>ضريبة القيمة المضافة (15%)</td><td class="num">6,375.00 ريال</td></tr>
<tr><td><b>الإجمالي المستحق</b></td><td class="num"><b>48,875.00 ريال</b></td></tr>
</table>
{FOOTER_AR}
</div>
<div class="page">
<h2>شروط الدفع</h2>
<p>يستحق السداد خلال 30 يوماً من تاريخ الفاتورة. في حال التأخر عن السداد تُفرض غرامة بنسبة 2% شهرياً على المبلغ المتأخر.
يرجى ذكر رقم الفاتورة INV-1445-0981 عند التحويل.</p>
<h2>بيانات الحساب البنكي</h2>
<table class="meta">
<tr><td>البنك:</td><td>بنك المثال التجاري</td></tr>
<tr><td>اسم الحساب:</td><td>شركة النخيل للتقنية المحدودة</td></tr>
<tr><td>رقم الآيبان:</td><td>SA00 0000 0000 0000 0000 1234</td></tr>
</table>
<h2>الضمان</h2>
<p>تشمل الأجهزة ضماناً من الشركة المصنعة لمدة سنتين. الدعم الفني متاح من الأحد إلى الخميس من الساعة 8 صباحاً حتى 5 مساءً.</p>
{FOOTER_AR}
</div>
""", lang="ar", rtl=True)

# --------------------------------------------------------------------------
# 3. Bilingual (English / Arabic) invoice, 1 page - common in the Gulf
# --------------------------------------------------------------------------
DOCS["invoice_bilingual_gulfstar_GS-7781.pdf"] = html(f"""
<div class="page">
<h1>TAX INVOICE / <span dir="rtl">فاتورة ضريبية</span></h1>
<table>
<tr><th>Invoice No / رقم الفاتورة</th><td>GS-7781</td></tr>
<tr><th>Date / التاريخ</th><td>2024-09-03</td></tr>
<tr><th>Due Date / تاريخ الاستحقاق</th><td>2024-09-17</td></tr>
<tr><th>Seller / البائع</th><td>Gulf Star Logistics FZE / <span dir="rtl">جلف ستار للخدمات اللوجستية م.م.ح</span><br>TRN: 100987654300003</td></tr>
<tr><th>Buyer / المشتري</th><td>Crescent Foods LLC / <span dir="rtl">شركة الهلال للأغذية ذ.م.م</span><br>TRN: 100555444300003</td></tr>
</table>
<table>
<tr><th>Description / الوصف</th><th class="num">Qty / الكمية</th><th class="num">Rate (AED)</th><th class="num">Amount (AED)</th></tr>
<tr><td>Refrigerated container freight Jebel Ali - Muscat / <span dir="rtl">شحن حاوية مبردة</span></td><td class="num">2</td><td class="num">5,750.00</td><td class="num">11,500.00</td></tr>
<tr><td>Customs clearance / <span dir="rtl">تخليص جمركي</span></td><td class="num">1</td><td class="num">850.00</td><td class="num">850.00</td></tr>
</table>
<table class="meta" style="width:60%;margin-left:auto">
<tr><td>Subtotal / المجموع الفرعي</td><td class="num">AED 12,350.00</td></tr>
<tr><td>VAT 5% / ضريبة القيمة المضافة 5%</td><td class="num">AED 617.50</td></tr>
<tr><td><b>Total / الإجمالي</b></td><td class="num"><b>AED 12,967.50</b></td></tr>
</table>
<p>Payment terms: 14 days from invoice date. / <span dir="rtl">شروط الدفع: 14 يوماً من تاريخ الفاتورة.</span></p>
{FOOTER_EN}
</div>
""")

# --------------------------------------------------------------------------
# 4. English service agreement, 3 pages
# --------------------------------------------------------------------------
DOCS["contract_en_msa_northwind_bluedune.pdf"] = html(f"""
<div class="page">
<h1>MASTER SERVICES AGREEMENT</h1>
<p>This Master Services Agreement (the "Agreement") is entered into on <b>1 February 2024</b> (the "Effective Date")
between <b>Northwind Analytics Ltd.</b>, a company registered in England and Wales with company number 01234567
(the "Provider"), and <b>Blue Dune Trading LLC</b>, a limited liability company registered in Dubai, UAE (the "Client").</p>
<h2>1. Services</h2>
<p>1.1 The Provider shall deliver data engineering and analytics services as described in each Statement of Work ("SOW")
signed by both parties. 1.2 Each SOW forms part of this Agreement.</p>
<h2>2. Term</h2>
<p>2.1 This Agreement starts on the Effective Date and continues for an initial term of <b>twenty-four (24) months</b>,
ending on 31 January 2026, unless terminated earlier under Section 9.
2.2 It renews automatically for successive twelve (12) month periods unless either party gives at least
<b>sixty (60) days'</b> written notice of non-renewal before the end of the current term.</p>
<h2>3. Fees and Payment</h2>
<p>3.1 The Client shall pay the fees set out in each SOW. The estimated total contract value for the initial term
is <b>GBP 180,000</b>. 3.2 Invoices are payable within thirty (30) days of receipt.
3.3 Late payments accrue interest at 1.5% per month.</p>
{FOOTER_EN}
</div>
<div class="page">
<h2>4. Confidentiality</h2>
<p>Each party shall keep the other party's Confidential Information secret and use it only to perform this Agreement.
This obligation survives for three (3) years after termination.</p>
<h2>5. Data Protection</h2>
<p>The Provider shall process personal data only on documented instructions from the Client and in line with
applicable data protection law, including the UK GDPR.</p>
<h2>6. Intellectual Property</h2>
<p>All deliverables created specifically for the Client under an SOW become the Client's property upon full payment.
The Provider keeps ownership of its pre-existing tools and know-how.</p>
<h2>7. Limitation of Liability</h2>
<p>Except for breach of confidentiality, each party's total liability under this Agreement is limited to the
<b>total fees paid in the twelve (12) months</b> before the claim. Neither party is liable for indirect or consequential loss.</p>
<h2>8. Service Levels</h2>
<p>The Provider shall respond to priority-1 incidents within four (4) business hours.</p>
{FOOTER_EN}
</div>
<div class="page">
<h2>9. Termination</h2>
<p>9.1 Either party may terminate for convenience with <b>ninety (90) days'</b> written notice.
9.2 Either party may terminate immediately if the other commits a material breach that is not remedied within
thirty (30) days of written notice.</p>
<h2>10. Governing Law and Jurisdiction</h2>
<p>This Agreement is governed by the <b>laws of England and Wales</b>. Disputes shall be referred to the courts of London.</p>
<h2>Signatures</h2>
<table>
<tr><th>For Northwind Analytics Ltd.</th><th>For Blue Dune Trading LLC</th></tr>
<tr><td>Name: Amelia Hart<br>Title: Director<br>Date: 1 February 2024</td>
<td>Name: Omar Haddad<br>Title: General Manager<br>Date: 1 February 2024</td></tr>
</table>
{FOOTER_EN}
</div>
""")

# --------------------------------------------------------------------------
# 5. Arabic service contract, 3 pages
# --------------------------------------------------------------------------
DOCS["contract_ar_maintenance_alnakheel_alwaha.pdf"] = html(f"""
<div class="page">
<h1>عقد صيانة وتقديم خدمات تقنية</h1>
<p>أُبرم هذا العقد بتاريخ <b>2024-04-01</b> بين كل من:</p>
<p><b>الطرف الأول (مقدم الخدمة):</b> شركة النخيل للتقنية المحدودة، سجل تجاري رقم 1010000000، ومقرها الرياض.</p>
<p><b>الطرف الثاني (العميل):</b> مؤسسة الواحة للتجارة، سجل تجاري رقم 4030000000، ومقرها جدة.</p>
<h2>البند الأول: موضوع العقد</h2>
<p>يلتزم الطرف الأول بتقديم خدمات الصيانة الدورية والدعم الفني لأجهزة الحاسب والشبكات الخاصة بالطرف الثاني في فرعيه بجدة ومكة المكرمة.</p>
<h2>البند الثاني: مدة العقد</h2>
<p>مدة هذا العقد <b>سنة ميلادية واحدة</b> تبدأ من 2024-04-01 وتنتهي في 2025-03-31،
ويتجدد تلقائياً لمدة مماثلة ما لم يُخطر أحد الطرفين الآخر كتابياً برغبته في عدم التجديد قبل <b>ثلاثين (30) يوماً</b> على الأقل من تاريخ انتهائه.</p>
{FOOTER_AR}
</div>
<div class="page">
<h2>البند الثالث: قيمة العقد وطريقة الدفع</h2>
<p>القيمة الإجمالية لهذا العقد <b>72,000 ريال سعودي</b> (اثنان وسبعون ألف ريال) غير شاملة ضريبة القيمة المضافة،
تُدفع على أقساط شهرية متساوية قيمة كل منها 6,000 ريال، خلال عشرة أيام من بداية كل شهر.</p>
<h2>البند الرابع: التزامات الطرف الأول</h2>
<p>1. الاستجابة لبلاغات الأعطال الطارئة خلال <b>ست (6) ساعات</b> عمل. 2. تنفيذ زيارة صيانة وقائية مرة كل شهر.
3. توفير قطع الغيار الأصلية على نفقة الطرف الثاني بعد موافقته الكتابية.</p>
<h2>البند الخامس: السرية</h2>
<p>يلتزم الطرفان بالمحافظة على سرية جميع المعلومات والبيانات التي يطلعان عليها بموجب هذا العقد، ويستمر هذا الالتزام لمدة سنتين بعد انتهاء العقد.</p>
<h2>البند السادس: الغرامات</h2>
<p>في حال تأخر الطرف الأول عن الاستجابة في المدة المحددة، يحق للطرف الثاني خصم 500 ريال عن كل يوم تأخير، بحد أقصى 10% من قيمة العقد.</p>
{FOOTER_AR}
</div>
<div class="page">
<h2>البند السابع: إنهاء العقد</h2>
<p>يحق لأي من الطرفين إنهاء هذا العقد بإشعار كتابي مدته <b>ستون (60) يوماً</b>، كما يحق للطرف الثاني إنهاؤه فوراً في حال إخلال الطرف الأول بالتزاماته إخلالاً جوهرياً.</p>
<h2>البند الثامن: القانون الواجب التطبيق</h2>
<p>يخضع هذا العقد <b>لأنظمة المملكة العربية السعودية</b>، وتختص المحاكم المختصة في مدينة الرياض بالفصل في أي نزاع ينشأ عنه.</p>
<h2>التوقيعات</h2>
<table>
<tr><th>الطرف الأول</th><th>الطرف الثاني</th></tr>
<tr><td>الاسم: خالد العتيبي<br>الصفة: المدير التنفيذي</td><td>الاسم: سارة الحربي<br>الصفة: مديرة المشتريات</td></tr>
</table>
{FOOTER_AR}
</div>
""", lang="ar", rtl=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        # CHROMIUM_PATH lets you point at an existing Chromium/Chrome binary.
        exe = os.environ.get("CHROMIUM_PATH")
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        page = browser.new_page()
        for name, content in DOCS.items():
            page.set_content(content, wait_until="load")
            page.pdf(path=str(OUT / name), format="A4", print_background=True, prefer_css_page_size=True)
            print("wrote", OUT / name)
        browser.close()


if __name__ == "__main__":
    main()
