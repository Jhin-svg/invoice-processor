"""Draw the invoices as PDFs with a headless browser."""

import io
import os
import shutil

from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

from .config import DATA, ORIGINAL, SETS
from .templates import invoice_html

FIXED_DATE = "D:20261228000000Z"


def save_pdf(data, path):
    """Replace the "created at" stamps so two runs give identical bytes."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(data)))
    writer.metadata = None
    writer.add_metadata({"/Producer": "testdata", "/CreationDate": FIXED_DATE, "/ModDate": FIXED_DATE})
    writer.write(path)


def open_page(browser, html, name, **options):
    """Load HTML and stop if any text would be cut off by the page edge."""
    page = browser.new_page(viewport={"width": 794, "height": 1123}, **options)
    page.set_content(html, wait_until="load")
    page.evaluate("document.fonts.ready.then(() => true)")
    overflow = page.evaluate("""() => [...document.querySelectorAll('.content')]
        .map((c, i) => [i + 1, c.scrollHeight - c.clientHeight, c.scrollWidth - c.clientWidth])
        .filter(([, down, across]) => down > 1 || across > 1)""")
    if overflow:
        raise RuntimeError(f"{name}: text does not fit [page, px down, px across]: {overflow}")
    return page


def html_to_pdf(browser, html, path):
    page = open_page(browser, html, path.name)
    expected = page.locator(".page").count()
    data = page.pdf(prefer_css_page_size=True, print_background=True, tagged=False)
    page.close()
    pages = len(PdfReader(io.BytesIO(data)).pages)
    if pages != expected:
        raise RuntimeError(f"{path.name}: expected {expected} pages, got {pages}")
    save_pdf(data, path)


def html_to_scan(browser, html, path, blur):
    """Imitate a scanner: a grey, slightly tilted picture with no text inside."""
    page = open_page(browser, html, path.name, device_scale_factor=2)
    shot = Image.open(io.BytesIO(page.screenshot())).convert("L")
    page.close()
    tilted = shot.point(lambda v: v * 235 // 255).rotate(
        1.2, resample=Image.Resampling.BICUBIC, fillcolor=215)
    if blur:
        tilted = tilted.filter(ImageFilter.GaussianBlur(blur))
    buffer = io.BytesIO()
    tilted.save(buffer, "PDF", resolution=shot.width / 8.27)  # 8.27 inches = A4 width
    save_pdf(buffer.getvalue(), path)


def render_all(facts, invoices):
    for name in SETS:
        shutil.rmtree(DATA / name, ignore_errors=True)
        (DATA / name).mkdir(parents=True)
    suppliers = {s["id"]: s for s in facts["suppliers"]}
    with sync_playwright() as p:
        # CHROMIUM_PATH is optional: use it to point at your own Chrome.
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        for invoice in invoices:
            path = DATA / invoice["set"] / f"{invoice['id']}.pdf"
            if invoice.get("original"):  # copied, never redrawn
                shutil.copyfile(ORIGINAL / path.name, path)
                continue
            html = invoice_html(invoice, suppliers[invoice["supplier_id"]], facts["buyer"])
            if invoice["scan"]:
                html_to_scan(browser, html, path, invoice["blur"])
            else:
                html_to_pdf(browser, html, path)
        browser.close()
