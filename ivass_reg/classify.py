"""Topic classification of the acts.

1. Keywords: each topic has strong / medium / weak regular expressions (config/keywords_it.json)
   matched on the folded title and description; matches are combined with a noisy-OR.
2. Inheritance: an act that amends regulations (typically a provvedimento) takes the primary
   topic of the amended regulation, unless its own text gives a strong national signal; the
   topics of the other amended regulations become secondary.
3. Overrides (data/overrides/overrides.json) win over both.

Acts whose best score is below the review threshold get the topic "other" and review_required.
"""
from __future__ import annotations

import re
from collections import Counter

from .text import fold


class KeywordClassifier:
    def __init__(self, cfg, notices: bool = False):
        s = cfg.settings["classification"]
        self.weights = s["weights"]
        self.secondary_min = s["secondary_min"]
        self.review_below = s["review_below"]
        self.national = {m["id"] for m in cfg.taxonomy["macro_topics"] if not m.get("shared_with_eiopa")}
        self.patterns = {
            topic: [(re.compile(p), self.weights[level], level, p)
                    for level, plist in levels.items() for p in plist]
            for topic, levels in cfg.keywords["topics"].items()
        }
        if notices:                             # patterns only for consultations and letters to the market
            for topic, levels in cfg.keywords.get("notices", {}).get("topics", {}).items():
                self.patterns.setdefault(topic, []).extend(
                    (re.compile(p), self.weights[level], level, p) for level, plist in levels.items() for p in plist)

    def scores(self, text: str) -> tuple[dict[str, float], dict[str, list[str]]]:
        t = fold(text)
        scores, evidence = {}, {}
        for topic, pats in self.patterns.items():
            miss, hits = 1.0, []
            for rx, w, level, p in pats:
                m = rx.search(t)
                if m:
                    miss *= 1 - w
                    hits.append(f"{level}: {m.group(0)}")
            if hits:
                scores[topic] = round(1 - miss, 4)
                evidence[topic] = hits
        return scores, evidence

    def classify_text(self, text: str) -> dict:
        scores, evidence = self.scores(text)
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        if not ranked or ranked[0][1] < self.review_below:
            return {"primary_topic": "other", "secondary_topics": [k for k, v in ranked if v >= self.secondary_min],
                    "classification_score": ranked[0][1] if ranked else 0.0, "classification_method": "keywords",
                    "classification_evidence": evidence, "review_required": True}
        primary, score = ranked[0]
        return {"primary_topic": primary,
                "secondary_topics": [k for k, v in ranked[1:] if v >= self.secondary_min],
                "classification_score": score, "classification_method": "keywords",
                "classification_evidence": evidence, "review_required": False}


def classify_catalog(acts: list[dict], cfg, overrides: dict | None = None) -> list[dict]:
    """Classify every act in place (regulations first, so that amendments can inherit)."""
    clf = KeywordClassifier(cfg)
    by_key = {a["key"]: a for a in acts}
    overrides = overrides or {}

    def own(a):
        return clf.classify_text(f"{a.get('title', '')} {a.get('description', '')}")

    # pass 1: acts that amend nothing (normally the regulations)
    for a in acts:
        if not a.get("amends"):
            a.update(own(a))
            _apply_override(a, overrides)
    # pass 2: acts that amend other acts; chains (provvedimento -> provvedimento -> regolamento) need some rounds
    pending = [a for a in acts if a.get("amends")]
    for _ in range(3):
        for a in pending:
            a.update(_inherit(a, own(a), by_key, clf, "amends"))
            _apply_override(a, overrides)
    # pass 3: no signal of their own, but they cite an act ("attuazione dell'art. 62 del Regolamento n. 21/2008")
    for a in acts:
        if a["primary_topic"] == "other" and not a.get("amends") and a.get("cites") and a.get("classification_method") != "override":
            a.update(_inherit(a, own(a), by_key, clf, "cites"))
            _apply_override(a, overrides)
    return acts


def _inherit(a: dict, mine: dict, by_key: dict, clf: KeywordClassifier, field: str) -> dict:
    parents = [by_key[k] for k in a[field] if k in by_key and by_key[k].get("primary_topic")]
    inherited = [p["primary_topic"] for p in parents if p["primary_topic"] != "other"]
    if not inherited:
        # amended act missing or unclassified: the act's own title decides; review only if that is weak too
        out = dict(mine)
        out["review_required"] = mine["review_required"]
        return out
    # a strong topic in the act's own title that the amended acts do not have is the subject of the
    # amendment ("modifiche ai Regolamenti 24, 38, 40 e 45 in materia di finanza sostenibile")
    if (mine["primary_topic"] != "other" and mine["classification_score"] >= clf.weights["strong"]
            and mine["primary_topic"] not in inherited):
        out = dict(mine)
        out["secondary_topics"] = _unique(mine["secondary_topics"] + inherited)
        return out
    # most frequent topic among the amended acts; ties broken by the act's own title, then by order
    counts = Counter(inherited)
    top = max(counts.values())
    ties = [t for t in _unique(inherited) if counts[t] == top]
    primary = max(ties, key=lambda t: (_score_of(mine, t, clf), -ties.index(t)))
    score = max(p["classification_score"] for p in parents if p["primary_topic"] == primary)
    secondary = _unique([t for t in inherited if t != primary]
                        + [t for t in [mine["primary_topic"]] + mine["secondary_topics"]
                           if t not in ("other", primary) and mine["classification_evidence"].get(t)
                           and _score_of(mine, t, clf) >= clf.secondary_min])
    return {"primary_topic": primary, "secondary_topics": secondary, "classification_score": score,
            "classification_method": "inherited" if field == "amends" else "inherited_cited",
            "classification_evidence": mine["classification_evidence"],
            "inherited_from": [p["key"] for p in parents if p["primary_topic"] == primary],
            "review_required": bool(any(p.get("review_required") for p in parents if p["primary_topic"] == primary))}


def _score_of(result: dict, topic: str, clf: KeywordClassifier) -> float:
    hits = result["classification_evidence"].get(topic, [])
    miss = 1.0
    for h in hits:
        miss *= 1 - clf.weights[h.split(":", 1)[0]]
    return 1 - miss


def _unique(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out


def _apply_override(a: dict, overrides: dict) -> None:
    o = overrides.get(a["key"])
    if not o:
        return
    for field in ("primary_topic", "secondary_topics"):
        if field in o:
            a[field] = o[field]
    if "primary_topic" in o or "secondary_topics" in o:
        a["classification_method"] = "override"
        a["review_required"] = False
    a["override_note"] = o.get("note")
