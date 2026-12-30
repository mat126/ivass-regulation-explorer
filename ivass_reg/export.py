"""Outputs: catalogue JSON, web data file, Excel export, history and update report."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import __version__
from .documents import excerpt_counts
from .news import write_news
from .notices import KINDS as NOTICE_KINDS
from .notices import state

WEB_FIELDS = ["key", "kind", "authority", "number", "date", "year", "month", "title", "url",
              "gu_number", "gu_date", "last_updated", "documents", "amends", "amends_unresolved",
              "amended_by", "cites", "repealed_by", "repealed_by_unresolved", "repeals", "explanation", "primary_topic", "secondary_topics", "classification_score",
              "classification_method", "classification_evidence", "inherited_from", "review_required",
              "override_note", "first_seen", "listed", "excerpt",
              # consultations and letters to the market
              "label", "label_en", "number_year", "deadline", "outcome", "final_acts", "about", "summary",
              "consultations", "letters"]
# internal bookkeeping of the excerpt, not needed by the web app
EXCERPT_PRIVATE = {"signature", "sha256", "extractor_version", "error", "checked_at", "chars", "doc_type"}


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def counts(everything: list[dict]) -> dict:
    acts = [a for a in everything if a["kind"] not in NOTICE_KINDS]
    return {
        "acts": len(acts),
        "consultazioni": sum(a["kind"] == "consultazione" for a in everything),
        "lettere": sum(a["kind"] == "lettera" for a in everything),
        "regolamenti": sum(a["kind"] == "regolamento" for a in acts),
        "regolamenti_ivass": sum(a["kind"] == "regolamento" and a["authority"] == "IVASS" for a in acts),
        "regolamenti_isvap": sum(a["kind"] == "regolamento" and a["authority"] == "ISVAP" for a in acts),
        "provvedimenti": sum(a["kind"] == "provvedimento" for a in acts),
        "amending": sum(bool(a.get("amends")) for a in acts),
        "repealed_in_title": sum(bool(a.get("repealed_by") or a.get("repealed_by_unresolved")) for a in acts),
        "review_required": sum(bool(a.get("review_required")) for a in everything),
        "by_topic": dict(Counter(a["primary_topic"] for a in everything).most_common()),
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
                       "listings": {k: s["source"]["base_url"] + v
                                    for k, v in {**s["source"]["listings"], **s["source"].get("notices", {})}.items()},
                       "attribution": s["source"]["attribution"]},
            "disclaimers": s["disclaimers"],
            "taxonomy": [{k: m[k] for k in ("id", "label", "label_it", "shared_with_eiopa") if k in m}
                         for m in cfg.taxonomy["macro_topics"]],
            "versions": {"app": __version__, "pipeline": s["pipeline_version"],
                         "classification": s["classification_version"]},
            "counts": counts(acts),
            "history": runs[-20:],
            "latest_act": max((a.get("date") or "" for a in acts if a["kind"] not in NOTICE_KINDS), default=None),
        },
        "acts": [web_act(a) for a in acts],
    }


def write_web_data(path: Path, data: dict) -> None:
    # classic script (works from file://); "</" escaped so that no text can close the tag
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"window.IVASS_DATA = {body};\n", encoding="utf-8")


def _notices_sheet(wb, cfg, notices: list[dict], by_key: dict, today: str) -> None:
    labels = {m["id"]: m["label_it"] for m in cfg.taxonomy["macro_topics"]}
    names = {"open": "aperta ai commenti", "closed": "commenti chiusi, esito non pubblicato", "concluded": "conclusa"}
    ws = wb.create_sheet("Consultazioni e lettere")
    ws.append(["Chiave", "Tipo", "Documento", "Data", "Titolo", "Argomento principale", "Termine per i commenti",
               "Stato", "Atto finale", "Atti a cui si riferisce", "Sintesi IVASS", "Pagina IVASS"])
    ref = lambda ks: ", ".join(by_key[k].get("label") or k for k in ks or [])  # noqa: E731
    for n in notices:
        ws.append([n["key"], n["kind"], n["label"], n.get("date"), n["title"], labels.get(n["primary_topic"], n["primary_topic"]),
                   n.get("deadline"), names.get(state(n, today)), ref(n.get("final_acts")), ref(n.get("about") or n.get("cites")),
                   n.get("summary"), n["url"]])
    ws.freeze_panes = "A2"
    for col, width in zip("ABCDEFGHIJKL", (24, 14, 34, 11, 90, 28, 14, 34, 24, 30, 80, 60)):
        ws.column_dimensions[col].width = width


def write_excel(path: Path, cfg, everything: list[dict], today: str) -> None:
    from openpyxl import Workbook
    acts = [a for a in everything if a["kind"] not in NOTICE_KINDS]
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
    notices = [a for a in everything if a["kind"] in NOTICE_KINDS]
    if notices:
        _notices_sheet(wb, cfg, notices, {a["key"]: a for a in everything}, today)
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
    if run.get("added"):
        lines += ["", "## Added for the first time", ""] + [f"- {k}: {n}" for k, n in run["added"].items()]
        rows = [a for a in acts_by_key.values() if a["kind"] in NOTICE_KINDS]
        topics = Counter(a["primary_topic"] for a in rows)
        lines += ["", "| Topic | Entries |", "|---|---|"] + [f"| {t} | {n} |" for t, n in topics.most_common()]
        weak = [a for a in rows if a.get("review_required")]
        if weak:
            lines += ["", f"Topic to be reviewed ({len(weak)}):", ""] + [f"- [{a['key']}]({a['url']}): {a['title']}" for a in weak]
        lost = [a for a in rows if a["kind"] == "consultazione" and a.get("outcome") and not a.get("final_acts")]
        if lost:
            lines += ["", f"Outcome published, final act not found in the catalogue ({len(lost)}):", ""] + \
                     [f"- [{a['key']}]({a['url']}): {a['label']} - {a['title']}" for a in lost]
    if run.get("outcomes"):
        lines += ["", "## Outcomes of consultations", ""] + \
                 [f"- [{k}]({acts_by_key[k]['url']}): {', '.join(acts_by_key[k].get('final_acts') or []) or 'see the page'}" for k in run["outcomes"]]
    if run.get("short_pages"):
        lines += ["", f"WARNING: listing pages with fewer entries than expected: {run['short_pages']}"]
    if run.get("double_entries"):
        lines += ["", "WARNING: entries left out because their number is already in the listing: " + ", ".join(run["double_entries"])]
    if run.get("pages_not_found"):
        lines += ["", "WARNING: pages not found on the site, only the data of the listing: " + ", ".join(run["pages_not_found"])]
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
    write_excel(processed / "catalog.xlsx", cfg, acts, now[:10])
    report = None
    ex = run.get("excerpts") or {}
    if (run["new"] or run["mode"] == "full" or ex.get("extracted") or ex.get("errors") or run.get("added")
            or run.get("outcomes") or run.get("short_pages") or run.get("double_entries")):
        report = repo / "reports" / f"update_{now[:10]}.md"
        write_report(report, run, {a["key"]: a for a in acts})
    return {"counts": counts(acts), "run": run, "report": str(report) if report else None}
