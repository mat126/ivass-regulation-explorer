import json

from conftest import NOW, quiet
from ivass_reg.pipeline import run_pipeline
from synthetic_site import FakeFetcher, build_site


def test_news_written_by_the_pipeline(temp_repo):
    run_pipeline(temp_repo, FakeFetcher(build_site()), now=NOW, log=quiet)
    js = (temp_repo / "web/assets/data/novita.js").read_text(encoding="utf-8")
    head = '(window.NOVITA = window.NOVITA || {})["ivass"] = '
    n = json.loads(js[len(head):].rstrip().rstrip(";"))
    assert js.startswith(head) and n["updated"] == NOW[:10]
    days = [i["date"] for i in n["items"]]
    assert days == sorted(days, reverse=True) and len(days) <= 30
    i = next(x for x in n["items"] if x["anchor"] == "#act/PROVV-IVASS-176")
    assert i["ref"] == "Provv. IVASS n. 176/2026" and i["kind"] == "Provvedimento" and i["url"].startswith("https://www.ivass.it/")
