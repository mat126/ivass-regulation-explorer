"""Walk the IVASS listing pages and download the pages of the acts."""
from __future__ import annotations

from .parse import parse_detail, parse_listing


def listing_page_path(listing_path: str, page: int, param: str = "page") -> str:
    return listing_path if page == 1 else f"{listing_path}?{param}={page}"


def crawl_listing(fetcher, kind: str, listing_path: str, known_urls: set[str], full: bool,
                  max_pages: int = 60, param: str = "page", log=print) -> tuple[list[dict], int]:
    """Entries of a listing, newest first.

    full=False stops after the first page whose entries are all already known (the listings
    are ordered from the newest act); full=True reads every page. Returns (entries, pages read).
    """
    entries, seen, page, last_page = [], set(), 1, 1
    while True:
        path = listing_page_path(listing_path, page, param)
        res = parse_listing(fetcher.get(path, use_cache=False), kind, fetcher.url(path))
        last_page = max(last_page, res["last_page"])
        fresh = [e for e in res["entries"] if e["url"] not in seen]
        seen.update(e["url"] for e in fresh)
        entries.extend(fresh)
        log(f"  {kind}: page {page}/{last_page}, {len(res['entries'])} entries")
        if (not res["entries"] or page >= last_page or page >= max_pages
                or (not full and all(e["url"] in known_urls for e in res["entries"]))):
            break
        page += 1
    return entries, page


def fetch_details(fetcher, urls: list[str], log=print) -> dict[str, dict]:
    out = {}
    for i, url in enumerate(urls, 1):
        out[url] = parse_detail(fetcher.get(url), fetcher.url(url))
        log(f"  page {i}/{len(urls)}: {url.rsplit('/', 3)[-3:]}")
    return out
