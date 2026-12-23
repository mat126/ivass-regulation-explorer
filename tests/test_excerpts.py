"""Deterministic excerpts from the PDF text: cleaning, own articles, scope, CAP articles, reasons.

The texts in tests/fixtures/pdftext are the real PDFs of IVASS acts as extracted by pypdfium2
(pages separated by a form feed; long consolidated texts cut after article 4)."""
import json
from pathlib import Path

import pytest

from conftest import NOW, quiet
from ivass_reg import pdftext
from ivass_reg.documents import choose_document, update_excerpts
from ivass_reg.excerpts import EXTRACTOR_VERSION, cap_articles, clean_pages, extract, find_articles, flatten
from ivass_reg.pipeline import run_pipeline
from synthetic_site import PdfFakeFetcher, build_site

FIX = Path(__file__).parent / "fixtures"


def real(key):
    return extract((FIX / "pdftext" / f"{key}.txt").read_text(encoding="utf-8").split("\f"))


# ------------------------------------------------------------------ building blocks
def test_running_headers_page_numbers_and_footnotes_are_removed():
    body = ["Prima pagina del testo.", "Il comma prosegue qui.", "Altra pagina ancora.", "Ultima pagina."]
    pages = [f"Via del Quirinale, 21 - 00187 Roma - www.ivass.it 1 Pag. {i + 1}/4\n100882/26\nPROVV. 2720 del 2 luglio 2009.doc {i + 1}\n"
             f"{b}\nSeconda riga {i}.\nTerza riga {i}.\n{i + 1} Lettera inserita dal Provvedimento IVASS n. 131/2023.\n"
             for i, b in enumerate(body)]
    text = clean_pages(pages)
    assert "Pag." not in text and "100882" not in text and "Lettera inserita" not in text and ".doc" not in text
    assert all(b in text for b in body)


def test_flatten_rejoins_words_and_drops_note_markers():
    assert flatten("Repub-\nblica italiana del Codice8 ; articolo 214-\nbis") == "Repubblica italiana del Codice; articolo 214-bis"
    assert flatten("decreto legislativo 7 settembre 2005, n. 209") == "decreto legislativo 7 settembre 2005, n. 209"


@pytest.mark.parametrize("text, expected", [
    ("1. Il presente Regolamento è adottato ai sensi degli articoli 5, comma 2, 109, commi 1 e 6, 110, comma 2, "
     "183, comma 2 e 191, comma 1, lettere a) e b), del decreto legislativo 7 settembre 2005, n. 209.",
     ["5", "109", "110", "183", "191"]),
    ("1. Il Regolamento è adottato ai sensi degli articoli 5, comma 2, 30-septies, comma 4, 191, comma 1, lett. b), n. 2) "
     "e lett. e), 210, comma 1, del Codice.", ["5", "30-septies", "191", "210"]),
    ("1. Il presente Regolamento è adottato ai sensi dell’art. 30, comma 1, del decreto-legge 24 gennaio 2012 n. 1.", []),
    ("1. È adottato ai sensi degli articoli 3, 5 e 9 del decreto legislativo n. 209/2005, nonché dell'articolo 22 del "
     "decreto legge 18 ottobre 2012, n. 179.", ["3", "5", "9"]),
])
def test_cap_articles(text, expected):
    assert cap_articles(text) == expected


def test_index_and_quoted_articles_are_not_own_articles():
    text = ("INDICE\nArt. 1 (Modifiche al Regolamento n. 36)\nArt. 2 (Pubblicazione)\n"
            "Art. 1\n(Modifiche al Regolamento n. 36)\n1. Dopo l’articolo 10-ter è aggiunto il seguente:\n"
            "Art. 10-quater\n(Indagine sui prezzi)\n1. Con cadenza semestrale le imprese trasmettono i dati.\n"
            "“Art. 3\n(Ambito)\n1. Testo citato.”\nArt. 2\n(Pubblicazione)\n1. Il presente Provvedimento è pubblicato.\n")
    arts = find_articles(text)
    assert [(a["n"], a["title"]) for a in arts] == [("1", "Modifiche al Regolamento n. 36"), ("2", "Pubblicazione")]
    assert "Con cadenza semestrale" in arts[0]["body"]          # the body, not the index entry


# ------------------------------------------------------------------ real acts
def test_regulation_scope_and_cap():
    r = real("REG-IVASS-59")
    assert r["status"] == "ok" and r["scope"]["article"] == "3"
    assert r["scope"]["text"].startswith("1. Il presente Regolamento si applica alle imprese di assicurazione")
    assert not r["scope"]["truncated"]
    assert "cap_articles" not in r                                # adopted under d.l. 1/2012, not the CAP
    assert [a["title"] for a in r["articles"][:4]] == ["Fonti normative", "Definizioni", "Ambito di applicazione",
                                                        "Finalità della relazione"]


def test_consolidated_text_footnotes_and_cap():
    r = real("REG-IVASS-38")
    assert r["scope"]["text"].startswith("1. Le disposizioni del presente Regolamento si applicano: a) alle imprese")
    assert "Lettera inserita" not in r["scope"]["text"] and r["scope"]["truncated"]
    assert r["cap_articles"] == ["5", "30", "30-septies", "190", "191", "213", "214-bis", "215-bis"]
    r7 = real("REG-ISVAP-7")
    assert r7["cap_articles"] == ["5", "90", "98", "102", "190", "191"]
    assert "del Codice;" in r7["scope"]["text"] and "Codice8" not in r7["scope"]["text"]


def test_scope_stops_at_the_next_part():
    r = real("REG-IVASS-24")
    assert "PARTE II" not in r["scope"]["text"]
    assert real("REG-ISVAP-22")["scope"]["text"].endswith("come definite dall’articolo 51-ter del Codice.")


def test_regulation_without_scope_article():
    r = real("REG-ISVAP-3")
    assert "scope" not in r and r["articles"][0]["title"] == "Definizioni"


def test_provvedimento_reasons_and_articles():
    r = real("PROVV-IVASS-175")
    assert r["purpose"][0].startswith("CONSIDERATA l’esigenza di disciplinare termini, contenuti e modalità")
    assert [a["n"] for a in r["articles"]] == ["1", "2", "3"]       # not the quoted articles 10-quater and 10-quinquies
    r = real("PROVV-ISVAP-2720")
    assert len(r["articles"]) == 34 and r["articles"][12]["title"].startswith("Inserimento dell’articolo 28 bis")
    assert [a["n"] for a in real("PROVV-IVASS-97")["articles"]] == ["1", "2", "3", "4", "5", "6", "7"]


def test_old_provvedimento_without_articles_gets_the_operative_part():
    r = real("PROVV-ISVAP-1362")
    assert "articles" not in r and "purpose" not in r
    assert r["operative"]["text"].startswith("Sono designate, ai sensi e per gli effetti di cui all’art. 20")


# ------------------------------------------------------------------ cases found after the first complete run (0.2.1)
def test_paragraph_without_dot_after_heading_is_not_a_footnote():
    r = real("REG-IVASS-5")              # "1 Le disposizioni ..." at the bottom of a page
    assert r["scope"]["text"].startswith("1 Le disposizioni del presente Regolamento, ai sensi dell’articolo 11")
    assert "cap_articles" not in r       # adopted under the d.lgs. 231/2007 (anti-money laundering)


def test_decreto_means_the_cap_when_so_defined():
    assert real("REG-ISVAP-36")["cap_articles"] == ["5", "38", "39", "40", "42", "191"]   # "... del decreto."
    assert real("REG-ISVAP-33")["cap_articles"][:4] == ["5", "37-bis", "59", "59-bis"]     # "37 bis comma 1"


def test_titles_without_parentheses():
    r = real("PROVV-ISVAP-1915")         # "Art. 1" / "Ambito di applicazione"
    assert [a["title"] for a in r["articles"][:3]] == ["Ambito di applicazione", "Definizione di valore di mercato",
                                                       "Modalità delle valutazioni"]
    assert r["scope"]["text"].startswith("1. Le imprese che rientrano nell’ambito di applicazione")
    r = real("PROVV-ISVAP-2460")         # "Articolo 1" / "Modifiche al Provvedimento ..."
    assert [a["n"] for a in r["articles"]] == ["1", "2", "3", "4", "5", "6"]
    assert "operative" not in r


def test_inline_dispositive_marker():
    r = real("PROVV-ISVAP-719")          # "... In virtù dei poteri conferiti ..., DISPONE: Art. 1"
    assert r["purpose"][0].startswith("CONSIDERATO che la normativa in vigore fissa")
    assert r["operative"]["text"].startswith("Art. 1 Le imprese esercenti le assicurazioni sulla vita")


def test_long_and_bracketed_headings():
    assert [a["n"] for a in real("PROVV-IVASS-83")["articles"]] == ["1", "2", "3", "4", "5", "6"]   # 4-line title
    assert [a["n"] for a in real("PROVV-IVASS-56")["articles"]] == ["1", "2", "3", "4", "5"]        # "(Art. 2)"


def test_operative_part_without_the_act_word():
    assert real("PROVV-IVASS-100")["operative"]["text"].startswith("Art.1 Il termine del 1 gennaio 2021")


def test_scope_title_ending_with_ambito():
    from ivass_reg.excerpts import scope_article
    arts = [{"n": "1", "title": "Fonti normative, finalità e ambito di applicazione", "body": ""},
            {"n": "16", "title": "Ambito di applicazione", "body": ""}]
    assert scope_article(arts)["n"] == "1"
    assert scope_article([{"n": "3", "title": "Ambito di applicazione dei criteri di valutazione", "body": ""}]) is None


# ------------------------------------------------------------------ cases from the checked sample (0.2.2)
def test_cut_never_after_a_paragraph_number_or_an_abbreviation():
    from ivass_reg.excerpts import excerpt
    text = "1. Il presente regolamento si applica alle imprese. 2. Si applica anche agli intermediari. 3. " + "x" * 600
    out, cut = excerpt(text, 120)
    assert cut and out.endswith("agli intermediari. …")
    r = real("PROVV-IVASS-42")           # was cut after "n."
    assert "n. 27," in r["scope"]["text"] and not r["scope"]["text"].endswith("n. …")


def test_cap_list_after_another_law_and_after_numero():
    assert real("REG-IVASS-6")["cap_articles"] == ["3", "5", "110", "111", "183"]     # after a decree-law article
    assert real("REG-IVASS-14")["cap_articles"] == ["45-quinquies", "191", "216-ter"]  # "lettera b), numero 2 e 216-ter"


def test_reasons_are_only_considerato_ritenuto():
    assert "purpose" not in real("PROVV-IVASS-146")      # TENUTO CONTO is not a reason clause
    assert real("PROVV-IVASS-117")["purpose"][0].endswith("con provvedimento pubblicato sul proprio sito internet")


def test_footnote_number_on_its_own_line_and_marker_after_a_number():
    text = real("REG-ISVAP-26")["scope"]["text"]
    assert "Lettera inserita" not in text and "n. 142;" in text and "1429" not in text


def test_signature_is_not_part_of_an_article():
    text = real("PROVV-IVASS-146")["scope"]["text"]
    assert text.endswith("già stati determinati i compensi finali.") and "Presidente" not in text


def test_title_with_a_letter_in_brackets_and_note_marker_after_the_suffix():
    arts = {a["n"]: a["title"] for a in real("REG-ISVAP-32")["articles"]}
    assert arts["13"] == "Modifiche all’articolo 2, comma 1, lettera n), del Regolamento ISVAP n. 19 del 14 marzo 2008"
    found = find_articles("Art. 1\n(Oggetto)\n1. Testo.\nArt. 2\n(Documento unico)\n1. Testo dell'articolo.\n"
                          "Art. 2-bis72\n(Informativa periodica)\n1. Testo.\n")
    assert [a["n"] for a in found] == ["1", "2", "2-bis"]


# ------------------------------------------------------------------ after the second sample check (0.2.3)
def test_scope_ends_with_a_full_period():
    from ivass_reg.excerpts import scope_excerpt
    items = "".join(f"{c}) alle imprese di tipo {c} con sede legale nel territorio della Repubblica italiana; " for c in "abcdefghi")
    text = "1. Le disposizioni del presente Regolamento si applicano: " + items + "l) alle ultime controllanti. 2. Altro comma."
    out, cut = scope_excerpt(text)
    assert cut and out.endswith("l) alle ultime controllanti. …")        # not cut at a ";" of the list
    long = "1. Si applica: " + "voce dell'elenco molto lunga; " * 80 + "fine."
    out, cut = scope_excerpt(long)
    assert cut and len(out) <= 1510 and out.endswith("; …")              # first period over 1500 characters


def test_scope_title_with_entry_into_force():
    r = real("PROVV-IVASS-15")             # "Ambito di applicazione ed entrata in vigore"
    assert r["scope"]["article"] == "2"


def test_scanned_pdf_is_reported():
    assert extract(["", " ", ""])["status"] == "no_text"


@pytest.mark.skipif(not pdftext.available(), reason="pypdfium2 not installed")
def test_real_pdf():
    r = extract(pdftext.pdf_pages((FIX / "pdf" / "PROVV-ISVAP-844.pdf").read_bytes()))
    assert r["status"] == "ok" and r["pages"] == 2
    assert r["purpose"][0].startswith("CONSIDERATA l’esigenza di apportare modifiche al Provvedimento ISVAP n. 79")
    assert r["operative"]["text"].startswith("Art. 1 Al provvedimento ISVAP n. 79 del 21 novembre 1995")


# ------------------------------------------------------------------ pipeline
def test_choose_document():
    docs = [{"type": "document", "format": "pdf", "url": "https://www.ivass.it/a.pdf"},
            {"type": "consolidated", "format": "pdf", "url": "https://www.ivass.it/c.pdf"},
            {"type": "consolidated", "format": "xls", "url": "https://www.ivass.it/c.xls"}]
    assert choose_document({"kind": "regolamento", "documents": docs})["url"].endswith("c.pdf")
    assert choose_document({"kind": "provvedimento", "documents": docs})["url"].endswith("a.pdf")
    assert choose_document({"kind": "regolamento", "documents": docs[2:]}) is None
    # labels of the real cases Provv. IVASS 97/2020 and Reg. ISVAP 24/2008: FAQ and technical annexes are skipped
    p97 = [{"type": "consolidated", "format": "pdf", "url": "https://www.ivass.it/p.pdf", "label": "Provvedimento n. 97 del 4/8/2020"},
           {"type": "document", "format": "pdf", "url": "https://www.ivass.it/faq.pdf",
            "label": "FAQ su chiarimenti applicativi concernenti le modifiche introdotte dal Provvedimento IVASS n. 97/2020"}]
    assert choose_document({"kind": "provvedimento", "documents": p97})["url"].endswith("p.pdf")
    r24 = [{"type": "document", "format": "pdf", "url": "https://www.ivass.it/r.pdf", "label": "Regolamento n. 24 ISVAP del 19/05/2008"},
           {"type": "consolidated", "format": "pdf", "url": "https://www.ivass.it/ct.pdf",
            "label": "Regolamento n. 24_ISVAP - Caratteristiche tecniche, come modificate dal Provv. n. 61-2017"}]
    assert choose_document({"kind": "regolamento", "documents": r24})["url"].endswith("r.pdf")


needs_pdf = pytest.mark.skipif(not pdftext.available(), reason="pypdfium2 not installed")


@needs_pdf
def test_pipeline_reads_each_pdf_once(temp_repo):
    pdf = (FIX / "pdf" / "PROVV-ISVAP-844.pdf").read_bytes()
    f = PdfFakeFetcher(build_site(), pdf)
    s = run_pipeline(temp_repo, f, now=NOW, log=quiet)
    n = s["counts"]["acts"]
    assert s["counts"]["excerpts"]["ok"] == n and len(f.pdf_requests) == n
    assert s["run"]["excerpts"]["extracted"] == n
    cat = json.loads((temp_repo / "data/processed/catalog.json").read_text(encoding="utf-8"))
    reg38 = next(a for a in cat["acts"] if a["key"] == "REG-IVASS-38")
    assert reg38["excerpt"]["doc_url"].endswith("consolidato.pdf")          # consolidated text for regulations
    assert reg38["excerpt"]["extractor_version"] == EXTRACTOR_VERSION
    web = (temp_repo / "web/assets/data/catalog_data.js").read_text(encoding="utf-8")
    assert '"purpose":["CONSIDERATA' in web and '"sha256"' not in web     # bookkeeping fields stay out of the app
    # second run: nothing new, no PDF downloaded again
    f2 = PdfFakeFetcher(build_site(), pdf)
    s2 = run_pipeline(temp_repo, f2, now="2026-12-23T07:00:00+00:00", log=quiet)
    assert f2.pdf_requests == [] and not s2["excerpts_changed"]


@needs_pdf
def test_failed_download_is_retried_next_run(temp_repo):
    pdf = (FIX / "pdf" / "PROVV-ISVAP-844.pdf").read_bytes()
    bad = "https://www.ivass.it/normativa/nazionale/secondaria-ivass/normativi-provv/2026/provv-176/provvedimento.pdf"
    run_pipeline(temp_repo, PdfFakeFetcher(build_site(), pdf, fail=[bad]), now=NOW, log=quiet)
    cat = json.loads((temp_repo / "data/processed/catalog.json").read_text(encoding="utf-8"))
    assert next(a for a in cat["acts"] if a["key"] == "PROVV-IVASS-176")["excerpt"]["status"] == "error"
    f2 = PdfFakeFetcher(build_site(), pdf)
    run_pipeline(temp_repo, f2, now="2026-12-23T07:00:00+00:00", log=quiet)
    assert f2.pdf_requests == [bad]


@needs_pdf
def test_offline_uses_only_the_cache():
    acts = {"PROVV-IVASS-1": {"key": "PROVV-IVASS-1", "kind": "provvedimento", "url": "u",
                              "documents": [{"type": "document", "format": "pdf", "url": "https://www.ivass.it/x.pdf"}]}}
    f = PdfFakeFetcher({}, b"")
    stats = update_excerpts(acts, f, "2026-12-22", log=quiet, offline=True)
    assert stats["pending"] == 1 and f.pdf_requests == [] and "excerpt" not in acts["PROVV-IVASS-1"]


def test_pipeline_without_pdf_reading(temp_repo):
    f = PdfFakeFetcher(build_site(), b"")
    run_pipeline(temp_repo, f, now=NOW, log=quiet, excerpts=False)
    assert f.pdf_requests == []
