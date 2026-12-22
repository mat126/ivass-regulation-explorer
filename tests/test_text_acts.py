from ivass_reg.acts import act_key, find_refs, find_regulation_refs, parse_heading, resolve_refs
from ivass_reg.text import fold, parse_it_date


def test_dates():
    assert parse_it_date("Regolamento n. 38 IVASS del 3 luglio 2018") == "2018-07-03"
    assert parse_it_date("Provvedimento IVASS n. 179 dell'11 dicembre 2026") == "2026-12-11"
    assert parse_it_date("in vigore dal 1° gennaio 2013") == "2013-01-01"
    assert parse_it_date("data: 03/07/2018") == "2018-07-03"
    assert parse_it_date("senza data") is None


def test_fold():
    assert fold("Attività dell’IVASS «peritale»") == "attivita dell ivass peritale"


def test_heading_and_authority():
    assert parse_heading("Regolamento n. 38 IVASS del 3 luglio 2018") == {"number": 38, "date": "2018-07-03", "authority": "IVASS"}
    # no authority in the text: decided by the date (IVASS from 1 January 2013)
    assert parse_heading("n. 5 del 16 ottobre 2006")["authority"] == "ISVAP"
    assert parse_heading("n. 1 del 8 ottobre 2013")["authority"] == "IVASS"
    assert act_key("provvedimento", "ivass", "179") == "PROVV-IVASS-179"


def _r(auth, number, year, role="cited", kind="regolamento"):
    return {"kind": kind, "authority": auth, "number": number, "year": year, "role": role}


def test_regulation_refs():
    f = find_regulation_refs
    assert f("Modifiche al Regolamento IVASS n. 7/2014 concernente i procedimenti") == [_r("IVASS", 7, 2014)]
    # provvedimenti cited in the same title are not regulations (also abbreviated "Provv. IVASS nn.")
    assert f("Modifiche al Regolamento IVASS n. 36 del 28 febbraio 2017, già modificato dai Provvedimenti "
             "n. 135/2023 e n. 150/2024") == [_r("IVASS", 36, 2017)]
    assert f("Modifiche al Regolamento IVASS n. 36/2017, come modificato dai Provv. IVASS nn. 135/2023 e 150/2024") == [
        _r("IVASS", 36, 2017)]
    # lists after a plural, with "n." or "nn."
    refs = f("Modifiche ai Regolamenti IVASS n. 24 del 6 giugno 2016 recante disposizioni in materia di investimenti, "
             "n. 38 del 3 luglio 2018 recante disposizioni sul governo societario e n. 40 del 2 agosto 2018")
    assert [r["number"] for r in refs] == [24, 38, 40]
    assert f("modifiche ai Regolamenti IVASS nn. 40/2018 e 41/2018 in materia di oblio oncologico") == [
        _r("IVASS", 40, 2018), _r("IVASS", 41, 2018)]
    # EU regulations, decrees and laws are ignored
    assert f("Modifiche al Regolamento ISVAP n. 7 del 13 luglio 2007 e al Regolamento (UE) n. 1094/2010") == [_r("ISVAP", 7, 2007)]
    assert f("Attuazione del Regolamento delegato (UE) 2015/35 e del decreto legislativo n. 209") == []
    assert f("ai sensi del D.L. n. 73/2022") == []
    assert f("di cui alla Sez. F, Allegato Reg. (UE) 2024/1855") == []
    # year without authority: ISVAP before 2013; two-digit years
    assert f("Modifiche al Regolamento n. 5 del 16 ottobre 2006") == [_r("ISVAP", 5, 2006)]
    # repeal stated in the title
    assert f("Moduli di vigilanza da allegare al bilancio (abrogato dal Regolamento ISVAP n. 22/08)") == [
        _r("ISVAP", 22, 2008, "repealed_by")]
    assert f("... del decreto legislativo 17 marzo 1995, n. 174. - Modifiche ai provvedimenti ISVAP 19 luglio 1996, "
             "n. 297 (abrogato dal Regolamento ISVAP n. 36/11).") == [_r("ISVAP", 36, 2011, "repealed_by")]


def test_lists_without_n_and_provvedimenti():
    f = find_refs
    assert [r["number"] for r in f("modifiche in materia di finanza sostenibile ai Regolamenti 24/2016, 38/2018, 40/2018 e 45/2020")] == [24, 38, 40, 45]
    assert [r["number"] for r in f("Modifiche ai Regolamenti nn. 15/2008 (gruppo), 18/2008 vigilanza supplementare "
                                   "(margine di gruppo), 7/2007 (bilancio)")] == [15, 18, 7]
    assert f("Modifiche ed integrazioni al Regolamento 4/06 concernente gli obblighi") == [_r("ISVAP", 4, 2006)]
    p = "provvedimento"
    assert f("incentivi e penalizzazioni di cui all'articolo 3 del Provvedimento IVASS del 5 agosto 2014, n. 18", p) == [
        _r("IVASS", 18, 2014, kind=p)]
    assert [r["number"] for r in f("modifiche al Provvedimento IVASS 72/2018 e all'allegato 1 al Provvedimento IVASS 35/2015", p)] == [72, 35]
    # earlier amendments mentioned as context are not cited acts
    assert f("Modifiche al Regolamento IVASS n. 36/2017, come modificato dai Provv. IVASS nn. 135/2023 e 150/2024", p) == []
    assert f("indicatori di anomalia di cui al D.M. 11 maggio 2015, n.108", p) == []


def test_resolve_refs():
    keys = {"REG-IVASS-7", "REG-ISVAP-7", "REG-IVASS-38"}
    assert resolve_refs([{"authority": "IVASS", "number": 38, "year": None}], keys) == (["REG-IVASS-38"], [])
    # number without authority shared by IVASS and ISVAP: left unresolved, not guessed
    found, left = resolve_refs([{"authority": None, "number": 7, "year": None}], keys)
    assert found == [] and left[0]["number"] == 7
    found, left = resolve_refs([{"authority": None, "number": 38, "year": None}], keys)
    assert found == ["REG-IVASS-38"]
