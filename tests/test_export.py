import json

from conftest import NOW, quiet
from ivass_reg.pipeline import run_pipeline
from synthetic_site import FakeFetcher, build_site


def test_web_data_is_safe_and_complete(temp_repo):
    run_pipeline(temp_repo, FakeFetcher(build_site()), now=NOW, log=quiet)
    js = (temp_repo / "web/assets/data/catalog_data.js").read_text(encoding="utf-8")
    assert js.startswith("window.IVASS_DATA = ") and "</" not in js
    data = json.loads(js[len("window.IVASS_DATA = "):-2])
    a = data["acts"][0]
    for field in ("key", "kind", "authority", "number", "date", "year", "title", "url", "primary_topic"):
        assert field in a
    assert all(x["url"].startswith("https://www.ivass.it/") for x in data["acts"])
    assert {m["id"] for m in data["meta"]["taxonomy"]} >= {x["primary_topic"] for x in data["acts"]}
    assert data["meta"]["disclaimers"]


def test_excel_export(temp_repo):
    from openpyxl import load_workbook
    run_pipeline(temp_repo, FakeFetcher(build_site()), now=NOW, log=quiet)
    ws = load_workbook(temp_repo / "data/processed/catalog.xlsx").active
    assert ws["A1"].value == "Chiave" and ws["A2"].value
