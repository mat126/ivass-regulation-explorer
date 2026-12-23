"""Deterministic excerpts from the text of an act's PDF.

Nothing is generated or reworded: every field is text copied from the PDF, after removing
page furniture (running headers and footers, page numbers, footnotes of the consolidated texts).

- articles: the act's own articles (number and title), in order. The table of contents at the
  start and the articles quoted from the amended act ("Art. 68-bis ..." inside a provvedimento)
  are left out: an own article must follow the previous one (1, 2, 2-bis, 3, ...).
- scope: text of the "Oggetto" / "Ambito di applicazione" / "Finalità" article (among the first six).
- cap_articles: articles of the Codice delle Assicurazioni Private (d.lgs. 209/2005) listed in the
  "Fonti normative" article ("adottato ai sensi degli articoli 5, comma 2, 30, ... del Codice").
- purpose: the CONSIDERATO / RITENUTO clauses of the preamble (why the act was issued).
- operative: for acts without titled articles (ISVAP provvedimenti of the 1990s), the start of the
  text after "Dispone" / "Adotta".
"""
from __future__ import annotations

import re
from collections import Counter

from .text import fold

EXTRACTOR_VERSION = "4"
SCOPE_CHARS = 600
SCOPE_MAX_CHARS = 1500          # the first period is completed up to this length
CLAUSE_CHARS = 600
OPERATIVE_CHARS = 500
MAX_CLAUSES = 4
MIN_CHARS_PER_PAGE = 200            # below this the PDF is probably a scan without text

SUFFIXES = ["bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies",
            "undecies", "duodecies", "terdecies", "quaterdecies"]
SUF_RE = r"(?:[- ]?(?:" + "|".join(sorted(SUFFIXES, key=len, reverse=True)) + r"))?"
HEAD_RE = re.compile(
    r"(?m)^[ \t]*[“\"]?\(?Art(?:icolo|\.)[ \t]*(\d{1,3})[ \t]*(" + SUF_RE + r")(?:(?<=[a-z])\d{1,3})?\)?[ \t]*"
    r"(?:\n[ \t]*)?\(((?:[^()\n]|\([^()\n]*\)){2,200}(?:\n(?:[^()\n]|\([^()\n]*\)){0,200}){0,4})\)")
# "Art. 1" alone on its line, title on the next line without parentheses
HEAD_PLAIN_RE = re.compile(r"(?m)^[ \t]*(?:Art(?:icolo|\.)|ARTICOLO|ART\.)[ \t]*(\d{1,3})[ \t]*(" + SUF_RE + r")[ \t]*\n[ \t]*([^\n]+)$")
PLAIN_STOP = set("""il lo la i gli le l un una uno al allo alla ai agli alle del dello della dei degli delle nel nello nella
nei negli nelle dal dallo dalla dai dagli dalle sul sullo sulla sui per in a da di con dopo ove qualora entro ogni
ciascun ciascuna e fermo salvo resta restano sono si nei""".split())
PAGE_NOISE_RE = re.compile(r"Pag\.\s*\d+\s*/\s*\d+|www\.ivass\.it|Via del Quirinale|Istituto di Diritto Pubblico|\.doc\s+\d+\s*$|^\s*\d{1,3}\s*$|^\s*\d{5,6}/\d{2}\s*$")
NOTE_WORDS_RE = re.compile(r"(?i)\b(?:inserit|sostituit|modificat|aggiunt|soppress|abrogat|introdott|rinumerat|annullat)[oaie]\b"
                           r"|versione precedente")
NOTE_BODY_RE = re.compile(r"^\s*(?:Le parole|La parola|Parole|Parola|Comma|Lettera|Articolo|Rubrica|Disposizione|"
                          r"Ritenuta|Allegato|Numero|Periodo|Capo|Sezione|Titolo|La presente versione)\b")
NOTE_START_RE = re.compile(r"^\s*\d{1,3}\s+(?:Le parole|La parola|Parole|Parola|Comma|Lettera|Articolo|Rubrica|Disposizione|"
                           r"Ritenuta|Allegato|Numero|Periodo|Capo|Sezione|Titolo|La presente versione)\b")
FOOT_START_RE = re.compile(r"^\s*\d{1,3}\s+[A-ZÀ-Ý][a-zà-ÿ’']")
SIGNATURE_RE = re.compile(r"^\s*(?:Per il Direttorio|Il Presidente|IL PRESIDENTE|Il Direttore Generale|Roma,\s)|firma_")
STRUCT_RE = re.compile(r"^\s*(?:PARTE|Parte|TITOLO|Titolo|CAPO|Capo|SEZIONE|Sezione)\s+[IVXL]+\b(?:[- ]?bis)?")
SUPERSCRIPT_RE = re.compile(r"(?<=[a-zà-ÿ:)])\d{1,3}(?=[\s;,.:)]|$)")
MARKER_RE = re.compile(r"(?i)^\s*(adotta|dispone|emana|delibera)(?:\s+(?:il|la|i|le)\s+seguent\w*(?:\s+\w+)?)?\s*[:.]?\s*$")
INLINE_MARKER_RE = re.compile(r"\b(?:DISPONE|ADOTTA|EMANA|D I S P O N E)\b\s*:?")
CLAUSE_KEYS = r"CONSIDERAT[OAIE]|RITENUT[OAIE]|RAVVISAT[OAIE]"          # the clauses that state the reasons
CLAUSE_RE = re.compile(r"^\s*(?:" + CLAUSE_KEYS + r")\b")
PREAMBLE_KEY_RE = re.compile(r"^\s*(?:" + CLAUSE_KEYS + r"|TENUTO CONTO|PRESO ATTO|ATTES[OAIE]|VALUTAT[OAIE]|"
                             r"VIST[OAIE]|SENTIT[OAIE]|SU PROPOSTA|UDIT[OAIE]|"
                             r"ACQUISIT[OAIE]|D[’']INTESA|DATO ATTO|ESPLETAT[OAIE])\b")
SCOPE_TITLES = [("oggettoeambito", 0), ("ambitodiapplicazione", 1), ("ambitooggettivoesoggettivo", 1),
                ("oggetto", 2), ("finalita", 3), ("destinatari", 3)]
CAP_END_RE = re.compile(r"del(?:l[’'])?\s*(?:decreto\s+legislativo|d\.\s?lgs\.?)\s*(?:n\.\s*)?(?:7\s+settembre\s+2005,?\s*)?"
                        r"(?:n\.\s*)?209(?:/2005)?|del\s+Codice\b", re.I)
CAP_END_DECRETO_RE = re.compile(CAP_END_RE.pattern + r"|del\s+decreto(?=\s*[.;,)]|\s*$)", re.I)
DECRETO_DEF_RE = re.compile(r"[“\"]decreto[”\"]\s*[:,]?\s*(?:il\s+)?decreto\s+legislativo\s+(?:n\.\s*)?(?:7\s+settembre\s+2005,?\s*)?"
                            r"(?:n\.\s*)?209\b", re.I)
OTHER_LAW_RE = re.compile(r"(?i)\b(?:decreto|legge|direttiva|regolamento|d\.\s?l|d\.\s?lgs|d\.\s?p\.\s?r)\b")
CAP_TOKEN_RE = re.compile(r"\d+" + SUF_RE + r"\)?|commi|comma|lettere|lettera|lett\.|nn?\.|numer[oi]|\be\b|,|[a-z](?:\.\s?\d+)?\)", re.I)


# ------------------------------------------------------------------ cleaning
def _norm_line(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip().lower())


def _is_footnote_start(lines: list[str], i: int) -> bool:
    """"5 Lettera inserita dal ..." at the bottom of a page: a number, then the wording of an
    amendment note, or a number that appears as a note marker glued to a word earlier on the page
    ("Codice5"). A paragraph written "1 Le disposizioni ..." (number without the dot) right after
    an article heading is not a note."""
    m = FOOT_START_RE.match(lines[i])
    if not m:
        return False
    if NOTE_WORDS_RE.search(lines[i]) or NOTE_START_RE.match(lines[i]):
        return True
    prev = lines[i - 1].strip()
    if re.match(r"(?:\(.*\)|Art(?:icolo|\.)\s*\d+.*)$", prev):
        return False
    n = re.match(r"\s*(\d+)", lines[i]).group(1)
    body = "\n".join(lines[:i])
    return re.search(r"[A-Za-zà-ÿ’”)\];:,.]" + n + r"(?!\d)", body) is not None


def _join_note_numbers(lines: list[str]) -> list[str]:
    """"7" alone on a line followed by "Lettera inserita dal ..." -> "7 Lettera inserita dal ..."."""
    out, i = [], 0
    while i < len(lines):
        if (re.match(r"^\s*\d{1,3}\s*$", lines[i]) and i + 1 < len(lines)
                and NOTE_BODY_RE.match(lines[i + 1]) and NOTE_WORDS_RE.search(lines[i + 1])):
            out.append(lines[i].strip() + " " + lines[i + 1].strip())
            i += 2
        else:
            out.append(lines[i])
            i += 1
    return out


def _drop_markers(lines: list[str], notes: set[str]) -> list[str]:
    """Note markers printed after a number at the end of a line ("n. 1429" / ";" for n. 142 + note 9)."""
    out = list(lines)
    for j in range(len(out) - 1):
        if re.match(r"\s*[;,.:)]", out[j + 1]):
            for n in sorted(notes, key=len, reverse=True):
                new = re.sub(r"(?<=\d)" + n + r"\s*$", "", out[j])
                if new != out[j]:
                    out[j] = new
                    break
    return out


def clean_pages(pages: list[str]) -> str:
    """Join the pages after removing running headers/footers, page numbers and footnote blocks."""
    split = [p.replace("\r\n", "\n").replace("\r", "\n").split("\n") for p in pages]
    edge = Counter()
    for lines in split:
        cand = [ln for ln in lines if ln.strip()]
        for ln in set(_norm_line(x) for x in cand[:3] + cand[-3:]):
            edge[ln] += 1
    repeated = {ln for ln, n in edge.items()
                if len(split) >= 3 and n >= max(3, 0.6 * len(split)) and len(ln) > 2 and not ln.startswith("art")}
    out = []
    for lines in split:
        lines = _join_note_numbers([ln for ln in lines if ln.strip()])
        keep = [ln for ln in lines if not PAGE_NOISE_RE.search(ln) and _norm_line(ln) not in repeated]
        half = len(keep) // 2
        for i in range(max(half, 1), len(keep)):                # footnotes: from the first note to the page end
            if _is_footnote_start(keep, i):
                notes = {m.group(1) for m in (re.match(r"\s*(\d{1,3})\s", x) for x in keep[i:]) if m}
                keep = _drop_markers(keep[:i], notes)
                break
        out.append("\n".join(keep))
    return "\n".join(out).replace("\ufffe\n", "").replace("\ufffe", "")


def flatten(text: str) -> str:
    """One line of text: words split at the line end rejoined, note markers removed."""
    s = re.sub(r"(?<=[a-zà-ÿ])-\n(?=[a-zà-ÿ])", "", text)
    s = re.sub(r"(?<=\d)-\n(?=(?:" + "|".join(SUFFIXES) + r")\b)", "-", s)        # "214-" / "bis"
    s = re.sub(r"[ \t]*\n[ \t]*", " ", s)
    s = SUPERSCRIPT_RE.sub("", s)
    s = re.sub(r"\s+([;,.:])", r"\1", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def cut_structure(body: str) -> str:
    """Stop the text of an article at the heading of the next Part/Title/Chapter/Section, or at the signature."""
    lines = body.split("\n")
    for i in range(1, len(lines)):
        if SIGNATURE_RE.search(lines[i]):
            return "\n".join(lines[:i])
        if STRUCT_RE.match(lines[i]) and re.search(r"[.;:”\"]\s*$", lines[i - 1]):
            return "\n".join(lines[:i])
    return body


ABBREVIATIONS = {"n", "nn", "art", "artt", "lett", "cfr", "ecc", "pag", "pagg", "par", "co", "c", "ss", "es",
                 "d", "lgs", "l", "dl", "dpr", "reg", "regg", "provv", "all", "tab", "sez", "cap", "p", "s", "a", "spa"}


def _sentence_ends(text: str, periods_only: bool = False) -> list[int]:
    """Positions just after a ';', ':' or a full stop that ends a sentence: not the dot of a paragraph
    number ("3.") or of an abbreviation ("n.", "art.", "lett.")."""
    ends = []
    for m in re.finditer(r"[.]" if periods_only else r"[.;:](?=\s)", text):
        if periods_only and m.end() < len(text) and not text[m.end()].isspace():
            continue
        if text[m.start()] == ".":
            word = re.search(r"([\wÀ-ÿ]+)$", text[:m.start()])
            w = word.group(1).lower() if word else ""
            if not w or w.isdigit() or w in ABBREVIATIONS or (len(w) == 1 and w.isalpha()):
                continue
        ends.append(m.end())
    return ends


def scope_excerpt(text: str, limit: int = SCOPE_CHARS, max_chars: int = SCOPE_MAX_CHARS) -> tuple[str, bool]:
    """Scope text that ends with a full period: as many periods as fit in `limit`, otherwise the
    first period if it is not longer than `max_chars` (an article that is a list "si applica: a) ...;
    b) ...;" is not cut at a ";"). A longer first period is cut at the end of a list item."""
    if len(text) <= limit:
        return text, False
    ends = _sentence_ends(text, periods_only=True)
    inside = [e for e in ends if limit // 3 <= e <= limit]
    first = [e for e in ends if e <= max_chars]
    if inside:
        cut = inside[-1]
    elif first:
        cut = first[0]
    else:
        return excerpt(text[:max_chars + 1], max_chars)
    if cut >= len(text.rstrip()) - 1:
        return text, False
    return text[:cut].rstrip() + " …", True


def excerpt(text: str, limit: int) -> tuple[str, bool]:
    """The text up to about `limit` characters, cut at the end of a sentence (or of a list item):
    first the last end within the limit, otherwise the first one within 1.6 times the limit."""
    if len(text) <= limit:
        return text, False
    ends = _sentence_ends(text)
    inside = [e for e in ends if limit // 3 <= e <= limit]
    later = [e for e in ends if limit < e <= int(limit * 1.6)]
    commas = [m.end() for m in re.finditer(r",(?=\s)", text[:limit]) if m.end() >= limit // 2]
    if inside:
        cut = inside[-1]
    elif later:
        cut = later[0]
    elif commas:
        cut = commas[-1]
    else:
        cut = text.rfind(" ", 0, limit)
    if cut >= len(text.rstrip()) - 1:
        return text, False
    return text[:cut].rstrip() + " …", True


# ------------------------------------------------------------------ articles
def _ordinal(num: str, suffix: str) -> tuple[int, int]:
    s = suffix.strip(" -").lower()
    return int(num), (SUFFIXES.index(s) + 1 if s in SUFFIXES else 0)


def _art_id(num: str, suffix: str) -> str:
    s = suffix.strip(" -").lower()
    return f"{int(num)}-{s}" if s else str(int(num))


class _Head:
    """An article heading: position, number, suffix, title; quoted = inside a quotation (“Art. 3 ...)."""
    __slots__ = ("start", "end", "num", "suffix", "title", "quoted")

    def __init__(self, start, end, num, suffix, title, quoted):
        self.start, self.end, self.num, self.suffix, self.title, self.quoted = start, end, num, suffix, title, quoted

    @property
    def ordinal(self):
        return _ordinal(self.num, self.suffix)

    @property
    def aid(self):
        return _art_id(self.num, self.suffix)


def _heads_parenthesized(text: str) -> list[_Head]:
    out = []
    for m in HEAD_RE.finditer(text):
        title, end = m.group(3), m.end()
        # "(Modifiche all'articolo 2, comma 1, lettera n), del Regolamento ...)": the ")" of the letter
        # closed the match too early; take the text up to the next ")"
        if re.search(r"(?:lettera|lett\.|numero|punto)\s*[a-z0-9]{1,3}(?:-\w+)?$", title):
            rest = re.match(r"\)((?:[^()\n]|\n(?!\s*\d+\.)){0,250}?)\)", text[end - 1:])
            if rest:
                title, end = title + ")" + rest.group(1), end - 1 + rest.end()
        out.append(_Head(m.start(), end, m.group(1), m.group(2), " ".join(title.split()),
                         m.group(0).lstrip().startswith(("“", '"'))))
    return out


def _plain_title(line: str) -> str | None:
    """Title written on the line after "Art. 1" without parentheses ("Ambito di applicazione"),
    as in the ISVAP provvedimenti of the 1990s-2000s; None if the line is already the text."""
    t = " ".join(line.split())
    if not (3 <= len(t) <= 160) or len(t.split()) > 22 or not re.match(r"[A-ZÀ-Ý]", t) or t[-1] in ":;,":
        return None
    first = re.split(r"[\s’']", fold(t), maxsplit=1)[0]
    return None if first in PLAIN_STOP else t


def _heads_plain(text: str) -> list[_Head]:
    out = []
    for m in HEAD_PLAIN_RE.finditer(text):
        title = _plain_title(m.group(3))
        if title:
            out.append(_Head(m.start(), m.end(), m.group(1), m.group(2), title, False))
    return out


def _own_sequence(heads: list[_Head], text: str) -> list[_Head]:
    def run(start: int) -> list:
        own, last = [], None
        for hd in heads[start:]:
            if hd.quoted:
                continue
            o = hd.ordinal
            ok = o[0] <= 2 if last is None else (o > last and o[0] <= last[0] + 2)
            if ok:
                own.append(hd)
                last = o
        return own

    # one candidate sequence from each "Art. 1": the index at the start gives a sequence with
    # short texts (and may miss headings that are not at the start of a line), the body a long one
    starts = [i for i, hd in enumerate(heads) if hd.ordinal == (1, 0)] or [0]
    span = {id(hd): (heads[i + 1].start if i + 1 < len(heads) else len(text)) - hd.end for i, hd in enumerate(heads)}
    own = max((run(i) for i in starts), key=lambda r: (len(r), sum(span[id(hd)] for hd in r)), default=[])
    # an article whose heading is unreadable in the body but present in the index fills the gap
    have = {hd.ordinal for hd in own}
    for hd in heads:
        if hd.quoted or hd.ordinal in have:
            continue
        before = [x.ordinal for x in own if x.ordinal < hd.ordinal]
        after = [x.ordinal for x in own if x.ordinal > hd.ordinal]
        if before and after and hd.ordinal[0] <= before[-1][0] + 1:
            own.append(hd)
            have.add(hd.ordinal)
    return sorted(own, key=lambda hd: hd.ordinal)


def find_articles(text: str) -> list[dict]:
    """Own articles in order, each with its text (the body, not the index entry)."""
    heads = _heads_parenthesized(text)
    own = _own_sequence(heads, text)
    if not own:
        heads = _heads_plain(text)
        own = _own_sequence(heads, text)
    by_start = sorted(heads, key=lambda hd: hd.start)
    nxt = {id(hd): (by_start[i + 1].start if i + 1 < len(by_start) else len(text)) for i, hd in enumerate(by_start)}
    own_by_start = sorted(own, key=lambda hd: hd.start)
    out = []
    for hd in own:
        later = [x.start for x in own_by_start if x.start > hd.start]
        body = text[hd.end:later[0] if later else len(text)]
        if _substance(body) < 40:            # an index entry: take the longest occurrence of the same article
            same = [text[x.end:nxt[id(x)]] for x in heads
                    if x.aid == hd.aid and fold(x.title)[:20] == fold(hd.title)[:20]]
            body = max(same, key=_substance) if same else body
        out.append({"n": hd.aid, "title": hd.title, "body": body})
    return out


def _substance(body: str) -> int:
    """Length of an article text; 0 for an index entry (only headings: no paragraph "1." and no sentence)."""
    lines = [ln.strip() for ln in body.split("\n") if ln.strip() and not STRUCT_RE.match(ln)]
    if any(re.match(r"1[.)]\s", ln) or re.search(r"[a-zà-ÿ0-9)’”]\.$", ln) for ln in lines):
        return sum(len(ln) for ln in lines)
    return 0


def _title_key(title: str) -> str:
    return re.sub(r"[^a-z]", "", fold(title))


def scope_article(articles: list[dict]) -> dict | None:
    best = None
    for a in articles:
        if _ordinal(*re.match(r"(\d+)(.*)", a["n"]).groups())[0] > 6:
            continue
        key = _title_key(a["title"])
        for prefix, rank in SCOPE_TITLES:
            rest = key[len(prefix):]
            # "Ambito di applicazione ed entrata in vigore" yes, "Ambito di applicazione dei criteri ..." no
            if key.startswith(prefix) and (prefix != "ambitodiapplicazione" or rest == "" or rest[:1] == "e"):
                if best is None or rank < best[0]:
                    best = (rank, a)
                break
            if prefix == "ambitodiapplicazione" and key.endswith(prefix):   # "Fonti normative, finalità e ambito di applicazione"
                if best is None or rank < best[0]:
                    best = (rank, a)
                break
    return best[1] if best else None


# ------------------------------------------------------------------ CAP articles
def cap_articles(body: str, decreto_is_cap: bool = False) -> list[str]:
    """Articles of the d.lgs. 209/2005 listed before 'del Codice' / 'del decreto legislativo ... n. 209'.
    decreto_is_cap: the act defines "decreto" as the d.lgs. 209/2005 (ISVAP regulations), so
    'del decreto' alone also refers to the CAP."""
    flat = flatten(body)
    found, prev = [], 0
    end_re = CAP_END_DECRETO_RE if decreto_is_cap else CAP_END_RE
    for m in end_re.finditer(flat):
        seg = flat[prev:m.start()]
        prev = m.end()
        # the list starts at the first "articolo" after which no other law is named
        # ("dell'articolo 22 del decreto-legge n. 179/2012, e degli articoli 3, 5 ... del Codice")
        starts = [x for x in re.finditer(r"(?i)\barticol[oi]\b|\bartt?\.", seg) if not OTHER_LAW_RE.search(seg[x.end():])]
        if not starts:
            continue
        for a in _parse_article_list(seg[starts[0].end():]):
            if a not in found:
                found.append(a)
    return found


def _parse_article_list(seg: str) -> list[str]:
    arts, state, plural = [], "art", False
    toks = CAP_TOKEN_RE.findall(seg)
    i = 0
    while i < len(toks):
        t = toks[i].lower()
        if t in ("comma", "commi"):
            state, plural = "comma", t == "commi"
        elif t in ("lettere", "nn.", "numeri"):
            state = "skip"
        elif t in ("lettera", "lett.", "n.", "numero"):    # one letter or number, then articles again
            state = "skip1"
        elif t == ",":
            if state in ("skip", "skip1") or (state == "comma" and not plural):
                state = "art"
        elif t == "e":
            if state == "comma" and plural:          # "commi 1, 2 e 3": the list of paragraphs ends
                i += 1
                state = "art"
        elif state == "skip1" and (t[0].isdigit() or t.endswith(")")):
            state = "art"
        elif t[0].isdigit() and not t.endswith(")"):
            if state == "art":
                m = re.match(r"(\d+)(.*)", t)
                aid = _art_id(m.group(1), m.group(2))
                if aid not in arts:
                    arts.append(aid)
            elif state == "comma" and not plural:     # "comma 2": one paragraph, then articles again
                state = "art"
        i += 1
    return arts


# ------------------------------------------------------------------ preamble
def split_preamble(text: str) -> tuple[str, str] | None:
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if MARKER_RE.match(ln):
            return "\n".join(lines[:i]), "\n".join(lines[i + 1:])
    m = INLINE_MARKER_RE.search(text)          # "... In virtù dei poteri conferiti, DISPONE: Art. 1"
    if m:
        return text[:m.start()], text[m.end():]
    return None


def purpose_clauses(preamble: str) -> list[str]:
    clauses, cur = [], None
    for ln in preamble.split("\n"):
        if PREAMBLE_KEY_RE.match(ln):
            if cur is not None:
                clauses.append(cur)
            cur = ln if CLAUSE_RE.match(ln) else None
        elif cur is not None:
            cur += "\n" + ln
    if cur is not None:
        clauses.append(cur)
    out = []
    for c in clauses[:MAX_CLAUSES]:
        text, _ = excerpt(flatten(c).rstrip(";,. "), CLAUSE_CHARS)
        out.append(text)
    return out


# ------------------------------------------------------------------ act
def extract(pages: list[str]) -> dict:
    text = clean_pages(pages)
    chars = len(re.sub(r"\s", "", text))
    result = {"pages": len(pages), "chars": chars, "extractor_version": EXTRACTOR_VERSION}
    if not pages or chars < MIN_CHARS_PER_PAGE * min(len(pages), 2):
        result["status"] = "no_text"
        return result
    result["status"] = "ok"
    parts = split_preamble(text)
    if parts:
        result["purpose"] = purpose_clauses(parts[0])
    articles = find_articles(text)
    result["articles"] = [{"n": a["n"], "title": a["title"]} for a in articles]
    sc = scope_article(articles)
    if sc:
        body = re.sub(r"^\d{1,3}\s+(?=\d+[.)])", "", flatten(cut_structure(sc["body"])))   # note marker after the title
        body, truncated = scope_excerpt(body)
        if len(body) < 40 or STRUCT_RE.match(body) or body.startswith("Art"):   # an index entry, not the article
            body = ""
        if body:
            result["scope"] = {"article": sc["n"], "title": sc["title"], "text": body, "truncated": truncated}
    for a in articles[:3]:
        if _title_key(a["title"]).startswith(("fontinormativ", "fontenormativ", "basegiuridica", "fontilegislativ")):
            caps = cap_articles(cut_structure(a["body"]), bool(DECRETO_DEF_RE.search(flatten(text[:60000]))))
            if caps:
                result["cap_articles"] = caps
            break
    if not articles and parts:
        body = re.sub(r"^(?:il seguente\s+)?(?:PROVVEDIMENTO|REGOLAMENTO|Provvedimento|Regolamento)\b[:.]?\s*", "",
                      flatten(cut_structure(parts[1])))
        body, truncated = excerpt(body, OPERATIVE_CHARS)
        if body:
            result["operative"] = {"text": body, "truncated": truncated}
    return {k: v for k, v in result.items() if v not in (None, [], "")}
