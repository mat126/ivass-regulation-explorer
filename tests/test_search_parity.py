"""The browser search (web/js/search.js) gives the same tokens and rankings as ivass_reg/search.py."""
import json
import shutil
import subprocess

import pytest

from conftest import NOW, REPO, quiet
from ivass_reg.pipeline import run_pipeline
from ivass_reg.search import ActSearch, tokenize
from ivass_reg import pdftext
from synthetic_site import FakeFetcher, PdfFakeFetcher, build_site

QUERIES = ["governo societario", "frodi", "frode", "RC auto sinistro", "bilanci imprese", "38", "38/2018",
           "provv 179", "reg isvap 5", "regolamenti intermediazione", "contributo di vigilanza", "attività peritale",
           "tasso massimo di interesse", "contratti di puro rischio",
           "consultazione 5/2026", "5/2026", "lettera al mercato DORA", "polizze dormienti", "esternalizzazione", "catastrofali"]


@pytest.fixture
def acts(temp_repo):
    # with pypdfium2 every act also gets the excerpts of a real PDF, so that their text is searched too
    pdf = (REPO / "tests/fixtures/pdf/PROVV-ISVAP-844.pdf").read_bytes()
    f = PdfFakeFetcher(build_site(), pdf) if pdftext.available() else FakeFetcher(build_site())
    run_pipeline(temp_repo, f, now=NOW, log=quiet)
    return json.loads((temp_repo / "data/processed/catalog.json").read_text(encoding="utf-8"))["acts"]


def test_python_search(acts):
    s = ActSearch(acts)
    top = lambda q: acts[s.search(q)["indices"][0]]["key"]  # noqa: E731
    assert top("governo societario") in ("REG-IVASS-38", "PROVV-IVASS-142")
    assert top("frodi") == "REG-IVASS-59" and top("frode") == "REG-IVASS-59"    # stemming
    assert s.search("38/2018")["id_match"] and top("38/2018") == "REG-IVASS-38"
    assert top("provv 179") == "PROVV-IVASS-179"
    assert tokenize("Regolamenti dell'IVASS") == tokenize("regolamento IVASS")


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_python_equals_browser(acts, tmp_path):
    s = ActSearch(acts)
    expected = {q: {"tokens": tokenize(q), "indices": s.search(q)["indices"][:20]} for q in QUERIES}
    (tmp_path / "acts.json").write_text(json.dumps(acts), encoding="utf-8")
    script = f"""
const lib = require({json.dumps(str(REPO / 'web/js/search.js'))});
const acts = require({json.dumps(str(tmp_path / 'acts.json'))});
const s = new lib.ActSearch(acts);
const out = {{}};
for (const q of {json.dumps(QUERIES)}) out[q] = {{tokens: lib.tokenize(q), indices: s.search(q).indices.slice(0, 20)}};
console.log(JSON.stringify(out));
"""
    res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(res.stdout) == expected
