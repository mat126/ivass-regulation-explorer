"""Parsers on the synthetic pages (generic markup). Real pages are added in tests/fixtures."""
from ivass_reg.parse import amended_by_from_label, doc_type, parse_detail, parse_listing, split_title
from synthetic_site import BASE, REG_LIST, build_site, reg_path


def test_listing():
    pages = build_site()
    res = parse_listing(pages[REG_LIST], "regolamento", BASE + REG_LIST)
    assert res["last_page"] == 2
    e = res["entries"][0]
    assert (e["number"], e["year_path"], e["date"]) == (59, 2026, "2026-09-22")
    assert split_title(e).startswith("Regolamento relativo al modello di relazione")
    # sidebar and pager links are not acts
    assert all("/regolamenti/" in x["url"] for x in res["entries"])


def test_detail():
    pages = build_site()
    path = reg_path("IVASS", 38, 2018)
    d = parse_detail(pages[path], BASE + path)
    assert d["gu_number"] == 168 and d["gu_date"] == "2018-07-21"
    assert d["last_updated"] == "2024-11-22"
    types = [x["type"] for x in d["documents"]]
    assert types == ["document", "consolidated", "report", "annex"]          # the footer PDF is excluded
    assert [r["number"] for r in d["amended_by_label"]] == [97, 131, 142]


def test_doc_type_and_label():
    assert doc_type("Regolamento n. 38 - Testo consolidato", "x.pdf") == "consolidated"
    assert doc_type("Relazione al Regolamento", "x.pdf") == "report"
    assert doc_type("Allegato 4", "x.xlsx") == "annex"
    assert amended_by_from_label("modificato dal Provvedimento IVASS n. 9 del 22 ottobre 2013") == [
        {"authority": "IVASS", "number": 9, "year": 2013}]
