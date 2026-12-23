"""Generated summaries: source text, automatic checks, file handling (no model needed)."""
from pathlib import Path

from ivass_reg.summaries import (PROMPT_VERSION, build_messages, build_source, check_summary, clean_output,
                                 load_summaries, make_item, needs_summary, save_summaries, source_hash)

FIX = Path(__file__).parent / "fixtures" / "pdftext"
ACT_175 = {"key": "PROVV-IVASS-175", "kind": "provvedimento", "authority": "IVASS", "number": 175, "year": 2026,
           "date": "2026-09-29", "amends": ["REG-IVASS-36"],
           "title": "Modifiche e integrazioni al Regolamento IVASS n. 36/2017 ... rischi catastrofali"}


def pages(key):
    return (FIX / f"{key}.txt").read_text(encoding="utf-8").split("\f")


def test_source_has_catalogue_data_preamble_and_articles_without_signature():
    src = build_source(ACT_175, pages("PROVV-IVASS-175"), {"REG-IVASS-36": "Regolamento sulle indagini statistiche"})
    assert src.startswith("Atto: Provvedimento IVASS n. 175/2026 del 2026-09-29")
    assert "Modifica: Regolamento IVASS n. 36 (Regolamento sulle indagini statistiche)" in src
    assert "REG-IVASS-36" not in src                                          # internal keys are not shown to the model
    assert "CONSIDERATA l’esigenza di disciplinare" in src and "Art. 1 (" in src
    assert "firma_" not in src and "PANETTA" not in src
    assert len(src) <= 12010


def test_source_has_no_scope_slot():
    act = {**ACT_175, "key": "REG-IVASS-59", "kind": "regolamento", "number": 59, "amends": []}
    src = build_source(act, pages("REG-IVASS-59"))
    assert "Modifica:" not in src and "dal testo dell'atto):" not in src
    assert "Art. 3 (Ambito di applicazione)" in src                          # the article itself is in the text


def test_source_without_pdf_is_catalogue_data_only():
    src = build_source(ACT_175, None)
    assert "Testo dell'atto" not in src and "Titolo pubblicato da IVASS" in src


def test_long_source_is_cut():
    src = build_source({**ACT_175, "kind": "regolamento", "key": "REG-IVASS-38", "number": 38, "year": 2018,
                        "amends": []}, pages("REG-IVASS-38"))
    assert len(src) <= 12010 and src.endswith("[...]")
    assert "REGOLAMENTO IVASS N. 38 DEL 3 LUGLIO 2018" in src          # the heading is kept


SOURCE = ("Atto: Regolamento IVASS n. 59/2026 del 2026-09-22\nTesto dell'atto:\nArt. 3 (Ambito di applicazione)\n"
          "1. Il presente Regolamento si applica alle imprese di assicurazione con sede legale in Italia autorizzate "
          "all'esercizio del ramo responsabilità civile autoveicoli, entro il 31 maggio di ogni anno.")


def test_a_good_summary_passes():
    s = ("Il Regolamento IVASS n. 59/2026 definisce il modello della relazione annuale sulle frodi nel ramo "
         "responsabilità civile autoveicoli delle imprese di assicurazione con sede legale in Italia.")
    assert check_summary(s, SOURCE) == []


def test_numbers_terms_and_acts_not_in_the_source_are_caught():
    s = ("Il Regolamento IVASS n. 59/2026 si applica alle imprese e agli intermediari, che inviano la relazione "
         "entro il 30 giugno; modifica il Regolamento IVASS n. 41.")
    reasons = check_summary(s, SOURCE)
    assert any(r.startswith("numeri assenti dal testo: 30, 41") for r in reasons)
    assert any("intermediari" in r for r in reasons)
    assert any("atto citato non nel testo" in r for r in reasons)


def test_errors_seen_in_the_development_set_are_caught():
    no_amend = SOURCE
    base = "Il Regolamento IVASS n. 59/2026 disciplina la relazione sulle frodi delle imprese di assicurazione"
    cases = {
        "modifica il Codice": base + ", modificando disposizioni del Codice delle Assicurazioni Private.",
        "sedi secondarie": base + " con sede legale in Italia e delle loro sedi secondarie.",
        "chiave interna": base + ", come REG-IVASS-36 per le imprese con sede legale in Italia.",
        "condizionale": base + "; le imprese dovrebbero inviarla entro il 31 maggio.",
        "frasi": base + ". Si applica in Italia. Riguarda la responsabilità civile.",
        "etichetta": base + ". Ambito di applicazione: imprese di assicurazione.",
    }
    for label, summary in cases.items():
        reasons = " | ".join(check_summary(summary, no_amend))
        assert label.split()[-1] in reasons or label in reasons, (label, reasons)


def test_form_language_and_length_are_checked():
    assert any("formula" in r for r in check_summary("**Riassunto**: " + "parola " * 20 + "fine.", SOURCE))
    assert any("italiano" in r for r in check_summary("This regulation applies to the insurance undertakings and of the "
                                                       "market, which is regulated by the authority in Italy today.", SOURCE))
    assert any("lunghezza" in r for r in check_summary("Disciplina le frodi.", SOURCE))
    assert any("conclusa" in r for r in check_summary("Il Regolamento disciplina la relazione sulle frodi delle imprese "
                                                       "di assicurazione con sede legale in Italia e", SOURCE))


def test_clean_output_and_item():
    assert clean_output('Riassunto: "Il Regolamento  disciplina."') == "Il Regolamento disciplina."
    rec = {"key": "REG-IVASS-59", "source": SOURCE, "source_sha256": source_hash(SOURCE), "pdf_sha256": "x"}
    item = make_item(rec, "Disciplina le frodi.", "test-model")
    assert item["status"] == "rejected" and item["prompt_version"] == PROMPT_VERSION and item["model"] == "test-model"
    assert build_messages(rec)[1]["content"].startswith("Atto: Regolamento IVASS n. 59/2026")


def test_store_roundtrip_and_regeneration_rules(tmp_path):
    rec = {"key": "REG-IVASS-59", "source": SOURCE, "source_sha256": source_hash(SOURCE)}
    store = load_summaries(tmp_path / "missing.json")
    assert needs_summary(rec, store)
    store["items"]["REG-IVASS-59"] = make_item(rec, "x", "m")
    save_summaries(store, tmp_path / "s.json")
    store = load_summaries(tmp_path / "s.json")
    assert not needs_summary(rec, store)
    assert needs_summary({**rec, "source_sha256": "changed"}, store)          # the PDF or the source changed
    store["items"]["REG-IVASS-59"]["prompt_version"] = "0"
    assert needs_summary(rec, store)                                          # a new prompt version