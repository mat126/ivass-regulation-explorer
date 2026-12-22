import pytest

from ivass_reg.classify import KeywordClassifier, classify_catalog


@pytest.mark.parametrize("title,topic", [
    ("Regolamento concernente la disciplina del certificato di assicurazione e del modulo di denuncia di sinistro", "motor_tpl"),
    ("Regolamento concernente la disciplina dell'attività peritale", "motor_tpl"),
    ("Regolamento relativo al modello di relazione in tema di repressione delle frodi", "antifraud"),
    ("Regolamento in materia di utilizzo di incaricati esterni per l'attività di mistery shopping", "consumer_protection"),
    ("Regolamento recante disposizioni in materia di sistema di governo societario", "governance"),
    ("Regolamento recante disposizioni in materia di investimenti e di attivi a copertura delle riserve tecniche", "investments"),
    ("Regolamento concernente gli schemi per il bilancio delle imprese di assicurazione", "statutory_accounts"),
    ("Regolamento concernente le procedure di accesso all'attività assicurativa e l'albo delle imprese", "market_access"),
    ("Regolamento concernente la disciplina dell'attività di intermediazione assicurativa e riassicurativa", "insurance_distribution"),
    ("Fissazione dell'aliquota per il calcolo degli oneri di gestione da dedursi dai premi", "ivass_procedures"),
    ("Regolamento recante disposizioni in materia di antiriciclaggio", "aml"),
])
def test_titles(cfg, title, topic):
    assert KeywordClassifier(cfg).classify_text(title)["primary_topic"] == topic


def test_no_signal_goes_to_review(cfg):
    r = KeywordClassifier(cfg).classify_text("Regolamento recante disposizioni varie")
    assert r["primary_topic"] == "other" and r["review_required"]


def _act(key, kind, title, amends=()):
    return {"key": key, "kind": kind, "authority": "IVASS", "number": 1, "title": title, "amends": list(amends)}


def test_inheritance_and_strong_national_signal(cfg):
    acts = [
        _act("REG-IVASS-38", "regolamento", "Regolamento recante disposizioni in materia di sistema di governo societario"),
        _act("REG-IVASS-36", "regolamento", "Regolamento concernente le raccolte di dati da trasmettere all'IVASS"),
        _act("PROVV-IVASS-142", "provvedimento", "Modifiche al Regolamento IVASS n. 38 del 3 luglio 2018", ["REG-IVASS-38"]),
        _act("PROVV-IVASS-175", "provvedimento", "Modifiche al Regolamento IVASS n. 36/2017 sui flussi di dati delle polizze "
             "catastrofali", ["REG-IVASS-36"]),
        _act("PROVV-IVASS-90", "provvedimento", "Modifiche al Regolamento IVASS n. 36/2017 in materia di antiriciclaggio",
             ["REG-IVASS-36"]),
    ]
    classify_catalog(acts, cfg)
    by = {a["key"]: a for a in acts}
    assert by["PROVV-IVASS-142"]["primary_topic"] == "governance"
    assert by["PROVV-IVASS-142"]["classification_method"] == "inherited"
    assert by["PROVV-IVASS-142"]["inherited_from"] == ["REG-IVASS-38"]
    # inherited topic first; the act's own topics with enough evidence become secondary
    assert by["PROVV-IVASS-175"]["primary_topic"] == "reporting"
    assert "nonlife_covers" in by["PROVV-IVASS-175"]["secondary_topics"]
    # a strong national topic in the act's own title, absent from the amended regulation, wins
    assert by["PROVV-IVASS-90"]["primary_topic"] == "aml"
    assert "reporting" in by["PROVV-IVASS-90"]["secondary_topics"]


def test_amended_regulation_missing_means_review(cfg):
    acts = [_act("PROVV-IVASS-9", "provvedimento", "Modifiche al Regolamento IVASS n. 99", ["REG-IVASS-99"])]
    classify_catalog(acts, cfg)
    assert acts[0]["review_required"]


def test_override(cfg):
    acts = [_act("REG-IVASS-1", "regolamento", "Regolamento recante disposizioni varie")]
    classify_catalog(acts, cfg, {"REG-IVASS-1": {"primary_topic": "governance", "note": "checked by hand"}})
    assert acts[0]["primary_topic"] == "governance" and acts[0]["classification_method"] == "override"
    assert not acts[0]["review_required"]
