"""Read the text stored inside a PDF, without any AI. This is our second opinion."""

import re
import subprocess
import unicodedata
from decimal import Decimal

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
# Spaces, invisible direction marks, vowel signs and the stretching letter.
NOISE = re.compile("[\\s\u200e\u200f\u202a-\u202e\u2066-\u2069\u064b-\u0652\u0640]")
NUMBER = re.compile(r"(?<![\d.,])\d[\d,]*(?:\.\d+)?(?![\d.,]*\d)")
MONTHS = [names.split("|") for names in (
    "january|يناير", "february|فبراير", "march|مارس", "april|أبريل", "may|مايو", "june|يونيو",
    "july|يوليو", "august|أغسطس", "september|سبتمبر", "october|أكتوبر", "november|نوفمبر",
    "december|ديسمبر")]


def squeeze(text):
    """Remove spaces and marks, because PDF extraction can split Arabic words."""
    text = unicodedata.normalize("NFKC", text).translate(ARABIC_DIGITS)
    return NOISE.sub("", text).lower()


class PdfText:
    def __init__(self, raw):
        self.squeezed = squeeze(raw)
        plain = unicodedata.normalize("NFKC", raw).translate(ARABIC_DIGITS)
        self.numbers = {Decimal(n.replace(",", "")) for n in NUMBER.findall(plain)}

    @classmethod
    def read(cls, path):
        return cls(subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True,
                                  capture_output=True, text=True).stdout)

    def is_empty(self):
        return not self.squeezed

    def has_words(self, words):
        return squeeze(words) in self.squeezed

    def has_number(self, number):
        return number in self.numbers

    def has_date(self, year, month, day):
        """Look for 5 July 2026 in either language, 2026-07-05 or 05/07/2026."""
        names = "|".join(squeeze(name) for name in MONTHS[month - 1])
        # In Arabic lines the colon after the label can land next to the day.
        patterns = (rf"(?<!\d)0?{day}:?(?:{names}),?{year}(?!\d)",
                    rf"(?<!\d){year}-{month:02d}-{day:02d}(?!\d)",
                    rf"(?<!\d)0?{day}[/.]0?{month}[/.]{year}(?!\d)")
        return any(re.search(pattern, self.squeezed) for pattern in patterns)
