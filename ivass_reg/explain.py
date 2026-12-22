"""Deterministic explanation of what an act amends (level 1: from title and description).

No generated summaries: every sentence is built from data found in the IVASS pages.
"""
from __future__ import annotations

AUTH_LABEL = {"IVASS": "IVASS", "ISVAP": "ISVAP"}


KIND_IT = {"regolamento": "Regolamento", "provvedimento": "Provvedimento"}
KIND_EN = {"regolamento": "Regulation", "provvedimento": "Provvedimento"}


def reg_label(act: dict) -> str:
    year = f"/{act['date'][:4]}" if act.get("date") else ""
    return f"{KIND_IT[act.get('kind', 'regolamento')]} {act['authority']} n. {act['number']}{year}"


def reg_label_en(act: dict) -> str:
    year = f"/{act['date'][:4]}" if act.get("date") else ""
    return f"{act['authority']} {KIND_EN[act.get('kind', 'regolamento')]} No {act['number']}{year}"


def explain(act: dict, by_key: dict) -> dict | None:
    """{"it": ..., "en": ...} for an act that amends regulations, else None."""
    keys = act.get("amends") or []
    unresolved = act.get("amends_unresolved") or []
    if not keys and not unresolved:
        return None
    it_parts, en_parts = [], []
    for k in keys:
        reg = by_key.get(k)
        if reg:
            it_parts.append(f"{reg_label(reg)} ({reg['title']})")
            en_parts.append(f"{reg_label_en(reg)} ({reg['title']})")
    for r in unresolved:
        auth = r.get("authority") or ""
        year = f"/{r['year']}" if r.get("year") else ""
        kind = r.get("kind", "regolamento")
        it_parts.append(f"{KIND_IT[kind]} {auth} n. {r['number']}{year} (non presente nel catalogo)".replace("  ", " "))
        en_parts.append(f"{auth} {KIND_EN[kind]} No {r['number']}{year} (not in the catalogue)".strip())
    single_it = {"regolamento": "Modifica il ", "provvedimento": "Modifica il "}
    verb_it = single_it["regolamento"] if len(it_parts) == 1 else "Modifica: "
    verb_en = "Amends " if len(en_parts) == 1 else "Amends: "
    return {"it": verb_it + "; ".join(it_parts) + ".", "en": verb_en + "; ".join(en_parts) + "."}
