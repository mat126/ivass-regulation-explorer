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
import urllib.error
import re
from datetime import datetime, timezone
from pathlib import Path

from .acts import act_key, authority_for, find_refs, parse_heading, resolve_refs
from .classify import classify_catalog
from .config import load_config
from .crawl import crawl_listing, fetch_details
from .documents import update_excerpts
from .explain import explain
from . import notices as nt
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


def _without_dates(notices: dict) -> str:
    return json.dumps({k: {f: v for f, v in n.items() if f != "last_seen"} for k, n in notices.items()}, sort_keys=True)


def update_notices(prev: dict, acts: dict, fetcher, cfg, full: bool, offline: bool, today: str, log) -> tuple[dict, dict]:
    """Reads the listings and the pages of consultations and letters; links them to the acts.

    A kind with nothing in the catalogue yet is read in full: its entries are counted in "added",
    not listed one by one as new. "outcomes": consultations whose outcome has just been published.
    """
    s = cfg.settings
    src, switch = s["source"], s["authority_switch_date"]
    found, short, doubles, missing = {}, {}, [], []
    for kind, path in ({} if offline else src.get("notices", {})).items():
        log(f"Listing: {kind}")
        whole = full or not any(n["kind"] == kind for n in prev.values())
        entries, few = nt.crawl_notices(fetcher, kind, path, {n["url"] for n in prev.values()}, whole,
                                        src["max_pages"], src["page_param"], log)
        if few:
            short[kind] = few
            log(f"  WARNING {kind}: fewer entries than expected on pages {few} (unknown addresses?)")
        for e in entries:
            n = nt.entry_to_notice(e, switch)
            if found.setdefault(n["key"], n) is not n:
                doubles.append(n["url"])
                log(f"  WARNING {kind}: {n['key']} is in the listing twice, left out {n['url']}")
        before = sum(n["kind"] == kind for n in prev.values())
        now = sum(n["kind"] == kind for n in found.values())
        if whole and now < s["checks"]["min_acts_ratio"] * before:
            raise CheckError(f"Only {now} entries of kind {kind} read from the listing, {before} in the catalogue: "
                             f"the site structure may have changed. Nothing written.")
        if whole and not before and not now:
            raise CheckError(f"No {kind} read from {path}: the site structure may have changed. Nothing written.")

    notices, moved = {k: dict(v) for k, v in prev.items()}, set()
    for k, n in found.items():
        old = notices.get(k, {})
        if old and old["url"] != n["url"]:
            moved.add(k)
        if fold(n["title"]) in fold(old.get("title")):          # the page gave a longer title
            n["title"] = old["title"]
        n["deadline"] = n["deadline"] or old.get("deadline")
        notices[k] = {**old, **n, "first_seen": old.get("first_seen", today), "last_seen": today}
    if full and not offline:
        for k, n in notices.items():
            n["listed"] = k in found
    new = [k for k in found if k not in prev]
    pages = [] if offline else nt.to_read(notices, set(new), moved, full, today)
    log(f"Pages of consultations and letters to read: {len(pages)}")
    for i, k in enumerate(pages, 1):
        # a page that may have changed is never taken from the cache
        try:
            cached = k not in prev or not (full or k in moved or prev[k].get("outcome") is False)
            page = nt.parse_notice_page(fetcher.get(notices[k]["url"], use_cache=cached), notices[k]["url"])
            nt.add_page(notices[k], page)
        except urllib.error.HTTPError as exc:                   # a broken link of the site: the entry stays, with the
            missing.append(k)                                   # data of the listing, and is tried again next time
            log(f"  WARNING {k}: HTTP {exc.code}, page not read")
            if len(missing) > max(5, len(pages) // 10):
                raise CheckError(f"{len(missing)} pages of consultations and letters not found: "
                                 f"the site structure may have changed. Nothing written.") from exc
        if i % 25 == 0 or i == len(pages):
            log(f"  {i}/{len(pages)} pages")
    nt.link_notices(notices, acts, switch)

    kinds_before = {n["kind"] for n in prev.values()}
    added = {}
    for k in new:
        if notices[k]["kind"] not in kinds_before:
            added[notices[k]["kind"]] = added.get(notices[k]["kind"], 0) + 1
    return notices, {"new": [k for k in new if notices[k]["kind"] in kinds_before], "added": added, "short_pages": short,
                     "double_entries": doubles, "pages_not_found": missing,
                     "outcomes": sorted(k for k, n in notices.items() if n.get("outcome") and k in prev and prev[k].get("outcome") is False)}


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
    prev_acts = {a["key"]: a for a in previous["acts"] if a["kind"] not in nt.KINDS}
    prev_notices = {a["key"]: a for a in previous["acts"] if a["kind"] in nt.KINDS}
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

    # ------------------------------------------------------------ 4c. consultations and letters to the market
    notices, nt_run = update_notices(prev_notices, acts, fetcher, cfg, full, offline, today, log)

    # ------------------------------------------------------------ 5. topics and explanations
    ordered = sorted(acts.values(), key=lambda a: (a.get("date") or "", a["key"]), reverse=True)
    classify_catalog(ordered, cfg, overrides)
    by_key = {a["key"]: a for a in ordered}
    for a in ordered:
        a["explanation"] = explain(a, by_key)
    nt.classify_notices(notices, acts, cfg, overrides)
    new_keys += nt_run.pop("new")
    ordered = sorted([*ordered, *notices.values()], key=lambda a: (a.get("date") or "", a["key"]), reverse=True)
    by_key = {a["key"]: a for a in ordered}

    # ------------------------------------------------------------ 6. history and outputs
    runs = _read_json(history_dir / "runs.json", [])
    run = {"run_at": now, "mode": "offline" if offline else ("full" if full or not prev_acts else "update"), "new": sorted(new_keys),
           "acts_total": len(ordered), "requests": getattr(fetcher, "requests", None),
           "pipeline_version": s["pipeline_version"], "classification_version": s["classification_version"],
           "excerpts": ex_stats, **nt_run}
    if (new_keys or not runs or run["mode"] == "full" or (ex_stats and ex_stats["extracted"])
            or nt_run["added"] or nt_run["outcomes"]):
        runs.append(run)
    summary = write_outputs(repo, cfg, ordered, runs, run, now)
    summary["excerpts_changed"] = bool(ex_stats and (ex_stats["extracted"] or ex_stats["from_cache"] or ex_stats["errors"]))
    summary["notices_changed"] = _without_dates(notices) != _without_dates(prev_notices)
    summary["new_keys"] = sorted(new_keys, key=lambda k: (by_key[k].get("date") or "", k), reverse=True)
    return summary
