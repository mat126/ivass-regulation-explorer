"""Search over the acts (BM25 on Italian text), identical to web/js/search.js.

The browser runs the search; this module reproduces it in Python for the parity test
(tests/test_search_parity.py). BM25 follows rank_bm25.BM25Okapi, as in the other projects.

Italian tokenization: accents removed, stopwords dropped, and a light stemming that removes
the final vowel of words longer than 4 letters, so that singular and plural match
("regolamento" / "regolamenti", "frode" / "frodi").
"""
from __future__ import annotations

import math
import re
import unicodedata

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = set("""
a ad al allo alla ai agli alle anche che chi con col come da dal dallo dalla dai dagli dalle dei degli
del dell della delle dello di e ed gli i il in la le lo ma ne nei negli nel nell nella nelle nello non
o od per piu po quale quali quella quelle quelli quello questa queste questi questo se si sia sono
su sul sull sulla sulle sullo sui sugli tra fra un una uno l d dall all n art
""".split())
ID_RE = re.compile(r"^\s*(?:(reg|regolamento|provv|provvedimento|consultazione)\.?\s*)?(?:(ivass|isvap)\s*)?(?:n\.?\s*)?"
                   r"(\d{1,4})(?:\s*/\s*(\d{4}))?\s*$", re.I)


# consultations and letters rank below the acts on the same words: their short texts would always win
NOTICE_WEIGHT = 0.45


def fold(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "")
    s = "".join(ch for ch in s if not unicodedata.category(ch).startswith("M"))
    return s.lower()


def stem(t: str) -> str:
    return t[:-1] if len(t) > 4 and t[-1] in "aeio" else t


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in TOKEN_RE.findall(fold(text)) if t not in STOPWORDS]


def excerpt_text(act: dict) -> str:
    """Text of the PDF excerpts that is searched too: scope, reasons, operative part, article titles."""
    ex = act.get("excerpt") or {}
    if ex.get("status") != "ok":
        return ""
    parts = [(ex.get("scope") or {}).get("text") or "", *(ex.get("purpose") or []),
             (ex.get("operative") or {}).get("text") or "", *(x["title"] for x in ex.get("articles") or [])]
    return "\n".join(p for p in parts if p)


def doc_text(act: dict) -> str:
    if act.get("label"):                                       # consultations and letters to the market
        return f"{act['label']} {act['authority']} {act.get('year') or ''}\n{act.get('title') or ''}\n{act.get('summary') or ''}"
    kind = "regolamento" if act["kind"] == "regolamento" else "provvedimento"
    expl = (act.get("explanation") or {}).get("it") or ""
    return f"{kind} {act['authority']} {act['number']} {act.get('year') or ''}\n{act.get('title') or ''}\n{expl}\n{excerpt_text(act)}"


class BM25:
    """BM25 Okapi with the same IDF floor as rank_bm25."""

    def __init__(self, corpus_tokens, k1=1.5, b=0.75, epsilon=0.25):
        self.k1, self.b = k1, b
        self.N = len(corpus_tokens)
        self.doc_len = [len(d) for d in corpus_tokens]
        self.avgdl = sum(self.doc_len) / self.N if self.N else 0
        self.postings = {}
        for d, toks in enumerate(corpus_tokens):
            tf = {}
            for t in toks:
                tf[t] = tf.get(t, 0) + 1
            for t, f in tf.items():
                self.postings.setdefault(t, []).append((d, f))
        self.idf, idf_sum, negative = {}, 0.0, []
        for t, lst in self.postings.items():
            n = len(lst)
            idf = math.log(self.N - n + 0.5) - math.log(n + 0.5)
            self.idf[t] = idf
            idf_sum += idf
            if idf < 0:
                negative.append(t)
        eps = epsilon * idf_sum / len(self.idf) if self.idf else 0
        for t in negative:
            self.idf[t] = eps

    def scores(self, query_tokens):
        s = [0.0] * self.N
        for q in query_tokens:
            for d, f in self.postings.get(q, []):
                denom = f + self.k1 * (1 - self.b + self.b * self.doc_len[d] / self.avgdl)
                s[d] += self.idf[q] * (f * (self.k1 + 1)) / denom
        return s


def rank(scores, n=None):
    idx = sorted((i for i, v in enumerate(scores) if v > 0), key=lambda i: (-scores[i], i))
    return idx if n is None else idx[:n]


class ActSearch:
    def __init__(self, acts, k1=1.5, b=0.75):
        self.acts = acts
        self.bm25 = BM25([tokenize(doc_text(a)) for a in acts], k1=k1, b=b)

    def parse_id(self, query):
        m = ID_RE.match(query or "")
        if not m:
            return None
        kind = {"reg": "regolamento", "regolamento": "regolamento", "provv": "provvedimento",
                "provvedimento": "provvedimento", "consultazione": "consultazione"}.get((m.group(1) or "").lower())
        return {"kind": kind, "authority": (m.group(2) or "").upper() or None,
                "number": int(m.group(3)), "year": int(m.group(4)) if m.group(4) else None}

    def search(self, query):
        pid = self.parse_id(query)
        if pid:
            hits = [i for i, a in enumerate(self.acts)
                    if a["number"] == pid["number"]
                    and (not pid["kind"] or a["kind"] == pid["kind"])
                    and (not pid["authority"] or a["authority"] == pid["authority"])
                    and (not pid["year"] or (a.get("number_year") or a.get("year")) == pid["year"])]
            if hits:
                return {"indices": hits, "id_match": True}
        scores = self.bm25.scores(tokenize(query))
        return {"indices": rank([v * NOTICE_WEIGHT if a.get("label") else v for a, v in zip(self.acts, scores)]), "id_match": False}
