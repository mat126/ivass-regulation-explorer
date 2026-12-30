"""Outputs: catalogue JSON, web data file, Excel export, history and update report."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import __version__
from .documents import excerpt_counts
from .news import write_news

WEB_FIELDS = ["key", "kind", "authority", "number", "date", "year", "month", "title", "url",
              "gu_number", "gu_date", "last_updated", "documents", "amends", "amends_unresolved",
              "amended_by", "cites", "repealed_by", "repealed_by_unresolved", "repeals", "explanation", "primary_topic", "secondary_topics", "classification_score",
              "classification_method", "classification_evidence", "inherited_from", "review_required",
              "override_note", "first_seen", "listed", "excerpt"]
# internal bookkeeping of the excerpt, not needed by the web app
EXCERPT_PRIVATE = {"signature", "sha256", "extractor_version", "error", "checked_at", "chars", "doc_type"}


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def counts(acts: list[dict]) -> dict:
    return {
        "acts": len(acts),
        "regolamenti": sum(a["kind"] == "regolamento" for a in acts),
        "regolamenti_ivass": sum(a["kind"] == "regolamento" and a["authority"] == "IVASS" for a in acts),
        "regolamenti_isvap": sum(a["kind"] == "regolamento" and a["authority"] == "ISVAP" for a in acts),
        "provvedimenti": sum(a["kind"] == "provvedimento" for a in acts),
        "amending": sum(bool(a.get("amends")) for a in acts),
        "repealed_in_title": sum(bool(a.get("repealed_by") or a.get("repealed_by_unresolved")) for a in acts),
        "review_required": sum(bool(a.get("review_required")) for a in acts),
        "by_topic": dict(Counter(a["primary_topic"] for a in acts).most_common()),
        "excerpts": excerpt_counts(acts),
    }


def web_act(a: dict) -> dict:
    out = {k: a.get(k) for k in WEB_FIELDS if a.get(k) not in (None, [], "")}
    ex = out.get("excerpt")
    if ex:
        ex = {k: v for k, v in ex.items() if k not in EXCERPT_PRIVATE}
        if ex.get("status") != "ok":
            ex = None
        out["excerpt"] = ex
        if not ex:
            del out["excerpt"]
    return out


def web_data(cfg, acts: list[dict], runs: list[dict], now: str) -> dict:
    s = cfg.settings
    return {
        "meta": {
            "generated_at": now,
            "source": {"name": s["source"]["name"], "base_url": s["source"]["base_url"],
                       "listings": {k: s["source"]["base_url"] + v for k, v in s["source"]["listings"].items()},
                       "attribution": s["source"]["attribution"]},
            "disclaimers": s["disclaimers"],
            "taxonomy": [{k: m[k] for k in ("id", "label", "label_it", "shared_with_eiopa") if k in m}
                         for m in cfg.taxonomy["macro_topics"]],
            "versions": {"app": __version__, "pipeline": s["pipeline_version"],
                         "classification": s["classification_version"]},
            "counts": counts(acts),
            "history": runs[-20:],
            "latest_act": max((a.get("date") or "" for a in acts), default=None),
        },
        "acts": [web_act(a) for a in acts],
    }


def write_web_data(path: Path, data: dict) -> None:
    # classic script (works from file://); "</" escaped so that no text can close the tag
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"window.IVASS_DATA = {body};\n", encoding="utf-8")


def write_excel(path: Path, cfg, acts: list[dict]) -> None:
    from openpyxl import Workbook
    labels = {m["id"]: m["label_it"] for m in cfg.taxonomy["macro_topics"]}
    wb = Workbook()
    ws = wb.active
    ws.title = "Atti"
    head = ["Chiave", "Tipo", "Autorità", "Numero", "Data", "Titolo", "Argomento principale",
            "Argomenti secondari", "Modifica", "Modificato da", "Abrogato da (dal titolo)", "Da rivedere", "Pagina IVASS",
            "Ambito di applicazione (estratto dal PDF)", "Motivazione (estratto dal PDF)", "Articoli CAP (Fonti normative)"]
    ws.append(head)
    for a in acts:
        ws.append([a["key"], a["kind"], a["authority"], a["number"], a.get("date"), a.get("title"),
                   labels.get(a["primary_topic"], a["primary_topic"]),
                   ", ".join(labels.get(t, t) for t in a.get("secondary_topics", [])),
                   ", ".join(a.get("amends", [])), ", ".join(a.get("amended_by", [])),
                   ", ".join(a.get("repealed_by", [])), "sì" if a.get("review_required") else "", a["url"],
                   ((a.get("excerpt") or {}).get("scope") or {}).get("text"),
                   " | ".join((a.get("excerpt") or {}).get("purpose") or []) or None,
                   ", ".join((a.get("excerpt") or {}).get("cap_articles") or []) or None])
    ws.append([])
    ws.append([cfg.settings["source"]["attribution"]])
    ws.append(["Strumento non ufficiale: argomenti assegnati in automatico, possono essere errati."])
    ws.freeze_panes = "A2"
    for col, width in zip("ABCDEFGHIJKLMNOP", (18, 14, 9, 8, 11, 90, 28, 30, 24, 30, 24, 10, 60, 80, 80, 30)):
        ws.column_dimensions[col].width = width
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def write_report(path: Path, run: dict, acts_by_key: dict) -> None:
    lines = [f"# Update {run['run_at'][:10]}", "", f"Mode: {run['mode']}. Acts in the catalogue: {run['acts_total']}.", ""]
    if run["new"]:
        lines += ["## New acts", "", "| Act | Date | Title | Topic |", "|---|---|---|---|"]
        for k in run["new"]:
            a = acts_by_key[k]
            title = (a.get("title") or "").replace("|", "/")
            lines.append(f"| [{k}]({a['url']}) | {a.get('date') or ''} | {title} | {a['primary_topic']} |")
    else:
        lines.append("No new acts.")
    ex = run.get("excerpts")
    if ex:
        lines += ["", "## PDF excerpts", "",
                  f"Read in this run: {ex['extracted']} downloaded, {ex['from_cache']} from the cache; errors: {ex['errors']}; "
                  f"left for the next run: {ex['pending']}." + (f" Skipped: {ex['skipped']}." if ex.get("skipped") else "")]
        bad = [a for a in acts_by_key.values() if (a.get("excerpt") or {}).get("status") in ("no_text", "error")]
        if bad:
            lines += ["", "Acts whose PDF gave no text (scans?) or an error:", ""]
            lines += [f"- [{a['key']}]({a['url']}): {a['excerpt']['status']}" for a in sorted(bad, key=lambda x: x["key"])]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_outputs(repo: Path, cfg, acts: list[dict], runs: list[dict], run: dict, now: str) -> dict:
    processed = repo / "data" / "processed"
    write_json(processed / "catalog.json", {"generated_at": now, "pipeline_version": cfg.settings["pipeline_version"],
                                            "counts": counts(acts), "acts": acts})
    write_json(repo / "data" / "history" / "runs.json", runs)
    web_file = repo / "web" / "assets" / "data" / "catalog_data.js"
    write_web_data(web_file, web_data(cfg, acts, runs, now))
    write_news(web_file)
    write_excel(processed / "catalog.xlsx", cfg, acts)
    report = None
    ex = run.get("excerpts") or {}
    if run["new"] or run["mode"] == "full" or ex.get("extracted") or ex.get("errors"):
        report = repo / "reports" / f"update_{now[:10]}.md"
        write_report(report, run, {a["key"]: a for a in acts})
    return {"counts": counts(acts), "run": run, "report": str(report) if report else None}
