"""Parsers on real IVASS pages saved on 2026-12-22 (tests/fixtures/pages)."""
from pathlib import Path

import pytest

from ivass_reg.acts import parse_heading
from ivass_reg.parse import parse_detail, parse_listing, split_title

PAGES = Path(__file__).parent / "fixtures" / "pages"
B = "https://www.ivass.it/normativa/nazionale/secondaria-ivass"


def page(name):
    return (PAGES / name).read_text(encoding="utf-8")


def test_regulation_list_first_page():
    r = parse_listing(page("reg_list_page1.html"), "regolamento", B + "/regolamenti/index.html")
    assert [e["number"] for e in r["entries"]] == [59, 58, 57, 56, 55, 54, 53, 52, 51, 50]
    assert r["last_page"] == 10
    e = r["entries"][0]
    assert e["heading"] == "Regolamento IVASS n. 59 del 22 settembre 2026" and e["date"] == "2026-09-22"
    assert split_title(e).startswith("Regolamento relativo al modello di relazione in tema di repressione delle frodi")
    assert split_title(e).endswith("n. 27.")
    # the heading of the next act does not leak into the title, nor the pager into the last one
    assert all("Regolamento IVASS n." not in split_title(x)[:25] or x["number"] == 57 for x in r["entries"])
    assert "paginazione" not in split_title(r["entries"][-1])


def test_regulation_list_last_page_isvap():
    r = parse_listing(page("reg_list_page10.html"), "regolamento", B + "/regolamenti/index.html?page=10")
    assert [e["number"] for e in r["entries"]] == [11, 10, 9, 7, 5, 4, 3]
    assert all(parse_heading(e["heading"])["authority"] == "ISVAP" for e in r["entries"])
    assert r["entries"][-1]["date"] == "2006-05-23"


def test_regulation_list_middle_page_ivass_numbers_shared_with_isvap():
    r = parse_listing(page("reg_list_page5.html"), "regolamento", B + "/regolamenti/index.html?page=5")
    heads = {e["number"]: parse_heading(e["heading"]) for e in r["entries"]}
    assert heads[11]["authority"] == "IVASS" and heads[11]["date"].startswith("2015")


def test_provvedimenti_list_irregular_urls():
    r = parse_listing(page("provv_list_page1.html"), "provvedimento", B + "/normativi-provv/index.html")
    nums = [e["number"] for e in r["entries"]]
    assert nums == [179, 177, 176, 175, 172, 171, 169, 168, 166, 164]     # provv.172 and provv_164 included
    assert r["last_page"] == 19
    assert r["entries"][0]["date"] == "2026-12-11"


def test_provvedimenti_old_isvap():
    r = parse_listing(page("provv_list_page18.html"), "provvedimento", B + "/normativi-provv/index.html?page=18")
    e = r["entries"][0]
    assert (e["number"], e["date"]) == (1362, "1999-12-01")
    assert parse_heading(e["heading"])["authority"] == "ISVAP"
    assert r["entries"][-1]["number"] == 719                               # provv-0719


def test_regulation_page_38():
    d = parse_detail(page("reg_detail_2018_n38.html"), B + "/regolamenti/2018/n38/index.html")
    assert d["page_title"] == "Regolamento n. 38 IVASS del 3 luglio 2018"
    assert (d["gu_number"], d["gu_date"], d["last_updated"]) == (168, "2018-07-21", "2024-11-22")
    types = [x["type"] for x in d["documents"]]
    assert types[:3] == ["document", "consolidated", "report"] and types.count("annex") == 4
    cons = d["documents"][1]
    assert cons["label"] == "Regolamento n. 38 IVASS del 3/7/2018 - Testo consolidato" and cons["size"] == "2.6 MB"
    assert [(r["authority"], r["number"], r["year"]) for r in d["amended_by_label"]] == [
        ("IVASS", 97, 2020), ("IVASS", 131, 2023), ("IVASS", 142, 2024)]
    assert all(x["url"].startswith(B + "/regolamenti/2018/n38/") for x in d["documents"])


def test_isvap_page_modified_by_abbreviated_provv():
    d = parse_detail(page("reg_detail_sample3.html"), B + "/regolamenti/2008/n10/index.html")
    assert d["documents"][0]["type"] == "consolidated"            # "Modificato Ex provv. IVASS n. 23"
    assert d["amended_by_label"] == [{"authority": "IVASS", "number": 23, "year": None}]


@pytest.mark.parametrize("name,path", [
    ("provv_detail_sample1.html", "/normativi-provv/2026/provv-179/index.html"),
    ("provv_detail_sample2.html", "/normativi-provv/2026/provv-177/index.html"),
    ("provv_detail_sample3.html", "/normativi-provv/1999/provv-1362/index.html"),
])
def test_provvedimento_pages(name, path):
    d = parse_detail(page(name), B + path)
    assert d["page_title"].startswith("Provvedimento")
    assert len(d["documents"]) == 1 and d["documents"][0]["format"] == "pdf"


def test_footer_documents_never_count():
    # even with a page address that does not match the folder of the documents
    d = parse_detail(page("provv_detail_sample3.html"), B + "/normativi-provv/2026/provv-179/index.html")
    assert all("/footer/" not in x["url"] for x in d["documents"])


def test_authority_from_heading_not_from_description():
    from ivass_reg.pipeline import entry_to_act
    e = {"kind": "provvedimento", "url": B + "/normativi-provv/2017/provv-61/index.html", "year_path": 2017, "number": 61,
         "heading": "Provvedimento n. 61 del 4 luglio 2017", "date": "2017-07-04",
         "text": "Il Provvedimento modifica il Reg. ISVAP n. 24/2008 sulla raccolta dati sui reclami."}
    assert entry_to_act(e, "2013-01-01")["key"] == "PROVV-IVASS-61"
    e["heading"] = "Provvedimento ISVAP n. 2833 del 14 settembre 2010"
    e["number"], e["year_path"] = 2833, 2010
    assert entry_to_act(e, "2013-01-01")["key"] == "PROVV-ISVAP-2833"
