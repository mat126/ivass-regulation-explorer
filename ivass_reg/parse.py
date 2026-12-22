"""Parsers for the IVASS listing pages and act pages.

They rely on what is stable in the site: the URL of each act (year and number are in the
path, e.g. /regolamenti/2018/n38/index.html, /normativi-provv/2026/provv-179/index.html),
the links to documents (PDF, XLSX) and the Italian wording of headings and labels. They do not
depend on CSS classes. tests/fixtures holds real pages used to check them.
"""
from __future__ import annotations

import re
import urllib.parse
from html.parser import HTMLParser

from .text import clean_space, fold, parse_it_date

DETAIL_RE = {
    "regolamento": re.compile(r"/regolamenti/(\d{4})/n(\d+)[^/]*/(?:index\.html)?$"),
    "provvedimento": re.compile(r"/normativi-provv/(\d{4})/provv[-_.]?(\d+)[^/]*/(?:index\.html)?$"),
}
PAGE_RE = re.compile(r"[?&]page=(\d+)")
DOC_EXT_RE = re.compile(r"\.(pdf|xlsx?|docx?|zip|xml|csv)(?:$|\?)", re.I)
SKIP_TAGS = {"script", "style", "noscript", "template"}
BLOCK_TAGS = {"p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "br", "section",
              "article", "header", "footer", "dt", "dd", "span"}


class _Tokens(HTMLParser):
    """Flat sequence of text pieces and links, in document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []          # ("text", str) | ("a", href, text, title) | ("h", level, text)
        self._skip = 0
        self._a = None
        self._h = None

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self._a = [a["href"], [], a.get("title") or ""]
        elif re.fullmatch(r"h[1-6]", tag):
            self._h = [int(tag[1]), []]
        elif tag in BLOCK_TAGS:
            self.items.append(("text", "\n"))

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if tag == "a" and self._a is not None:
            href, parts, title = self._a
            self.items.append(("a", href, clean_space("".join(parts)), clean_space(title)))
            self._a = None
        elif self._h is not None and tag == f"h{self._h[0]}":
            self.items.append(("h", self._h[0], clean_space("".join(self._h[1]))))
            self._h = None

    def handle_data(self, data):
        if self._skip:
            return
        if self._h is not None:
            self._h[1].append(data)
        if self._a is not None:
            self._a[1].append(data)
            return
        self.items.append(("text", data))


def _tokens(html: str) -> list:
    p = _Tokens()
    p.feed(html)
    p.close()
    return p.items


def _abs(base: str, href: str) -> str:
    return urllib.parse.urljoin(base, href)


def _path(url: str) -> str:
    return urllib.parse.urlparse(url).path


# ------------------------------------------------------------------ listing pages
def parse_listing(html: str, kind: str, page_url: str) -> dict:
    """Entries of a listing page and the number of the last page.

    Each entry: kind, url, year_path, number, heading (link text), text (text of the entry,
    from its link to the next act link), date (first Italian date found in the entry).
    """
    rx = DETAIL_RE[kind]
    items = _tokens(html)
    entries, order = {}, []
    current = None
    last_page = 1
    for it in items:
        if it[0] == "a":
            url = _abs(page_url, it[1])
            pm = PAGE_RE.search(it[1])
            if pm:
                last_page = max(last_page, int(pm.group(1)))
            m = rx.search(_path(url))
            if m:
                key = _path(url)
                if key not in entries:
                    entries[key] = {"kind": kind, "url": url, "year_path": int(m.group(1)),
                                    "number": int(m.group(2)), "heading": it[2], "parts": []}
                    order.append(key)
                elif not entries[key]["heading"] and it[2]:
                    entries[key]["heading"] = it[2]
                current = entries[key]
                continue
        if current is not None:
            if it[0] == "text":
                current["parts"].append(it[1])
            elif it[0] == "a":
                current["parts"].append(" " + it[2] + " ")
            elif it[0] == "h" and it[2] not in (current["heading"] or ""):
                current["parts"].append("\n" + it[2] + "\n")
    out = []
    for k in order:
        e = entries[k]
        text = clean_space(" ".join(e.pop("parts")))
        e["text"] = text
        e["date"] = parse_it_date(e["heading"]) or parse_it_date(text)
        out.append(e)
    return {"entries": out, "last_page": last_page}


def split_title(entry: dict) -> str:
    """Title of a listing entry: its text without the heading and the trailing "data: ..." field."""
    t = entry["text"]
    h = entry.get("heading") or ""
    if h and t.startswith(h):
        t = t[len(h):]
    t = re.sub(r"\bdata\s*:\s*\d{1,2}[/.]\d{1,2}[/.]\d{4}.*$", "", t, flags=re.I)
    t = re.sub(r"\bdata\s*:\s*\d{1,2}\s+\w+\s+\d{4}.*$", "", t, flags=re.I)
    return clean_space(t.strip(" -–:|"))


# ------------------------------------------------------------------ act pages
GU_RE = re.compile(r"\bG\.?\s?U\.?\b[^0-9]{0,40}?n\.?\s*(\d{1,4})\s*(?:del(?:l)?\s+)?([0-9]{1,2}[^0-9\n]{1,20}\d{4}|\d{1,2}[/.]\d{1,2}[/.]\d{4})",
                   re.I)
UPDATED_RE = re.compile(r"ultimo aggiornamento\s*:?\s*([0-9]{1,2}[^0-9\n]{1,20}\d{4}|\d{1,2}[/.]\d{1,2}[/.]\d{4})", re.I)
PROVV_REF_RE = re.compile(r"\b(?:provvedimento|provvedimenti)\b(.{0,300})", re.I)
NUM_YEAR_RE = re.compile(r"\bn\.?\s*(\d{1,4})\s*(?:/\s*(\d{4})|del(?:l)?\s+\d{1,2}\s*°?\s+\w+\s+(\d{4}))", re.I)


SIZE_RE = re.compile(r"\s(pdf|xlsx?|docx?|zip|xml|csv)\s+(\d+(?:[.,]\d+)?\s*(?:KB|MB|GB|B))\b\s*(.*)$", re.I)


def split_label(text: str) -> tuple[str, str | None, str | None]:
    """Link text "Regolamento n. 38 ... - Testo consolidato pdf 2.6 MB Modificato e integrato ..." ->
    (label, size, note). The site appends format, size and an optional note to the link text."""
    m = SIZE_RE.search(text or "")
    if not m:
        return clean_space(text), None, None
    return clean_space(text[:m.start()]), clean_space(m.group(2)), (clean_space(m.group(3)) or None)


def doc_type(label: str, url: str) -> str:
    f = fold(f"{label} {url.rsplit('/', 1)[-1]}")
    if re.search(r"consolidat|coordinat|aggiornat|modificat|con.modifiche", f):
        return "consolidated"
    if re.search(r"\brelazion", f):
        return "report"
    if re.search(r"\ballegat", f):
        return "annex"
    if re.search(r"esiti|consultazion|resoconto|commenti", f):
        return "consultation"
    if re.search(r"\benglish\b|traduzione|\ben\b", f):
        return "translation"
    return "document"


AMEND_LABEL_RE = re.compile(r"\b(?:provvediment[oi]|provv)\.?\b(.{0,300})", re.I)
NUM_REF_RE = re.compile(r"(?:\b(ivass|isvap)\s+)?\bn\.?\s*(\d{1,4})\b\s*(?:/\s*(\d{4})|del(?:l)?\s+\d{1,2}\s*°?\s+\w+\s+(\d{4}))?", re.I)


def amended_by_from_label(label: str) -> list[dict]:
    """Provvedimenti cited in a document label: "modificato dai Provvedimenti IVASS n. 97/2020, n. 131/2023 ...",
    "Modificato Ex provv. IVASS n. 23". Authority as stated (carried along a list), year if stated."""
    out = []
    m = AMEND_LABEL_RE.search(label or "")
    if not m:
        return out
    auth = None
    for n in NUM_REF_RE.finditer(m.group(1)):
        auth = (n.group(1) or auth or "").upper() or None
        year = n.group(3) or n.group(4)
        out.append({"authority": auth, "number": int(n.group(2)), "year": int(year) if year else None})
    return out


def parse_detail(html: str, page_url: str) -> dict:
    """Title, dates and documents of an act page."""
    items = _tokens(html)
    headings = [it for it in items if it[0] == "h"]
    title = next((h[2] for h in headings if h[1] == 1 and h[2]), "") or \
            next((h[2] for h in headings if h[2]), "")
    text = clean_space(" ".join(it[1] if it[0] == "text" else (" " + it[2] + " ") for it in items
                                if it[0] in ("text", "a")))
    folder = _path(page_url).rsplit("/", 1)[0] + "/"
    docs, seen = [], set()
    for it in items:
        if it[0] != "a":
            continue
        url = _abs(page_url, it[1])
        if not DOC_EXT_RE.search(_path(url)) or url in seen or _path(url).startswith("/footer/"):
            continue
        seen.add(url)
        label, size, note = split_label(it[2] or it[3] or url.rsplit("/", 1)[-1])
        doc = {"label": label, "url": url, "type": doc_type(f"{label} {note or ''}", url),
               "format": DOC_EXT_RE.search(_path(url)).group(1).lower(), "in_folder": _path(url).startswith(folder)}
        if size:
            doc["size"] = size
        if note:
            doc["note"] = note
        docs.append(doc)
    # keep the documents stored with the act when there are any (the page may link others)
    own = [d for d in docs if d["in_folder"]]
    if own:
        docs = own
    gu = GU_RE.search(text)
    upd = UPDATED_RE.search(text)
    amended_by = []
    for d in docs:
        if d["type"] == "consolidated":
            for r in amended_by_from_label(f"{d['label']} {d.get('note') or ''}"):
                if r not in amended_by:
                    amended_by.append(r)
    return {
        "page_title": title,
        "gu_number": int(gu.group(1)) if gu else None,
        "gu_date": parse_it_date(gu.group(2)) if gu else None,
        "last_updated": parse_it_date(upd.group(1)) if upd else None,
        "documents": [{k: v for k, v in d.items() if k != "in_folder"} for d in docs],
        "amended_by_label": amended_by,
    }
