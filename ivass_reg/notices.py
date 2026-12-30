"""Public consultations and letters to the market ("lettere al mercato").

They live in the same catalogue as the regulations but are handled apart, because they have no
number shared with the acts and no text to extract: listing and page parsers, keys, titles, links
to the acts (the final act of a consultation, the regulations it proposes to amend, the
regulations a letter cites) and topics.

What the parsers rely on (pages read on 2026-12-30): the address of each page
(/pubbliche-consultazioni/2026/pc_5_2026/, /esiti-pubb-cons/2018/reg-38-epc/, /lettere/2026/...),
the labels "Descrizione", "Categoria", "data", "Termine presentazione contributi" and the section
headings "Documento di consultazione", "Esiti ...", "Documento finale", "Sintesi". No CSS classes.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from .acts import find_refs, resolve_refs
from .classify import KeywordClassifier, _apply_override, _inherit
from .crawl import listing_page_path
from .parse import DETAIL_RE, DOC_EXT_RE, PAGE_RE, _abs, _path, _tokens, doc_type, split_label
from .text import MONTH_RE, clean_space, fold, parse_it_date

KINDS = ("consultazione", "lettera")
PAGE_URL_RE = {
    "consultazione": re.compile(r"/secondaria-ivass/[^/]*cons[^/]*/(\d{4})/([^/]+)/(?:index\.html)?$"),
    "lettera": re.compile(r"/secondaria-ivass/lettere/(\d{4})/([^/]+)/(?:index\.html)?$"),
}
DATE = r"\d{1,2}\s*(?:°|º)?\s+[a-zà]+\s+\d{4}|\d{1,2}[/.]\d{1,2}[/.]\d{4}"
LIST_DATE_RE = re.compile(rf"\bdata\s*:\s*({DATE})", re.I)
DEADLINE_RE = re.compile(rf"\btermine presentazione contributi\s*:?\s*({DATE})", re.I)
NUMBERED_RE = re.compile(r"^\s*consultazione\s+n\.?\s*(\d{1,3})\s*/\s*(\d{4})\s*[-–:]?\s*(.*)$", re.I | re.S)
OUTCOME_RE = re.compile(r"^\s*esit[oi]\s+(?:della\s+)?(?:pubblica\s+)?consultazione\s*[-–:]?\s*(.*)$", re.I | re.S)
LABELS = {"descrizione": "description", "categoria": "category", "data": "date",
          "termine presentazione contributi": "deadline"}
SECTION_TYPE = [(re.compile(r"^documento di consultazione"), "consultation"), (re.compile(r"^allegat"), "annex"),
                (re.compile(r"^esit"), "outcome"), (re.compile(r"^document[oi] final"), "final")]
MAX_SUMMARY = 1500
PAGE_VERSION = 2            # raise it when parse_notice_page changes: the pages are read again (from the cache, if any)
OPEN_YEARS = 3              # a consultation without outcome is read again for this long


# ------------------------------------------------------------------ listing
def parse_notice_listing(html: str, kind: str, page_url: str) -> dict:
    """Entries (url, year_path, slug, heading, description, date, deadline) and number of the last page."""
    rx, entries, current, last_page = PAGE_URL_RE[kind], {}, None, 1
    for it in _tokens(html):
        if it[0] == "a":
            pm = PAGE_RE.search(it[1])
            if pm:
                last_page = max(last_page, int(pm.group(1)))
            url = _abs(page_url, it[1].strip())
            m = rx.search(_path(url))
            if m:
                key = _path(url)
                current = entries.setdefault(key, {"kind": kind, "url": url, "year_path": int(m.group(1)),
                                                   "slug": m.group(2), "heading": "", "parts": []})
                current["heading"] = current["heading"] or it[2]
                continue
        if current is not None and it[0] in ("text", "a"):
            current["parts"].append(it[1] if it[0] == "text" else f" {it[2]} ")
    out = []
    for e in entries.values():
        text = clean_space(" ".join(e.pop("parts")))
        dated, limit = LIST_DATE_RE.search(text), DEADLINE_RE.search(text)
        end = min([m.start() for m in (dated, limit) if m], default=len(text))
        out.append({**e, "description": text[:end].strip(" -–|"),
                    "date": parse_it_date(dated.group(1)) if dated else parse_it_date(e["heading"]),
                    "deadline": parse_it_date(limit.group(1)) if limit else None})
    return {"entries": out, "last_page": last_page}


def crawl_notices(fetcher, kind: str, path: str, known_urls: set[str], full: bool, max_pages: int = 60,
                  param: str = "page", log=print) -> tuple[list[dict], list[int]]:
    """Entries of a listing, newest first (all the pages, or up to the first with only known ones), and the
    pages, other than the last, with fewer entries than the first: addresses the parser does not know?"""
    entries, seen, short, page, size = [], set(), [], 1, None
    while True:
        p = listing_page_path(path, page, param)
        res = parse_notice_listing(fetcher.get(p, use_cache=False), kind, fetcher.url(p))
        found = res["entries"]
        size = size or len(found)
        if page < res["last_page"] and len(found) < size:
            short.append(page)
        entries += [e for e in found if e["url"] not in seen]
        seen.update(e["url"] for e in found)
        log(f"  {kind}: page {page}/{res['last_page']}, {len(found)} entries")
        if not found or page >= min(res["last_page"], max_pages) or (not full and all(e["url"] in known_urls for e in found)):
            return entries, short
        page += 1


# ------------------------------------------------------------------ page of a consultation or of a letter
def parse_notice_page(html: str, page_url: str) -> dict:
    """Labelled fields, IVASS summary, documents by section and links to the pages of other acts."""
    items = []
    for it in _tokens(html):
        if it[0] == "h" and items and items[-1][0] == "text" and clean_space(items[-1][1]) == it[2]:
            items.pop()                             # the text of a heading comes twice, as text and as heading
        items.append(it)
    start = next((i for i, it in enumerate(items) if it[0] == "h" and it[1] == 1), -1)
    end = next((i for i, it in enumerate(items) if i > start and it[0] == "h" and fold(it[2]) in ("navigazione", "footer")), len(items))
    body = items[start + 1:end]
    first = next((i for i, it in enumerate(body) if it[0] == "h"), len(body))

    fields, label = {}, None
    for line in "".join(it[1] for it in body[:first] if it[0] == "text").split("\n"):
        line = clean_space(line)
        if fold(line).rstrip(" :") in LABELS:
            label = LABELS[fold(line).rstrip(" :")]
        elif line and label:
            fields[label] = clean_space(f"{fields.get(label, '')} {line}")

    out = {"page_title": items[start][2] if start >= 0 else "", "description": fields.get("description"),
           "category": fields.get("category"), "date": parse_it_date(fields.get("date")),
           "deadline": parse_it_date(fields.get("deadline")), "last_updated": None, "summary": None,
           "documents": [], "linked_pages": []}
    section, seen = "", set()
    for it in body[first:]:
        if it[0] == "h":
            section = fold(it[2])
        elif it[0] == "text":
            if section.startswith("ultimo aggiornamento"):
                # "Sintesi" is a label like "Descrizione", but it comes after the heading "Ultimo aggiornamento"
                before, label, after = re.match(r"(?s)(.*?)(?:^\s*(Sintesi)\s*:?\s*$(.*)|\Z)", it[1], re.M).groups()
                out["last_updated"] = out["last_updated"] or parse_it_date(before)
                if label:
                    section, out["summary"] = "sintesi", after
            elif section.startswith("sintesi"):
                out["summary"] = (out["summary"] or "") + it[1]
        else:
            url = _abs(page_url, it[1].strip())
            path = _path(url)
            if url in seen or path.startswith("/footer/"):
                continue
            seen.add(url)
            kind = next((t for rx, t in SECTION_TYPE if rx.search(section)), None)
            ext = DOC_EXT_RE.search(path)
            if ext:
                text, size, note = split_label(it[2] or it[3] or path.rsplit("/", 1)[-1])
                guess = "outcome" if re.search(r"^esit", fold(text)) else doc_type(text, url)
                doc = {"label": text, "url": url, "type": kind or guess, "format": ext.group(1).lower()}
                out["documents"].append({**doc, **({"size": size} if size else {}), **({"note": note} if note else {})})
            elif any(rx.search(path) for rx in (*DETAIL_RE.values(), *PAGE_URL_RE.values())):
                out["linked_pages"].append({"path": path, "type": kind or "other", "label": it[2]})
    text = clean_space(out["summary"])
    out["summary"] = (text if len(text) <= MAX_SUMMARY else text[:MAX_SUMMARY - 1].rsplit(" ", 1)[0] + "…") or None
    return out


# ------------------------------------------------------------------ entries -> catalogue
def _join(short: str, long: str) -> str:
    """"Titolo breve. Descrizione", without repeating the same words."""
    a, b = fold(short).rstrip(" ."), fold(long).rstrip(" .")
    if not a or a in b:
        return long or short
    if not b or b in a:
        return short
    return f"{short.rstrip(' .')}. {long}"


def _it(day: str | None) -> str:
    return f"{day[8:]}/{day[5:7]}/{day[:4]}" if day else ""


def entry_to_notice(e: dict, switch: str) -> dict:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", e["slug"])
    heading, desc, day = clean_space(e["heading"]), e.get("description") or "", e.get("date")
    number = number_year = None
    if e["kind"] == "lettera":
        key, title = f"LM-{e['year_path']}-{slug}", desc or heading
        label, label_en = f"Lettera al mercato del {_it(day)}", f"Letter to the market of {day or ''}"
    else:
        m, o = NUMBERED_RE.match(heading), OUTCOME_RE.match(heading)
        if m:
            number, number_year = int(m.group(1)), int(m.group(2))
            key, title = f"PC-{number}-{number_year}", _join(clean_space(m.group(3)), desc)
            label, label_en = f"Consultazione n. {number}/{number_year}", f"Consultation No {number}/{number_year}"
        else:
            subject = clean_space(o.group(1)) if o else heading
            key, title = f"PC-{e['year_path']}-{slug}", desc or subject
            label, label_en = f"Esito consultazione - {subject}", f"Consultation outcome - {subject}"
    stated = re.search(r"\b(ivass|isvap)\b", heading, re.I) if number is None and e["kind"] == "consultazione" else None
    reference = f"{number_year}-12-31" if number_year else day or f"{e['year_path']}-12-31"
    return {"key": key, "kind": e["kind"], "authority": stated.group(1).upper() if stated else ("IVASS" if reference >= switch else "ISVAP"),
            "number": number, "number_year": number_year, "date": day, "year": int(day[:4]) if day else e["year_path"],
            "month": int(day[5:7]) if day else None, "heading": heading, "label": label, "label_en": label_en,
            "title": title, "url": e["url"], "deadline": e.get("deadline")}


def to_read(notices: dict, new_keys, moved, full: bool, today: str) -> list[str]:
    """Pages to download: new or moved entries, entries never read, recent consultations still without an outcome."""
    since = (date.fromisoformat(today) - timedelta(days=365 * OPEN_YEARS)).isoformat()
    return sorted(k for k, n in notices.items() if n.get("listed", True) and (
        full or k in new_keys or k in moved or n.get("page_version") != PAGE_VERSION
        or (n["kind"] == "consultazione" and not n.get("outcome") and (n.get("date") or "") >= since)))


def add_page(n: dict, page: dict) -> None:
    n["page_version"] = PAGE_VERSION
    if n["kind"] == "lettera":                      # "relazione", "consultazione" in the name of a letter say nothing
        for d in page["documents"]:
            d["type"] = "annex" if d["type"] == "annex" else "document"
    n.update({k: page[k] for k in ("documents", "linked_pages", "last_updated", "summary", "category")})
    n["deadline"] = page["deadline"] or n.get("deadline")
    if page["description"] and fold(page["description"]) not in fold(n["title"]):
        # the listing may cut a long description
        n["title"] = _join(n["title"], page["description"]) if n["number"] else page["description"]


# ------------------------------------------------------------------ links
# "Regolamenti IVASS nn. 40 e 41 del 2 agosto 2018", "Reg. 40 e 41/2018" -> 40/2018 e 41/2018
PAIR_RE = re.compile(rf"\b(\d{{1,3}})\s+e\s+(\d{{1,3}})\s*(?:/\s*|\s+del(?:l['’])?\s+(?:\d{{1,2}}\s*°?\s+(?:{MONTH_RE})\s+)?)(\d{{4}})\b", re.I)


def _refs(text: str, acts: dict, switch: str) -> list[str]:
    """Acts cited in a text. The year, when stated, must be that of the act: "Regolamento IVASS 36/2011" is the
    ISVAP one, not Regolamento IVASS 36/2017."""
    out, text = [], PAIR_RE.sub(r"\1/\3 e \2/\3", text)
    for target, prefix in (("regolamento", "REG"), ("provvedimento", "PROVV")):
        for ref in find_refs(text, target, switch):
            for r in (ref, {**ref, "authority": "ISVAP" if ref["authority"] == "IVASS" else "IVASS"}):
                found = [k for k in resolve_refs([r], set(acts), prefix)[0] if ref["year"] in (None, acts[k].get("year"))]
                if found or ref["year"] is None:
                    out += [k for k in found if k not in out]
                    break
    return out


def link_notices(notices: dict, acts: dict, switch: str) -> None:
    """final_acts, about (consultations), cites (letters), outcome; and on the acts: consultations, letters."""
    by_path = {_path(a["url"]): k for k, a in {**acts, **notices}.items()}
    letters: dict[str, list[str]] = {}
    for k, n in notices.items():
        if n["kind"] == "lettera" and n.get("date"):
            letters.setdefault(n["date"], []).append(k)
    for a in (*acts.values(), *notices.values()):
        a["consultations"], a["letters"] = [], []
    for k, n in notices.items():
        if n["kind"] == "lettera":
            n["cites"] = _refs(f"{n['title']} {n.get('summary') or ''}", acts, switch)
            for t in n["cites"]:
                acts[t]["letters"].append(k)
            continue
        final = [by_path[p["path"]] for p in n.get("linked_pages") or [] if p["type"] == "final" and p["path"] in by_path]
        o = OUTCOME_RE.match(n["heading"])
        if o and not final:
            final = _refs(o.group(1), acts, switch)
            same_day = letters.get(parse_it_date(o.group(1)) or "", [])
            if not final and "lettera" in fold(o.group(1)) and len(same_day) == 1:
                final = same_day
        n["final_acts"] = [x for i, x in enumerate(final) if x != k and x not in final[:i]]
        n["about"] = [x for x in _refs(n["title"], acts, switch) if x not in n["final_acts"]]
        n["outcome"] = bool(o or "/esiti-pubb-cons/" in n["url"] or n["final_acts"] or any(d["type"] in ("outcome", "final") for d in n.get("documents") or [])
                            or any(p["type"] == "final" for p in n.get("linked_pages") or []))
        for t in n["final_acts"] + n["about"]:
            (acts.get(t) or notices[t])["consultations"].append(k)
    everything = {**acts, **notices}
    for a in everything.values():
        for f in ("consultations", "letters"):
            a[f].sort(key=lambda k: (everything[k].get("date") or "", k), reverse=True)


# ------------------------------------------------------------------ topics
def classify_notices(notices: dict, acts: dict, cfg, overrides: dict | None = None) -> None:
    """Own title first; a consultation takes the topic of its final act (or of the act it wants to amend) as the
    provvedimenti do; a letter with no topic of its own takes that of the regulation it cites."""
    clf, everything = KeywordClassifier(cfg, notices=True), {**acts, **notices}
    for n in sorted(notices.values(), key=lambda n: n["kind"] != "lettera"):            # letters first
        mine = clf.classify_text(n["title"])
        if mine["primary_topic"] == "other" and n.get("summary"):
            mine = clf.classify_text(f"{n['title']} {n['summary']}")
        field = "cites" if n["kind"] == "lettera" else ("final_acts" if n.get("final_acts") else "about")
        final = everything.get((n.get("final_acts") or [None])[0]) or {}
        if final.get("primary_topic", "other") != "other":          # what was adopted decides
            mine = {**mine, "primary_topic": final["primary_topic"], "classification_method": "inherited_linked",
                    "secondary_topics": list(final["secondary_topics"]), "review_required": bool(final.get("review_required")),
                    "classification_score": final["classification_score"], "inherited_from": [final["key"]]}
        elif n.get(field) and (n["kind"] == "consultazione" or mine["primary_topic"] == "other"):
            mine = _inherit(n, mine, everything, clf, field)
            if mine["classification_method"] == "inherited_cited" and n["kind"] == "consultazione":
                mine["classification_method"] = "inherited_linked"
        n.pop("inherited_from", None)
        n.pop("override_note", None)
        n.update(mine)
        _apply_override(n, overrides or {})


def state(n: dict, today: str) -> str | None:
    """open | closed (comments closed, no outcome published) | concluded. Same logic in web/js/consultations.js."""
    if n["kind"] != "consultazione":
        return None
    if n.get("deadline") and n["deadline"] >= today and not n.get("outcome"):
        return "open"
    return "concluded" if n.get("outcome") else "closed"
