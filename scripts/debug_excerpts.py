"""Save the extracted text of some acts' PDFs, to diagnose the excerpts (development tool).

The PDFs are read from the cache of a previous run (python scripts/update.py --cache data/cache);
nothing is downloaded. For each act it writes <KEY>.txt with the text of every page as pypdfium2
returns it (pages separated by a form feed, before any clean-up), then zips the files.

Examples:
    python scripts/debug_excerpts.py REG-IVASS-5 PROVV-ISVAP-719
    python scripts/debug_excerpts.py --keys debug_keys.txt --out excerpt_debug.zip
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from ivass_reg.config import load_config  # noqa: E402
from ivass_reg.documents import choose_document  # noqa: E402
from ivass_reg.fetch import Fetcher  # noqa: E402
from ivass_reg.pdftext import pdf_pages  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("keys", nargs="*", help="Act keys, e.g. REG-IVASS-38")
    p.add_argument("--keys", dest="keys_file", help="Text file with one key per line")
    p.add_argument("--cache", default=str(REPO / "data" / "cache"))
    p.add_argument("--out", default="excerpt_debug.zip")
    a = p.parse_args(argv)
    keys = list(a.keys)
    if a.keys_file:
        keys += [k.strip() for k in Path(a.keys_file).read_text(encoding="utf-8").splitlines() if k.strip()]
    acts = {x["key"]: x for x in json.loads((REPO / "data/processed/catalog.json").read_text(encoding="utf-8"))["acts"]}
    src = load_config(REPO / "config").settings["source"]
    fetcher = Fetcher(src["base_url"], src["user_agent"], cache_dir=a.cache)
    written = 0
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
        for k in keys:
            act = acts.get(k)
            if not act:
                print(f"{k}: not in the catalogue")
                continue
            url = (act.get("excerpt") or {}).get("doc_url") or (choose_document(act) or {}).get("url")
            if not url:
                print(f"{k}: no PDF")
                continue
            try:
                data = fetcher.get_bytes(url, cache_only=True)
            except FileNotFoundError:
                print(f"{k}: PDF not in the cache ({url})")
                continue
            z.writestr(f"{k}.txt", "\f".join(pdf_pages(data)))
            written += 1
    print(f"{written} texts saved in {a.out}")


if __name__ == "__main__":
    main()
