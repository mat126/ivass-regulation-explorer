"""Identification of acts: number, authority, date, key, and references to regulations.

Keys are stable and readable: REG-IVASS-38, REG-ISVAP-5, PROVV-IVASS-179, PROVV-ISVAP-2720.
IVASS replaced ISVAP on 1 January 2013; each authority numbers its regulations and its
provvedimenti in one sequence, so authority + number identifies an act.
"""
from __future__ import annotations

import re

from .text import MONTH_RE, fold, parse_it_date

KIND_PREFIX = {"regolamento": "REG", "provvedimento": "PROVV"}
NUMBER_RE = re.compile(r"\bn(?:\.|um\.?|umero)?\s*(\d{1,5})\b", re.I)
AUTH_RE = re.compile(r"\b(ivass|isvap)\b", re.I)


def authority_for(date_iso: str | None, explicit: str | None, switch_date: str = "2013-01-01") -> str | None:
    if explicit:
        return explicit.upper()
    if date_iso:
        return "IVASS" if date_iso >= switch_date else "ISVAP"
    return None


def act_key(kind: str, authority: str, number: int | str) -> str:
    return f"{KIND_PREFIX[kind]}-{authority.upper()}-{int(number)}"


def parse_heading(text: str, switch_date: str = "2013-01-01") -> dict:
    """Number, authority and date from a heading such as
    "Regolamento n. 38 IVASS del 3 luglio 2018" or "Provvedimento IVASS n. 179 dell'11 dicembre 2026"."""
    m = NUMBER_RE.search(text or "")
    a = AUTH_RE.search(text or "")
    date = parse_it_date(text)
    return {"number": int(m.group(1)) if m else None,
            "date": date,
            "authority": authority_for(date, a.group(1) if a else None, switch_date)}


# ------------------------------------------------------------------ references to regulations
# Act types that can own an "n. X": a number belongs to the nearest type word before it.
TYPE_RE = re.compile(
    r"\b(regolament[oi]|reg\.|provvediment[oi]|provv\.?|decret[oi]|d\.\s?m\.|legg[ei]|codice|cap|delibera|direttiv[ae]|"
    r"circolar[ei]|letter[ae]|documento di consultazione|d\.?\s?lgs\.?|d\.?\s?l\.|dpr|d\.p\.r\.)(?![a-z])", re.I)
TARGET_PREFIX = {"regolamento": ("regolament", "reg."), "provvedimento": ("provvediment", "provv")}
EU_AFTER_RE = re.compile(r"^\s*(\(ue\)|\(ce\)|\(cee\)|ue\b|ce\b|delegat|di esecuzione|europe)", re.I)
YEAR = r"(\d{4}|\d{2})\b"
REF_RE = re.compile(
    rf"\bnn?(?:\.|um\.?|umero)?\s*(\d{{1,5}})\b(?!\s*[/.]\s*\d{{1,2}}[/.])"
    rf"(?:\s*/\s*{YEAR}|\s*(?:,\s*)?del(?:l)?\s+(\d{{1,2}})\s*(?:°|º)?\s+({MONTH_RE})\s+(\d{{4}}))?", re.I)
# "Regolamenti 24/2016, 38/2018 e 45/2020", "Regolamento 4/06": number/year right after the type word
DIRECT_RE = re.compile(rf"^\s*(?:(ivass|isvap)\s+)?(\d{{1,5}})\s*/\s*{YEAR}", re.I)
# further items of a list: "nn. 15/2008 (gruppo), 18/2008 vigilanza supplementare, 7/2007 (bilancio)"
NUM_YEAR_RE = re.compile(rf"\b(\d{{1,5}})\s*/\s*{YEAR}")
LIST_TAIL_RE = re.compile(rf"^\s*(?:,|e|ed)\s*(\d{{1,5}})\s*/\s*{YEAR}", re.I)
REPEAL_BEFORE_RE = re.compile(r"abrogat\w*\s+(?:dal|dai|dalla|dalle|con il|con i|con|da)\s*$", re.I)
# "come modificato dai Provv. nn. 135/2023 e 150/2024": earlier amendments, mentioned as context
# or "Modificato dal Provvedimento n. 158": acts that amended this one, not acts it amends
CONTEXT_BEFORE_RE = re.compile(r"(?:(?:gia|come|successivamente|cosi)\s+modificat\w*(?:\s+e\s+integrat\w*)?\s+(?:dal|dai|dalla|dalle|con il|con i|con|da)?"
                               r"|\bmodificat[oaie]\w*(?:\s+e\s+integrat\w*)?\s+(?:dal|dai|dalla|dalle|da))\s*$", re.I)


def _year4(y) -> int | None:
    if not y:
        return None
    y = int(y)
    return y if y >= 100 else (1900 + y if y >= 50 else 2000 + y)


def find_refs(text: str, target: str = "regolamento", switch_date: str = "2013-01-01") -> list[dict]:
    """Acts of one type ("regolamento" or "provvedimento") cited in a title, in order, without duplicates.

    Handles "Regolamento IVASS n. 7/2014", "Regolamento ISVAP n. 5 del 16 ottobre 2006",
    "Provvedimento IVASS del 5 agosto 2014, n. 18", lists ("n. 24 ..., n. 38 ... e n. 40",
    "nn. 40/2018 e 41/2018", "Regolamenti 24/2016, 38/2018 e 45/2020") and two-digit years ("n. 22/08").
    EU regulations, decrees and laws are ignored.
    Role "repealed_by" when the title says the act was repealed by it ("abrogato dal Regolamento ISVAP
    n. 22/08"), else "cited".
    """
    t = fold(text).replace("°", " ")
    prefixes = TARGET_PREFIX[target]
    out, seen = [], set()

    def add(auth, number, year, role):
        if auth is None and year is not None:
            auth = "IVASS" if f"{year:04d}-12-31" >= switch_date else "ISVAP"
        k = (auth, number, role)
        if k not in seen:
            seen.add(k)
            out.append({"kind": target, "authority": auth, "number": number, "year": year, "role": role})

    types = list(TYPE_RE.finditer(t))
    for i, tm in enumerate(types):
        if not tm.group(1).startswith(prefixes):
            continue
        seg_end = types[i + 1].start() if i + 1 < len(types) else len(t)
        seg = t[tm.end():seg_end]
        if EU_AFTER_RE.match(seg):
            continue
        if CONTEXT_BEFORE_RE.search(t[:tm.start()]):
            continue
        role = "repealed_by" if REPEAL_BEFORE_RE.search(t[:tm.start()]) else "cited"
        plural = tm.group(1).endswith(("i", "provv")) or re.match(r"^\s*(?:(?:ivass|isvap)\s+)?nn\b", seg)
        d = DIRECT_RE.match(seg)
        firsts = []
        if d:
            firsts.append((d.group(1), int(d.group(2)), _year4(d.group(3)), d.end()))
        for m in REF_RE.finditer(seg):
            between = seg[:m.start()]
            if re.search(r"\d{4}/\d+", between) and not d:
                break
            auths = AUTH_RE.findall(between)
            date_year = re.findall(r"\b(\d{4})\b", between)          # "del 5 agosto 2014, n. 18"
            year = _year4(m.group(2)) or (int(m.group(5)) if m.group(5) else None) or \
                (int(date_year[-1]) if date_year and re.search(MONTH_RE, between) else None)
            firsts.append((auths[-1] if auths else None, int(m.group(1)), year, m.end()))
            if not plural:
                break
        if not firsts:
            continue
        auth_all = next((a for a, *_ in firsts if a), None) or (AUTH_RE.search(seg[:40]).group(1) if AUTH_RE.search(seg[:40]) else None)
        last_end = 0
        for a, n, y, e in firsts:
            add((a or auth_all or "").upper() or None, n, y, role)
            last_end = max(last_end, e)
        if plural:
            # remaining "NUM/YEAR" items of the list, up to the next act type word
            for m in NUM_YEAR_RE.finditer(seg[last_end:]):
                add((auth_all or "").upper() or None, int(m.group(1)), _year4(m.group(2)), role)
        else:
            rest = seg[last_end:]
            while True:
                tail = LIST_TAIL_RE.match(rest)
                if not tail:
                    break
                add((auth_all or "").upper() or None, int(tail.group(1)), _year4(tail.group(2)), role)
                rest = rest[tail.end():]
    return out


def find_regulation_refs(text: str, switch_date: str = "2013-01-01") -> list[dict]:
    return find_refs(text, "regolamento", switch_date)


def resolve_refs(refs: list[dict], catalog_keys: set[str], prefix: str = "REG") -> tuple[list[str], list[dict]]:
    """Keys of the cited regulations found in the catalogue, and the references left unresolved.

    A reference without authority is resolved only if exactly one authority has that number.
    """
    keys, unresolved = [], []
    for r in refs:
        cands = [f"{prefix}-{r['authority']}-{r['number']}"] if r["authority"] else \
                [f"{prefix}-{a}-{r['number']}" for a in ("IVASS", "ISVAP")]
        found = [k for k in cands if k in catalog_keys]
        if len(found) == 1:
            if found[0] not in keys:
                keys.append(found[0])
        elif r["authority"] is None and r.get("year"):
            # authority not stated but year known: decided by the year (IVASS from 2013)
            k = f"{prefix}-{'IVASS' if r['year'] >= 2013 else 'ISVAP'}-{r['number']}"
            if k in catalog_keys and k not in keys:
                keys.append(k)
            elif k not in catalog_keys:
                unresolved.append(r)
        else:
            unresolved.append(r)
    return keys, unresolved
