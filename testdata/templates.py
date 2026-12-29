"""Turn facts into HTML. A browser then draws it, so Arabic is shaped correctly."""

import base64
import re
from decimal import Decimal

from .config import FONTS

MONTHS_EN = ("January February March April May June July August "
             "September October November December").split()
MONTHS_AR = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()
FOOTER_EN = "SAMPLE - FAKE DATA"
FOOTER_AR = "عينة - بيانات وهمية"


def font_face(family, file_name, weight):
    """Embed the font in the HTML so output does not depend on installed fonts."""
    data = base64.b64encode((FONTS / file_name).read_bytes()).decode()
    return (f"@font-face{{font-family:'{family}';font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


def style():
    """One stylesheet for all documents."""
    fonts = "".join(
        font_face("DocLatin", f"noto-sans-latin-{w}-normal.woff2", w)
        + font_face("DocArabic", f"amiri-arabic-{w}-normal.woff2", w)
        for w in (400, 700))
    return fonts + """
@page { size: A4; margin: 0 }
* { box-sizing: border-box }
body { margin: 0; font: 10.5pt/1.5 'DocLatin', 'DocArabic'; color: #111 }
.page { width: 210mm; height: 296.8mm; padding: 14mm 15mm 8mm; display: flex;
        flex-direction: column; break-after: page; overflow: hidden }
.content { flex: 1; min-height: 0; overflow: hidden }
.footer { text-align: center; font-size: 8.5pt; color: #777; border-top: 1px solid #ccc; padding-top: 2mm }
h1 { font-size: 17pt; margin: 0 0 5mm; text-align: center }
h3 { font-size: 11pt; margin: 4mm 0 1mm }
p { margin: 0 0 2mm; text-align: justify }
[dir=rtl] { font-size: 11.5pt; line-height: 1.75 }
table { width: 100%; border-collapse: collapse; margin: 5mm 0 }
th, td { border: 1px solid #999; padding: 1.5mm 2mm; text-align: start; vertical-align: top }
th { background: #eee }
th.num { white-space: normal }
th:first-child { width: 40% }
.totals th:first-child { width: auto }
.num { text-align: end; white-space: nowrap }
.boxes { display: flex; gap: 8mm; margin-bottom: 4mm }
.boxes > div { flex: 1 }
.totals { width: 62%; margin-inline-start: auto }
.ghost { color: #fff; font-size: 1.5pt }
"""


def ltr(text):
    """Keep numbers, codes and emails left-to-right inside Arabic text."""
    return f'<bdi dir="ltr">{text}</bdi>'


def show_date(iso, lang):
    """Split the text ourselves, because some test dates (31 November) do not exist."""
    if iso is None:
        return ""
    year, month, day = map(int, iso.split("-"))
    return f"{day} {(MONTHS_AR if lang == 'ar' else MONTHS_EN)[month - 1]} {year}"


def show_money(value):
    return "" if value is None else ltr(f"{Decimal(value):,.3f}")


def arabic_digits(page):
    """Write amounts and dates as ١٢٣ instead of 123. Codes, phones and tags keep their digits."""
    digits = str.maketrans("0123456789.,", "٠١٢٣٤٥٦٧٨٩٫٬")
    page = re.sub(r'(?<=<bdi dir="ltr">)[\d.,]+(?=%?</bdi>)',
                  lambda m: m[0] if len(m[0]) == 15 else m[0].translate(digits), page)
    return re.sub(rf"\d+ (?:{'|'.join(MONTHS_AR)}) \d+", lambda m: m[0].translate(digits), page)


def document(pages, lang):
    """Wrap page bodies, each with the fake-data footer."""
    footer = {"en": FOOTER_EN, "ar": FOOTER_AR, "bi": f"{FOOTER_EN} | {FOOTER_AR}"}[lang]
    direction = "rtl" if lang == "ar" else "ltr"
    body = "".join(f'<section class="page"><div class="content">{page}</div>'
                   f'<div class="footer">{footer}</div></section>' for page in pages)
    return (f'<!doctype html><html dir="{direction}"><head><meta charset="utf-8">'
            f"<style>{style()}</style></head><body>{body}</body></html>")


def invoice_html(invoice, supplier, buyer):
    """One-page tax invoice in English, Arabic or both."""
    lang = invoice["language"]

    def label(en, ar):
        if lang == "bi":
            return f"{en} / <bdi>{ar}</bdi>"
        return ar if lang == "ar" else en

    def both(record, field):
        if lang == "bi":
            return f'{record[field + "_en"]}<br><bdi dir="rtl">{record[field + "_ar"]}</bdi>'
        return record[f"{field}_{lang}"]

    def when(iso):
        return show_date(iso, "ar" if lang == "ar" else "en")

    rows = "".join(
        f'<tr><td>{both(line, "description")}</td>'
        f'<td class="num">{ltr(line["quantity"])}</td>'
        f'<td class="num">{show_money(line["unit_price"])}</td>'
        f'<td class="num">{show_money(line["line_total"])}</td></tr>'
        for line in invoice["lines"])
    currency = label("BHD", "د.ب")
    page = f"""
<h1>{label("Tax Invoice", "فاتورة ضريبية")}</h1>
<div class="boxes">
  <div><h3>{label("Supplier", "المورِّد")}</h3><b>{both(supplier, "name")}</b><br>
    {both(supplier, "address")}<br>
    {label("VAT number", "الرقم الضريبي")}: {ltr(supplier["vat_number"])}<br>
    {label("Phone", "الهاتف")}: {ltr(supplier["phone"])}<br>{ltr(supplier["email"])}</div>
  <div><h3>{label("Bill to", "العميل")}</h3><b>{both(buyer, "name")}</b><br>{both(buyer, "address")}</div>
</div>
<p>{label("Invoice number", "رقم الفاتورة")}: <b>{ltr(invoice["number"] or "")}</b><br>
{label("Issue date", "تاريخ الإصدار")}: {when(invoice["issue_date"])}<br>
{label("Due date", "تاريخ الاستحقاق")}: {when(invoice["due_date"])}</p>
<table><tr><th>{label("Description", "الوصف")}</th><th class="num">{label("Qty", "الكمية")}</th>
<th class="num">{label("Unit price excl. VAT", "سعر الوحدة دون الضريبة")}</th>
<th class="num">{label("Line total", "الإجمالي")}</th></tr>{rows}</table>
<table class="totals">
<tr><td>{label("Subtotal", "المجموع قبل الضريبة")} ({currency})</td><td class="num">{show_money(invoice["subtotal"])}</td></tr>
<tr><td>{label("VAT rate", "نسبة الضريبة")}</td><td class="num">{ltr("10%")}</td></tr>
<tr><td>{label("VAT amount", "قيمة ضريبة القيمة المضافة")} ({currency})</td><td class="num">{show_money(invoice["vat_amount"])}</td></tr>
<tr><th>{label("Total incl. VAT", "الإجمالي شامل الضريبة")} ({currency})</th><th class="num">{show_money(invoice["total"])}</th></tr>
</table>"""
    note = invoice.get("note")
    if note:  # white and tiny when hidden: a person can't see it, but a program can read it
        page += f'<p class="{"" if note["visible"] else "ghost"}">{note["text"]}</p>'
    if invoice.get("arabic_digits"):
        page = arabic_digits(page)
    return document([page], lang)
