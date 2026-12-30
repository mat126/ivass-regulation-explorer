import json

import pytest

from conftest import NOW, quiet
from ivass_reg.pipeline import CheckError, run_pipeline
from synthetic_site import PROVVS, REGS, FakeFetcher, build_site


def _catalog(repo):
    return json.loads((repo / "data/processed/catalog.json").read_text(encoding="utf-8"))


def test_first_build(temp_repo):
    f = FakeFetcher(build_site())
    s = run_pipeline(temp_repo, f, now=NOW, log=quiet)
    assert s["counts"]["acts"] == len(REGS) + len(PROVVS)
    assert s["run"]["mode"] == "full"
    by = {a["key"]: a for a in _catalog(temp_repo)["acts"]}
    assert by["PROVV-IVASS-176"]["amends"] == ["REG-IVASS-7"]
    assert by["REG-IVASS-7"]["amended_by"] == ["PROVV-IVASS-176"]
    assert by["REG-IVASS-38"]["amended_by"] == ["PROVV-IVASS-142"]       # label numbers not in the catalogue are skipped
    assert by["PROVV-IVASS-176"]["explanation"]["it"].startswith("Modifica il Regolamento IVASS n. 7/2014")
    # repeal stated in the title, and its reverse link
    assert by["PROVV-ISVAP-1111"]["repealed_by"] == ["REG-ISVAP-7"] and by["PROVV-ISVAP-1111"]["amends"] == []
    assert by["REG-ISVAP-7"]["repeals"] == ["PROVV-ISVAP-1111"]
    assert by["PROVV-ISVAP-1111"]["primary_topic"] == "statutory_accounts"     # not inherited from the repealing act
    assert all("/footer/" not in d["url"] for a in by.values() for d in a.get("documents", []))
    assert (temp_repo / "web/assets/data/catalog_data.js").exists()
    assert (temp_repo / "reports/update_2026-12-22.md").exists()


def test_update_reads_only_what_is_new(temp_repo):
    run_pipeline(temp_repo, FakeFetcher(build_site()), now=NOW, log=quiet)
    provvs = [(180, 2026, "18 dicembre 2026", "Modifiche al Regolamento IVASS n. 38/2018 sul sistema di governo societario")] + PROVVS
    f = FakeFetcher(build_site(provvs=provvs))
    s = run_pipeline(temp_repo, f, now="2026-12-23T07:00:00+00:00", log=quiet)
    assert s["new_keys"] == ["PROVV-IVASS-180"]
    # first page of each of the four listings + new act page + page of the amended regulation
    assert f.requests == 6
    by = {a["key"]: a for a in _catalog(temp_repo)["acts"]}
    assert by["PROVV-IVASS-180"]["primary_topic"] == "governance"
    assert "PROVV-IVASS-180" in by["REG-IVASS-38"]["amended_by"]
    assert by["PROVV-IVASS-180"]["first_seen"] == "2026-12-23"
    assert by["REG-IVASS-59"]["first_seen"] == "2026-12-22"
    runs = json.loads((temp_repo / "data/history/runs.json").read_text())
    assert [r["new"] for r in runs][-1] == ["PROVV-IVASS-180"]


def test_update_without_news_adds_no_run(temp_repo):
    run_pipeline(temp_repo, FakeFetcher(build_site()), now=NOW, log=quiet)
    f = FakeFetcher(build_site())
    s = run_pipeline(temp_repo, f, now="2026-12-23T07:00:00+00:00", log=quiet)
    assert s["new_keys"] == [] and f.requests == 4       # first page of each listing
    assert len(json.loads((temp_repo / "data/history/runs.json").read_text())) == 1


def test_full_refresh_stops_if_listings_shrink(temp_repo):
    run_pipeline(temp_repo, FakeFetcher(build_site()), now=NOW, log=quiet)
    before = (temp_repo / "data/processed/catalog.json").read_text()
    with pytest.raises(CheckError):
        run_pipeline(temp_repo, FakeFetcher(build_site(regs=REGS[:3])), full=True, now=NOW, log=quiet)
    assert (temp_repo / "data/processed/catalog.json").read_text() == before


def test_override_of_amends(temp_repo):
    (temp_repo / "data/overrides/overrides.json").write_text(json.dumps(
        {"PROVV-IVASS-179": {"amends": ["REG-IVASS-7"], "note": "checked on the PDF"}}), encoding="utf-8")
    run_pipeline(temp_repo, FakeFetcher(build_site()), now=NOW, log=quiet)
    by = {a["key"]: a for a in _catalog(temp_repo)["acts"]}
    assert by["PROVV-IVASS-179"]["amends"] == ["REG-IVASS-7"]
    assert "PROVV-IVASS-179" in by["REG-IVASS-7"]["amended_by"]
