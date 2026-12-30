"""Build or update the catalogue from the IVASS website.

Examples:
    python scripts/update.py              # update: new acts only (a few requests)
    python scripts/update.py --full       # first build or full refresh (about 25 minutes)
    python scripts/update.py --full --cache data/cache   # keep the pages, to repeat without downloading
    python scripts/update.py --offline    # no request: recompute links, topics and outputs (after changing rules)
    python scripts/update.py --no-pdf     # do not read the PDFs (excerpts already stored are kept)

The PDFs are read only for acts without an excerpt or whose document changed: the first time
about 270 PDFs (25-30 minutes), then one or two per update. With --cache the PDFs are kept too.

Exit code 0: done; 2: a critical check failed (nothing written); 3: the site could not be
reached; 4: the site refused the requests (HTTP 429/503 after the retries, or 403).
With GITHUB_OUTPUT set (GitHub Actions) it writes new_acts=<n> and changed=true|false
(true also when PDF excerpts were added or updated).
"""
import argparse
import os
import sys
import urllib.error
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from ivass_reg.config import load_config  # noqa: E402
from ivass_reg.fetch import Fetcher, SourceRefused  # noqa: E402
from ivass_reg.pipeline import CheckError, run_pipeline  # noqa: E402


def write_outputs(values):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in values.items():
                f.write(f"{k}={v}\n")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo-dir", default=str(REPO))
    p.add_argument("--full", action="store_true", help="Read every listing page and every act page")
    p.add_argument("--cache", default=None, help="Folder for a page cache (act pages are read from it if present)")
    p.add_argument("--delay", type=float, default=None, help="Seconds between requests (default: settings.json)")
    p.add_argument("--offline", action="store_true", help="No request: recompute from data/processed/catalog.json")
    p.add_argument("--no-pdf", action="store_true", help="Do not read the PDFs of the acts")
    a = p.parse_args(argv)
    repo = Path(a.repo_dir)
    src = load_config(repo / "config").settings["source"]
    fetcher = Fetcher(src["base_url"], src["user_agent"], a.delay if a.delay is not None else src["delay_seconds"],
                      src["timeout_seconds"], cache_dir=a.cache)
    try:
        s = run_pipeline(repo, fetcher, full=a.full, offline=a.offline, excerpts=not a.no_pdf)
    except CheckError as exc:
        print(f"STOPPED: {exc}", file=sys.stderr)
        return 2
    except SourceRefused as exc:
        print(f"Refused by the site: {exc}", file=sys.stderr)
        return 4
    except (urllib.error.URLError, OSError) as exc:
        print(f"Site not reachable: {exc}", file=sys.stderr)
        return 3
    new = s["new_keys"]
    print(f"Acts in the catalogue: {s['counts']['acts']} (regolamenti {s['counts']['regolamenti']}, "
          f"provvedimenti {s['counts']['provvedimenti']}); new: {len(new)}; requests: {fetcher.requests}")
    print(f"Consultations: {s['counts']['consultazioni']}; letters to the market: {s['counts']['lettere']}"
          + (f"; added for the first time: {s['run']['added']}" if s["run"]["added"] else "")
          + (f"; new outcomes: {', '.join(s['run']['outcomes'])}" if s["run"]["outcomes"] else ""))
    for k in new[:30]:
        print(f"  + {k}")
    ex = s["run"].get("excerpts")
    if ex:
        print(f"PDF excerpts: {ex['extracted']} downloaded, {ex['from_cache']} from the cache, {ex['errors']} errors, "
              f"{ex['pending']} left for the next run" + (f" ({ex['skipped']})" if ex.get("skipped") else ""))
    c = s["counts"].get("excerpts", {})
    if c:
        print(f"Acts with excerpt: {c['ok']}; no text in the PDF: {c['no_text']}; no PDF: {c['no_pdf']}; "
              f"errors: {c['error']}; not yet read: {c['missing']}")
    changed = bool(new) or s["run"]["mode"] == "full" or s.get("excerpts_changed") or s.get("notices_changed")
    write_outputs({"new_acts": len(new), "changed": "true" if changed else "false"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
