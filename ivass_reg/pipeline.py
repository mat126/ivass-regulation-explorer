"""Build or update the catalogue.

update (default): reads the listings from the first page until a page with only known acts,
downloads the pages of the new acts (and of the regulations they amend, whose consolidated
text changes), then classifies and exports the whole catalogue.
full: reads every listing page and every act page (first build, about 25 minutes at 5 s per request).
Then the PDF of every act without an excerpt (or whose document changed) is read, and the
deterministic excerpts are stored in the act (ivass_reg/documents.py).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .acts import act_key, authority_for, find_refs, parse_heading, resolve_refs
from .classify import classify_catalog
from .config import load_config
from .crawl import crawl_listing, fetch_details
from .documents import update_excerpts
from .explain import explain
from .export import write_outputs
from .parse import split_title
from .text import fold

AUTH_ONLY_RE = re.compile(r"\b(IVASS|ISVAP)\b", re.I)
AMEND_WORDS_RE = re.compile(r"\bmodific|\bintegrazion|\bsostituzion|\babrogazion|\bderoga|\bdifferiment|\badeguament")


def link_refs(a: dict, keys: set[str], switch: str) -> None:
    """amends / cites / repealed_by of an act, from the regulations and provvedimenti cited in its title."""
    refs = []
    for target, prefix in (("regolamento", "REG"), ("provvedimento", "PROVV")):
        for r in find_refs(a["title"], target, switch):
            if r["kind"] == a["kind"] and (r["authority"], r["number"]) == (a["authority"], a["number"]):
                continue                                        # the act citing itself
            refs.append((prefix, r))
    amending = bool(AMEND_WORDS_RE.search(fold(a["title"])))
    a["amends"], a["amends_unresolved"], a["cites"] = [], [], []
    a["repealed_by"], a["repealed_by_unresolved"] = [], []
    for prefix, r in refs:
        found, left = resolve_refs([r], keys, prefix)
        if r["role"] == "repealed_by":
            a["repealed_by"] += [k for k in found if k not in a["repealed_by"]]
            a["repealed_by_unresolved"] += left
        elif amending:
            a["amends"] += [k for k in found if k not in a["amends"]]
            a["amends_unresolved"] += left
        else:
            a["cites"] += [k for k in found if k not in a["cites"]]


class CheckError(Exception):
    """A critical check failed: nothing is written."""


def _read_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def entry_to_act(e: dict, switch_date: str) -> dict:
    # authority only from the heading ("Provvedimento IVASS n. 179 ..."): the description may cite acts of
    # the other authority ("modifica il Reg. ISVAP n. 24/2008"); without it, the date decides
    head = parse_heading(e.get("heading", ""), switch_date)
    date = head["date"] or e.get("date")
    number = e["number"]                                   # from the URL: always present
    explicit = AUTH_ONLY_RE.search(e.get("heading", ""))
    authority = authority_for(date, explicit.group(1) if explicit else None, switch_date) \
        or ("IVASS" if e["year_path"] >= int(switch_date[:4]) else "ISVAP")
    return {
        "key": act_key(e["kind"], authority, number),
        "kind": e["kind"], "authority": authority, "number": number,
        "date": date, "year": int(date[:4]) if date else e["year_path"],
        "month": int(date[5:7]) if date else None,
        "title": split_title(e) or e.get("heading") or "",
        "url": e["url"],
    }


def run_pipeline(repo_dir, fetcher, full: bool = False, now: str | None = None, log=print,
                 offline: bool = False, excerpts: bool = True) -> dict:
    """offline=True: no request at all; references, topics and outputs are recomputed from the
    catalogue already saved (after a change to the rules or to the overrides); PDF excerpts are
    recomputed only from PDFs already in the cache.
    excerpts=False: PDFs are not read (the excerpts already stored are kept)."""
    repo = Path(repo_dir)
    cfg = load_config(repo / "config")
    s = cfg.settings
    switch = s["authority_switch_date"]
    now = now or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    today = now[:10]
    processed, history_dir = repo / "data" / "processed", repo / "data" / "history"
    previous = _read_json(processed / "catalog.json", {"acts": []})
    prev_acts = {a["key"]: a for a in previous["acts"]}
    overrides = _read_json(repo / "data" / "overrides" / "overrides.json", {})
    known_urls = {a["url"] for a in prev_acts.values()}

    # ------------------------------------------------------------ 1. listings
    if offline and not prev_acts:
        raise CheckError("Offline mode needs data/processed/catalog.json: run a normal update first.")
    listed = []
    for kind, path in ([] if offline else s["source"]["listings"].items()):
        log(f"Listing: {kind}")
        entries, _ = crawl_listing(fetcher, kind, path, known_urls, full or not prev_acts,
                                   s["source"]["max_pages"], s["source"]["page_param"], log)
        listed.extend(entries)
    from_listing = {}
    for e in listed:
        a = entry_to_act(e, switch)
        from_listing.setdefault(a["key"], a)

    acts = {k: dict(v) for k, v in prev_acts.items()}
    new_keys = [k for k in from_listing if k not in prev_acts]
    for k, a in from_listing.items():
        merged = {**acts.get(k, {}), **a}
        merged.setdefault("first_seen", today)
        merged["last_seen"] = today
        acts[k] = merged
    if (full or not prev_acts) and not offline:
        for k, a in acts.items():
            a["listed"] = k in from_listing

    # ------------------------------------------------------------ 2. checks before downloading pages
    if prev_acts and full:
        ratio = len(from_listing) / max(1, len(prev_acts))
        if ratio < s["checks"]["min_acts_ratio"]:
            raise CheckError(f"Only {len(from_listing)} acts read from the listings, {len(prev_acts)} in the "
                             f"catalogue: the site structure may have changed. Nothing written.")
    if not acts:
        raise CheckError("No act read from the listings: nothing written.")

    # ------------------------------------------------------------ 3. references between acts
    keys = set(acts)
    for k, a in acts.items():
        link_refs(a, keys, switch)
        if k in overrides and "amends" in overrides[k]:
            a["amends"], a["amends_unresolved"] = overrides[k]["amends"], []

    # ------------------------------------------------------------ 4. act pages
    need = set(new_keys) | {k for k, a in acts.items() if "documents" not in a}
    for k in new_keys:
        need.update(acts[k].get("amends", []))             # their consolidated text changes
    if full:
        need = set(acts)
    if offline:
        need = set()
    urls = [acts[k]["url"] for k in sorted(need) if acts[k].get("listed", True)]
    log(f"Act pages to read: {len(urls)}")
    details = fetch_details(fetcher, urls, log) if urls else {}
    for a in acts.values():
        d = details.get(a["url"])
        if d:
            a.update({"page_title": d["page_title"], "gu_number": d["gu_number"], "gu_date": d["gu_date"],
                      "last_updated": d["last_updated"], "documents": d["documents"],
                      "amended_by_label": d["amended_by_label"]})
            if not a.get("title"):
                a["title"] = d["page_title"]

    # amended_by: from the amending acts, and from the consolidated-text label
    for a in acts.values():
        a["amended_by"], a["repeals"] = [], []
    for k, a in acts.items():
        for t in a.get("amends", []):
            if t in acts and k not in acts[t]["amended_by"]:
                acts[t]["amended_by"].append(k)
        for t in a.get("repealed_by", []):
            if t in acts and k not in acts[t]["repeals"]:
                acts[t]["repeals"].append(k)
    for a in acts.values():
        for ref in a.get("amended_by_label") or []:
            year = ref.get("year")
            auth = ref.get("authority") or (("IVASS" if year >= int(switch[:4]) else "ISVAP") if year else None)
            k = act_key("provvedimento", auth, ref["number"]) if auth else None
            if k and k in acts and k not in a["amended_by"]:
                a["amended_by"].append(k)
        a["amended_by"].sort(key=lambda k: (acts[k].get("date") or "", k))

    # ------------------------------------------------------------ 4b. PDF excerpts
    ex_cfg = s.get("excerpts", {})
    ex_stats = None
    if excerpts and ex_cfg.get("enabled", True):
        ex_stats = update_excerpts(acts, fetcher, today, log, offline=offline,
                                   max_downloads=ex_cfg.get("max_downloads_per_run"))

    # ------------------------------------------------------------ 5. topics and explanations
    ordered = sorted(acts.values(), key=lambda a: (a.get("date") or "", a["key"]), reverse=True)
    classify_catalog(ordered, cfg, overrides)
    by_key = {a["key"]: a for a in ordered}
    for a in ordered:
        a["explanation"] = explain(a, by_key)

    # ------------------------------------------------------------ 6. history and outputs
    runs = _read_json(history_dir / "runs.json", [])
    run = {"run_at": now, "mode": "offline" if offline else ("full" if full or not prev_acts else "update"), "new": sorted(new_keys),
           "acts_total": len(ordered), "requests": getattr(fetcher, "requests", None),
           "pipeline_version": s["pipeline_version"], "classification_version": s["classification_version"],
           "excerpts": ex_stats}
    if new_keys or not runs or run["mode"] == "full" or (ex_stats and ex_stats["extracted"]):
        runs.append(run)
    summary = write_outputs(repo, cfg, ordered, runs, run, now)
    summary["excerpts_changed"] = bool(ex_stats and (ex_stats["extracted"] or ex_stats["from_cache"] or ex_stats["errors"]))
    summary["new_keys"] = sorted(new_keys, key=lambda k: (by_key[k].get("date") or "", k), reverse=True)
    return summary
