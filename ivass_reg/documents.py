"""PDF of each act -> deterministic excerpts (ivass_reg/excerpts.py), stored in the act as "excerpt".

A PDF is downloaded only when the act has no excerpt yet, when the chosen document changed
(address or size shown on the IVASS page) or when the extractor version changed. Errors on a
single PDF do not stop the run: the act keeps its previous excerpt and is tried again next time.
"""
from __future__ import annotations

import hashlib
import re
import urllib.error

from .excerpts import EXTRACTOR_VERSION, extract
from .fetch import SourceRefused
from .pdftext import available, pdf_pages

MAX_CONSECUTIVE_ERRORS = 3
# documents the IVASS page may label as "text" or "consolidated" that are not the act itself
SECONDARY_RE = re.compile(r"(?i)\bFAQ\b|chiariment|caratteristiche tecniche|documento tecnico|\ballegat|istruzioni|"
                          r"relazione|glossario|tracciat|\bmodell|schema|nota esplicativa|errata corrige|comunicato")


def choose_document(act: dict) -> dict | None:
    """Regulations: the consolidated text if it exists (current scope and articles), else the act.
    Provvedimenti: the act itself (its own articles and reasons), else the consolidated text."""
    pdfs = [d for d in act.get("documents") or []
            if (d.get("format") or "").lower() == "pdf" and str(d.get("url", "")).startswith("https://www.ivass.it/")]
    order = ["consolidated", "document"] if act["kind"] == "regolamento" else ["document", "consolidated"]
    main = [d for d in pdfs if not SECONDARY_RE.search(d.get("label") or "")]
    for group in (main, pdfs):              # the act itself first; a secondary document only if nothing else
        for t in order:
            for d in group:
                if d.get("type") == t:
                    return d
    return None


def _signature(doc: dict) -> str:
    return f"{doc['url']}|{doc.get('size') or ''}"


def needs_update(act: dict, doc: dict | None) -> bool:
    ex = act.get("excerpt") or {}
    if doc is None:
        return ex.get("status") != "no_pdf"
    return (ex.get("signature") != _signature(doc) or ex.get("extractor_version") != EXTRACTOR_VERSION
            or ex.get("status") == "error")


def update_excerpts(acts: dict, fetcher, today: str, log=print, offline: bool = False,
                    max_downloads: int | None = None) -> dict:
    """Fills act["excerpt"] where needed. Returns counters for the log and the report."""
    stats = {"extracted": 0, "from_cache": 0, "errors": 0, "pending": 0, "skipped": None}
    todo = []
    for k in sorted(acts):
        a = acts[k]
        doc = choose_document(a)
        if not needs_update(a, doc):
            continue
        if doc is None:
            a["excerpt"] = {"status": "no_pdf", "extractor_version": EXTRACTOR_VERSION}
            continue
        todo.append((a, doc))
    if not todo:
        return stats
    if not available():
        stats["skipped"] = "pypdfium2 not installed"
        stats["pending"] = len(todo)
        log(f"PDF excerpts skipped for {len(todo)} acts: pypdfium2 is not installed (pip install pypdfium2).")
        return stats
    if not hasattr(fetcher, "get_bytes"):
        stats["skipped"] = "fetcher without get_bytes"
        stats["pending"] = len(todo)
        return stats
    log(f"PDF documents to read: {len(todo)}" + (" (offline: only from the cache)" if offline else ""))
    downloads, consecutive = 0, 0
    for i, (a, doc) in enumerate(todo, 1):
        if not offline and max_downloads is not None and downloads >= max_downloads:
            stats["pending"] += len(todo) - i + 1
            log(f"  stopped after {downloads} downloads (limit); the others at the next run")
            break
        before = getattr(fetcher, "requests", 0)
        try:
            data = fetcher.get_bytes(doc["url"], cache_only=offline)
        except FileNotFoundError:
            stats["pending"] += 1
            continue
        except SourceRefused as exc:
            stats["pending"] += len(todo) - i + 1
            log(f"  the site refuses the requests ({exc}): the other PDFs at the next run")
            break
        except (urllib.error.URLError, OSError, ValueError) as exc:
            stats["errors"] += 1
            consecutive += 1
            prev = a.get("excerpt") or {}
            if prev.get("status") != "ok":          # an older good excerpt is kept; retried next run
                a["excerpt"] = {"status": "error", "error": str(exc)[:200], "checked_at": today,
                                "extractor_version": EXTRACTOR_VERSION}
            log(f"  {a['key']}: download failed ({exc})")
            if consecutive >= MAX_CONSECUTIVE_ERRORS:
                stats["pending"] += len(todo) - i
                log("  too many failures in a row: the other PDFs at the next run")
                break
            continue
        consecutive = 0
        downloaded = getattr(fetcher, "requests", 0) > before
        downloads += downloaded
        stats["extracted" if downloaded else "from_cache"] += 1
        try:
            result = extract(pdf_pages(data))
        except Exception as exc:                     # a damaged or unusual PDF: record it, go on
            result = {"status": "error", "error": f"text extraction: {exc}"[:200],
                      "extractor_version": EXTRACTOR_VERSION}
            stats["errors"] += 1
        a["excerpt"] = {**result, "doc_url": doc["url"], "doc_type": doc.get("type"), "doc_label": doc.get("label"),
                        "signature": _signature(doc), "sha256": hashlib.sha256(data).hexdigest(),
                        "extracted_at": today}
        read = stats["extracted"] + stats["from_cache"]
        if read % 25 == 0:
            log(f"  {read} PDF read ({i}/{len(todo)} checked)")
    return stats


def excerpt_counts(acts) -> dict:
    ex = [a.get("excerpt") or {} for a in acts]
    return {
        "ok": sum(e.get("status") == "ok" for e in ex),
        "no_text": sum(e.get("status") == "no_text" for e in ex),
        "no_pdf": sum(e.get("status") == "no_pdf" for e in ex),
        "error": sum(e.get("status") == "error" for e in ex),
        "missing": sum(not e for e in ex),
        "with_scope": sum("scope" in e for e in ex),
        "with_purpose": sum(bool(e.get("purpose")) for e in ex),
        "with_cap": sum(bool(e.get("cap_articles")) for e in ex),
        "with_articles": sum(bool(e.get("articles")) for e in ex),
    }
