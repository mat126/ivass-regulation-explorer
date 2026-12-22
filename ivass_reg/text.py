"""Text helpers: folding and Italian dates."""
from __future__ import annotations

import re
import unicodedata

MONTHS = {"gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6, "luglio": 7,
          "agosto": 8, "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12}
MONTH_RE = "|".join(MONTHS)
# "3 luglio 2018", "1° gennaio 2013", "11 dicembre 2026" (the caller strips "del", "dell'")
DATE_RE = re.compile(rf"\b(\d{{1,2}})\s*(?:°|º|o)?\s+({MONTH_RE})\s+(\d{{4}})\b", re.I)
NUMERIC_DATE_RE = re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b")


def clean_space(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def fold(text: str | None) -> str:
    """Lowercase, accents removed, apostrophes and quotes as spaces, single spaces."""
    t = unicodedata.normalize("NFKD", text or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[’'`´\"“”«»]", " ", t)
    return clean_space(t)


def parse_it_date(text: str | None) -> str | None:
    """First Italian date in the text as YYYY-MM-DD ("3 luglio 2018", "03/07/2018")."""
    if not text:
        return None
    m = DATE_RE.search(fold(text).replace("°", " "))
    if m:
        d, mon, y = int(m.group(1)), MONTHS[m.group(2).lower()], int(m.group(3))
    else:
        m = NUMERIC_DATE_RE.search(text)
        if not m:
            return None
        d, mon, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mon <= 12 and 1 <= d <= 31):
        return None
    return f"{y:04d}-{mon:02d}-{d:02d}"
