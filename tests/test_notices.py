"""Public consultations and letters to the market: parsers, keys, links to the acts, topics, state, updates.
The pages are in tests/notice_site.py (real data in the markup of the real pages)."""
import json
import shutil
import subprocess
import urllib.error

import pytest

import notice_site as ns
from conftest import NOW, REPO, quiet
from ivass_reg.notices import classify_notices, entry_to_notice, link_notices, parse_notice_listing, parse_notice_page, state
from ivass_reg.pipeline import CheckError, run_pipeline
from ivass_reg.search import ActSearch
from synthetic_site import BASE, FakeFetcher, build_site

LATER = "2026-12-23T07:00:00+00:00"
SWITCH = "2013-01-01"
# invented for the tests: a consultation still open on the day of the runs
OPEN = ("pubbliche-consultazioni/2026/pc_6_2026", "Consultazione n. 6/2026 - Esempio di prova",
        "Schema di provvedimento recante modifiche al Regolamento IVASS n. 38/2018", "31 gennaio 2027", "15 dicembre 2026")


def site(cons=ns.CONS, lett=ns.LETT):
    pages = {k: v for k, v in build_site().items() if "cons" not in k and "/lettere/" not in k}
    return {**pages, **ns.notice_pages(cons, lett)}


def by_key(repo):
    return {a["key"]: a for a in json.loads((repo / "data/processed/catalog.json").read_text(encoding="utf-8"))["acts"]}


@pytest.fixture
def first(temp_repo):
    return temp_repo, run_pipeline(temp_repo, FakeFetcher(site([OPEN, *ns.CONS])), now=NOW, log=quiet)


# ------------------------------------------------------------------ parsers
def test_listing():
    res = parse_notice_listing(ns.listing(ns.CONS, 1, 16), "consultazione", BASE + ns.CONS_LIST)
    assert res["last_page"] == 16 and len(res["entries"]) == len(ns.CONS)
    e = res["entries"][0]
    assert (e["date"], e["deadline"], e["slug"], e["year_path"]) == ("2026-06-25", "2026-08-24", "pc_5_2026", 2026)
    assert e["heading"].startswith("Consultazione n. 5/2026") and e["description"].startswith("Proposta di modifiche")
    assert "Termine" not in e["description"] and res["entries"][-1]["deadline"] is None


def test_page_sections():
    path = f"{ns.SEC}/pubbliche-consultazioni/2026/pc_5_2026/index.html"
    p = parse_notice_page(ns.notice_pages()[path], BASE + path)
    assert [d["type"] for d in p["documents"]] == ["consultation", "consultation", "outcome"]
    assert [d["format"] for d in p["documents"]] == ["pdf", "docx", "pdf"]
    assert [(x["type"], x["path"]) for x in p["linked_pages"]] == [("final", f"{ns.SEC}/normativi-provv/2026/provv-175/index.html")]
    assert p["deadline"] == "2026-08-24" and p["last_updated"] == "2026-10-01" and p["category"].endswith("Consultazioni concluse")


def test_letter_summary_is_copied():
    path = f"{ns.SEC}/lettere/2015/lm-08-03/index.html"
    p = parse_notice_page(ns.notice_pages()[path], BASE + path)
    assert p["last_updated"] == "2026-10-01"        # "Sintesi" is a label after "Ultimo aggiornamento", not a heading
    assert p["summary"] == "L'IVASS chiede informazioni a supporto dei dati sulla capacità di assorbimento delle imposte differite."


@pytest.mark.parametrize("kind, path, heading, day, key, label, authority", [
    ("consultazione", "pubbliche-consultazioni/2026/pc_5_2026", "Consultazione n. 5/2026 - Titolo", "2026-06-25", "PC-5-2026", "Consultazione n. 5/2026", "IVASS"),
    ("consultazione", "esiti-pubb-cons/2024/epc-doc-3-2023", "Consultazione n. 3/2023 -Istruzioni", "2024-07-23", "PC-3-2023", "Consultazione n. 3/2023", "IVASS"),
    ("consultazione", "esiti-pubb-cons/2018/reg7-07-epc", "Esito pubblica consultazione Regolamento ISVAP n.7/2007", "2018-05-10",
     "PC-2018-reg7-07-epc", "Esito consultazione - Regolamento ISVAP n.7/2007", "ISVAP"),
    ("lettera", "lettere/2004/lm-02-27", "Lettera al mercato del 27 febbraio 2004", "2004-02-27", "LM-2004-lm-02-27", "Lettera al mercato del 27/02/2004", "ISVAP"),
])
def test_keys(kind, path, heading, day, key, label, authority):
    year, slug = path.split("/")[1:]
    n = entry_to_notice({"kind": kind, "url": f"{BASE}{ns.SEC}/{path}/index.html", "year_path": int(year), "slug": slug,
                         "heading": heading, "description": "", "date": day}, SWITCH)
    assert (n["key"], n["label"], n["authority"]) == (key, label, authority)


# ------------------------------------------------------------------ links and topics
def test_links(first):
    a = by_key(first[0])
    assert a["PC-5-2026"]["final_acts"] == ["PROVV-IVASS-175"]                  # "Documento finale" of the page
    assert a["PC-2018-reg-38-epc"]["final_acts"] == ["REG-IVASS-38"]            # title "Esito ... Regolamento n. 38/2018"
    assert a["PC-2017-l04-09-epc"]["final_acts"] == ["LM-2017-lm-04-09"]        # a letter, found by its date
    assert a["PC-8-2024"]["final_acts"] == ["LM-2025-lm-11-03-2025"]
    assert "PC-5-2026" in a["PROVV-IVASS-175"]["consultations"] and "PC-2018-reg-38-epc" in a["REG-IVASS-38"]["consultations"]
    assert a["LM-2010-lm-01-02"]["cites"] == ["REG-ISVAP-7"] and "LM-2010-lm-01-02" in a["REG-ISVAP-7"]["letters"]
    assert a["PC-3-2026"]["final_acts"] == [] and a["PC-3-2026"]["outcome"]     # Provv. 172 is not in the test catalogue


def test_letter_documents_are_not_reports_or_consultations(first):
    assert {d["type"] for a in by_key(first[0]).values() if a["kind"] == "lettera" for d in a["documents"]} <= {"document", "annex"}


@pytest.mark.parametrize("title, expected", [
    ("Pianificate modifiche al Regolamento IVASS 36/2011 in tema di investimenti", ["REG-ISVAP-36"]),      # real title: it is the ISVAP one
    ("Modifiche al Regolamento IVASS n. 36/2017", ["REG-IVASS-36"]),
    ("Modifiche al Regolamento IVASS n. 36/2015", [])])
def test_year_of_a_cited_act(title, expected):
    acts = {k: {"key": k, "kind": "regolamento", "url": f"{BASE}/x/{k}/", "year": y} for k, y in (("REG-IVASS-36", 2017), ("REG-ISVAP-36", 2011))}
    n = entry_to_notice({"kind": "lettera", "url": BASE + ns.SEC + "/lettere/2014/lm-01-23/index.html", "year_path": 2014, "slug": "lm-01-23",
                         "heading": "Lettera al mercato del 23 gennaio 2014", "description": title, "date": "2014-01-23"}, SWITCH)
    link_notices({n["key"]: n}, acts, SWITCH)
    assert n["cites"] == expected


def test_two_regulations_with_one_year(cfg):
    n = entry_to_notice({"kind": "consultazione", "url": BASE + ns.SEC + "/pubb-cons/2023/09-pc/index.html", "year_path": 2023, "slug": "09-pc",
                         "heading": "Consultazione n. 9/2023 - Modifica Reg. 40 e 41/2018 IVASS", "description": "", "date": "2023-10-01"}, SWITCH)
    act = lambda k: {"key": k, "kind": "regolamento", "year": 2018, "url": f"{BASE}/x/{k}/", "primary_topic": "insurance_distribution",  # noqa: E731
                     "secondary_topics": [], "classification_score": 1.0, "review_required": False}
    acts = {k: act(k) for k in ("REG-IVASS-40", "REG-IVASS-41")}
    link_notices({n["key"]: n}, acts, SWITCH)
    assert n["about"] == ["REG-IVASS-40", "REG-IVASS-41"]
    classify_notices({n["key"]: n}, acts, cfg)
    assert n["primary_topic"] == "insurance_distribution" and n["classification_method"] == "inherited_linked"


def test_topics(first):
    a = by_key(first[0])
    expected = {"PC-5-2026": "nonlife_covers", "PC-2-2026": "antifraud", "PC-3-2023": "aml", "PC-8-2024": "governance",
                "LM-2025-lm-07-03-2025": "dora", "LM-2025-lm-24-11-2025": "consumer_protection", "LM-2015-lm-08-03": "scr",
                "LM-2026-lm-segnal.stat.vig.-09-03-2026": "reporting", "LM-2017-lm-04-09": "insurance_distribution",
                "LM-2026-lm-25-11-2026-impegni": "ivass_procedures", "LM-2010-lm-01-02": "statutory_accounts"}
    assert {k: a[k]["primary_topic"] for k in expected} == expected


def test_acts_do_not_change(temp_repo, tmp_path):
    """With or without consultations and letters, the acts have the same data and topics."""
    settings = json.loads((temp_repo / "config/settings.json").read_text(encoding="utf-8"))
    other = tmp_path / "without"
    shutil.copytree(temp_repo / "config", other / "config")
    (other / "data/overrides").mkdir(parents=True)
    settings["source"]["notices"] = {}
    (other / "config/settings.json").write_text(json.dumps(settings), encoding="utf-8")
    for repo in (temp_repo, other):
        run_pipeline(repo, FakeFetcher(site()), now=NOW, log=quiet)
    clean = lambda repo: {k: {f: v for f, v in a.items() if f not in ("consultations", "letters")}  # noqa: E731
                          for k, a in by_key(repo).items() if k.startswith(("REG", "PROVV"))}
    assert clean(temp_repo) == clean(other) and len(clean(other)) == len([k for k in by_key(other)])


# ------------------------------------------------------------------ updates
def test_first_build_is_counted_not_listed(first):
    repo, s = first
    assert s["run"]["added"] == {"consultazione": len(ns.CONS) + 1, "lettera": len(ns.LETT)}
    assert not any(k.startswith(("PC-", "LM-")) for k in s["new_keys"])
    assert not s["run"]["short_pages"] and not s["run"]["double_entries"] and not s["run"]["pages_not_found"]


def test_new_letter(first):
    repo, _ = first
    new = ("lettere/2026/lm-20-12-2026", "Lettera al mercato del 20 dicembre 2026", "Segnalazione DORA - prova", "20 dicembre 2026")
    f = FakeFetcher(site([OPEN, *ns.CONS], [new, *ns.LETT]))
    s = run_pipeline(repo, f, now=LATER, log=quiet)
    assert s["new_keys"] == ["LM-2026-lm-20-12-2026"] and s["notices_changed"]
    # four listings (two pages of the one with news), the new letter, the consultation without outcome
    assert f.requests == 7
    assert "LM-2026-lm-20-12-2026" in (repo / "web/assets/data/novita.js").read_text(encoding="utf-8")


def test_outcome_published(first):
    repo, _ = first
    assert by_key(repo)["PC-6-2026"]["outcome"] is False
    pages = site([OPEN, *ns.CONS])
    path = f"{ns.SEC}/{OPEN[0]}/index.html"
    pages[path] = ns.detail(OPEN[0], OPEN[1], OPEN[2], OPEN[4], OPEN[3], sections=[
        ("Documento finale", [(f"{ns.SEC}/normativi-provv/2026/provv-179/index.html", "Provvedimento n. 179", None, None)])])
    s = run_pipeline(repo, FakeFetcher(pages), now=LATER, log=quiet)
    assert s["run"]["outcomes"] == ["PC-6-2026"] and s["new_keys"] == [] and s["notices_changed"]
    assert by_key(repo)["PC-6-2026"]["final_acts"] == ["PROVV-IVASS-179"]
    f = FakeFetcher(pages)
    s = run_pipeline(repo, f, now="2026-12-24T07:00:00+00:00", log=quiet)
    assert f.requests == 4 and s["run"]["outcomes"] == [] and not s["notices_changed"]


def test_moved_page_keeps_its_entry(first):
    """IVASS moves the page of a consultation when it publishes the outcome (pubb-cons -> esiti-pubb-cons)."""
    repo, _ = first
    moved = ("esiti-pubb-cons/2026/epc-6-2026", *OPEN[1:3], None, "20 dicembre 2026")
    s = run_pipeline(repo, FakeFetcher(site([moved, *ns.CONS])), now=LATER, log=quiet)
    a = by_key(repo)["PC-6-2026"]
    assert s["new_keys"] == [] and s["run"]["outcomes"] == ["PC-6-2026"]
    assert "/esiti-pubb-cons/" in a["url"] and a["first_seen"] == "2026-12-22" and a["deadline"] == "2027-01-31"


def test_pages_are_read_again_when_the_parser_changes(first):
    repo, _ = first
    path = repo / "data/processed/catalog.json"
    cat = json.loads(path.read_text(encoding="utf-8"))
    for a in cat["acts"]:
        if a.pop("page_version", None):
            a["summary"] = None
    path.write_text(json.dumps(cat), encoding="utf-8")
    asked = {}

    class Spy(FakeFetcher):
        def get(self, path_or_url, use_cache=True):
            asked[path_or_url] = use_cache
            return super().get(path_or_url, use_cache)
    s = run_pipeline(repo, Spy(site([OPEN, *ns.CONS])), now=LATER, log=quiet)
    pages = {u: c for u, c in asked.items() if any(x in u for x in ("/lm-", "pc_", "epc", "02-pc"))}
    assert len(pages) == len(ns.CONS) + 1 + len(ns.LETT) and s["new_keys"] == []
    assert [u for u, c in pages.items() if not c] == [f"{BASE}{ns.SEC}/{OPEN[0]}/index.html"]       # the open one may have changed
    assert by_key(repo)["LM-2015-lm-08-03"]["summary"]


class Broken(FakeFetcher):
    def __init__(self, pages, broken):
        super().__init__(pages)
        self.broken = broken

    def get(self, path_or_url, use_cache=True):
        if any(b in path_or_url for b in self.broken):
            raise urllib.error.HTTPError(path_or_url, 404, "Not Found", {}, None)
        return super().get(path_or_url, use_cache)


def test_missing_page_does_not_stop_the_first_build(temp_repo):
    s = run_pipeline(temp_repo, Broken(site(), ["lettere/2010/lm-01-02"]), now=NOW, log=quiet)
    assert s["run"]["pages_not_found"] == ["LM-2010-lm-01-02"]
    assert by_key(temp_repo)["LM-2010-lm-01-02"]["title"] == "Regolamento n. 7/2007 - chiarimenti"
    assert "LM-2010-lm-01-02" in (temp_repo / "reports/update_2026-12-22.md").read_text(encoding="utf-8")
    s = run_pipeline(temp_repo, FakeFetcher(site()), now=LATER, log=quiet)          # tried again
    assert not s["run"]["pages_not_found"] and by_key(temp_repo)["LM-2010-lm-01-02"]["documents"]


def test_many_missing_pages_stop_the_run(temp_repo):
    with pytest.raises(CheckError):
        run_pipeline(temp_repo, Broken(site(), ["/lettere/20"]), now=NOW, log=quiet)
    assert not (temp_repo / "data/processed/catalog.json").exists()


def test_same_number_twice(temp_repo):
    double = ("pubb-cons/2026/05-pc", *ns.CONS[0][1:])
    s = run_pipeline(temp_repo, FakeFetcher(site([ns.CONS[0], double, *ns.CONS[1:]])), now=NOW, log=quiet)
    assert len(s["run"]["double_entries"]) == 1 and "pubb-cons/2026/05-pc" in s["run"]["double_entries"][0]


# ------------------------------------------------------------------ state and search
STATES = [({"kind": "consultazione", "deadline": "2027-01-31", "outcome": False}, "2027-01-31", "open"),
          ({"kind": "consultazione", "deadline": "2027-01-31", "outcome": False}, "2027-02-01", "closed"),
          ({"kind": "consultazione", "deadline": "2027-01-31", "outcome": True}, "2027-01-01", "concluded"),
          ({"kind": "consultazione", "deadline": None, "outcome": False}, "2027-01-01", "closed"),
          ({"kind": "lettera"}, "2027-01-01", None), ({"kind": "regolamento"}, "2027-01-01", None)]


def test_state():
    assert [state(n, day) for n, day, _ in STATES] == [s for *_, s in STATES]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_state_equals_browser():
    script = (f"const c = require({json.dumps(str(REPO / 'web/js/consultations.js'))});"
              f"console.log(JSON.stringify({json.dumps([[n, d] for n, d, _ in STATES])}.map(([n, d]) => c.state(n, d))))")
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(res.stdout) == [s for *_, s in STATES]


def test_search(first):
    acts = list(by_key(first[0]).values())
    top = lambda q: acts[ActSearch(acts).search(q)["indices"][0]]["key"]  # noqa: E731
    assert top("consultazione 5/2026") == "PC-5-2026" and top("polizze dormienti") == "LM-2025-lm-24-11-2025"
    assert top("esternalizzazione").startswith(("PC-8", "LM-2025"))
