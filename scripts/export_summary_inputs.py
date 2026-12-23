"""Write summary_inputs.jsonl: the records the Kaggle notebook turns into summaries.

Run it on the PC after an update with --cache (the PDFs are read from data/cache; nothing is
downloaded). One record per act: key, catalogue data, the source text given to the model and
its hash. The file holds text of the acts: keep it private (not versioned; on Kaggle upload it
as a private dataset).

Examples:
    python scripts/export_summary_inputs.py
    python scripts/export_summary_inputs.py --keys dev_keys.txt --out summary_inputs_dev.jsonl
"""
import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from ivass_reg.config import load_config  # noqa: E402
from ivass_reg.fetch import Fetcher  # noqa: E402
from ivass_reg.pdftext import pdf_pages  # noqa: E402
from ivass_reg.summaries import PROMPT_VERSION, act_label, build_source, source_hash  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--keys", help="Text file with one act key per line (default: every act)")
    p.add_argument("--cache", default=str(REPO / "data" / "cache"))
    p.add_argument("--out", default="summary_inputs.jsonl")
    a = p.parse_args(argv)
    acts = json.loads((REPO / "data/processed/catalog.json").read_text(encoding="utf-8"))["acts"]
    titles = {x["key"]: x.get("title") for x in acts}
    if a.keys:
        wanted = [k.strip() for k in Path(a.keys).read_text(encoding="utf-8").splitlines() if k.strip()]
        by_key = {x["key"]: x for x in acts}
        acts = [by_key[k] for k in wanted if k in by_key]
    src = load_config(REPO / "config").settings["source"]
    fetcher = Fetcher(src["base_url"], src["user_agent"], cache_dir=a.cache)
    n_pdf = n_meta = 0
    with open(a.out, "w", encoding="utf-8") as out:
        for act in acts:
            ex = act.get("excerpt") or {}
            pages = None
            if ex.get("status") == "ok" and ex.get("doc_url"):
                try:
                    pages = pdf_pages(fetcher.get_bytes(ex["doc_url"], cache_only=True))
                except FileNotFoundError:
                    pages = None
            source = build_source(act, pages, titles)
            n_pdf += pages is not None
            n_meta += pages is None
            out.write(json.dumps({"key": act["key"], "label": act_label(act), "title": act.get("title"),
                                  "url": act["url"], "doc_url": ex.get("doc_url"), "pdf_sha256": ex.get("sha256"),
                                  "source": source, "source_sha256": source_hash(source),
                                  "prompt_version": PROMPT_VERSION}, ensure_ascii=False) + "\n")
    print(f"{n_pdf + n_meta} records in {a.out} ({n_pdf} with the PDF text, {n_meta} with catalogue data only)")


if __name__ == "__main__":
    main()
