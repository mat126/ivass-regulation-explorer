"""Pages of consultations and letters, for the tests: data of real pages read on 2026-12-30, placed in the
markup of the real IVASS pages kept in tests/fixtures/pages."""
from __future__ import annotations

import re
from html import escape
from pathlib import Path

PAGES = Path(__file__).parent / "fixtures" / "pages"
SEC = "/normativa/nazionale/secondaria-ivass"
CONS_LIST, LETT_LIST = f"{SEC}/pubbliche-consultazioni/index.html", f"{SEC}/lettere/index.html"

CONS = [  # (path under SEC, heading, description, deadline, date)
    ("pubbliche-consultazioni/2026/pc_5_2026", "Consultazione n. 5/2026 - Modifiche al Regolamento IVASS n. 36 del 28 febbraio 2017",
     "Proposta di modifiche al Regolamento IVASS n. 36/2017 per la rilevazione dei prezzi delle coperture per rischi catastrofali obbligatorie per le aziende e per l'indagine sulle coperture della r.c. sanitaria", "24 agosto 2026", "25 giugno 2026"),
    ("pubbliche-consultazioni/2026/pc_4_2026", "Consultazione n. 4/2026 - Modifiche al Regolamento IVASS N. 55/2024 (c.d. Regolamento RIGA)",
     "Modifiche al Regolamento IVASS in materia di trasmissione digitalizzata delle informazioni anagrafiche ex artt. 190 e 190 bis D.Lgs 209/2005", "10 maggio 2026", "10 aprile 2026"),
    ("pubbliche-consultazioni/2026/pc_3_2026", "Consultazione n. 3/2026 - Modifiche al regolamento ISVAP 7/2007 in materia di schemi di bilancio assicurativo IAS/IFRS",
     "Modifiche al regolamento concernente gli schemi per il bilancio delle imprese di assicurazione e di riassicurazione che sono tenute all'adozione dei principi contabili internazionali", "8 giugno 2026", "9 aprile 2026"),
    ("pubbliche-consultazioni/2026/pc_2_2026", "Consultazione n. 2/2026 - Relazione annuale antifrode",
     "Schema di Regolamento concernente il modello di relazione annuale in tema di repressione delle frodi nel ramo r.c. auto", "22 maggio 2026", "23 marzo 2026"),
    ("pubbliche-consultazioni/2026/pc_1_2026", "Consultazione n. 1/2026 - Valutazione dei titoli non durevoli in bilancio",
     "Schema di Regolamento IVASS concernente l'attuazione delle disposizioni di cui alla legge 30 dicembre 2025, n. 199, relative alla facoltà di valutare i titoli non durevoli in base al valore risultante dall'ultimo bilancio annuale", "5 febbraio 2026", "21 gennaio 2026"),
    ("esiti-pubb-cons/2026/epc-doc-n-9-2024-oblio-oncologico", "Consultazione n. 9/2024 - Oblio oncologico",
     "Provvedimento recante modifiche e integrazioni ai Regolamenti IVASS nn. 40 e 41 del 2 agosto 2018 in materia di diritto all'oblio oncologico", None, "16 gennaio 2026"),
    ("pubb-cons/2025/02-pc", "Consultazione n. 2/2025 - Attestazione sinistralità pregressa, criteri di individuazione e regole classe di merito CU",
     "Regolamento concernente le informazioni aggiuntive dell'attestazione di sinistralità pregressa, i criteri di individuazione e le regole evolutive della classe di merito di conversione universale", "22 settembre 2025", "7 agosto 2025"),
    ("esiti-pubb-cons/2025/epc-doc-n-8-2024-lett_esternalizzazione", "Consultazione n. 8/2024 - Lettera al mercato in materia di esternalizzazione",
     "Lettera al mercato in materia di esternalizzazione", None, "19 marzo 2025"),
    ("esiti-pubb-cons/2024/epc-doc-3-2023", "Consultazione n. 3/2023 -Istruzioni Banca d'Italia, COVIP, IVASS, MEF per controlli rafforzati sulla L. 220/21, c.d. \"antimine\"",
     "Istruzioni di cui all'art. 3, comma 1, della legge n. 220/2021 (c.d. \"legge antimine\")", None, "23 luglio 2024"),
    ("esiti-pubb-cons/2018/reg-38-epc", "Esito pubblica consultazione Regolamento n. 38/2018",
     "Regolamento recante disposizioni in materia di sistema di governo societario", None, "3 luglio 2018"),
    ("esiti-pubb-cons/2018/reg7-07-epc", "Esito pubblica consultazione Regolamento ISVAP n.7/2007",
     "Regolamento concernente gli schemi per il bilancio delle imprese di assicurazione e di riassicurazione che sono tenute all'adozione dei principi contabili internazionali", None, "10 maggio 2018"),
    ("esiti-pubb-cons/2017/l04-09-epc", "Esito pubblica consultazione Lettera al mercato del 4 settembre 2017",
     "Lettera al mercato concernente l'applicazione degli orientamenti preparatori EIOPA sui presìdi in materia di governo e controllo del prodotto", None, "4 settembre 2017"),
    ("esiti-pubb-cons/2006/i02-epc", "Esito pubblica consultazione IAS e Bilancio 2006",
     "IAS: Schemi per la relazione semestrale e modulistica di vigilanza per bilancio consolidato", None, "10 agosto 2006"),
]
LETT = [  # (path, heading, description, date)
    ("lettere/2026/lm-25-11-2026-impegni", "Lettera al mercato del 25 novembre 2026", "Indicazioni sulle modalità di presentazione all'Istituto di impegni ai sensi degli artt. 188-bis e 328-bis del D. Lgs. 209/2005 (CAP)", "25 novembre 2026"),
    ("lettere/2026/lm-01-10-2026-imprese-see", "Lettera al mercato del 1 ottobre 2026", "Contributo di vigilanza anno 2026 a carico delle imprese di assicurazione con sede legale in un altro Stato aderente allo SEE operanti in Italia in regime di stabilimento o in libertà di prestazione di servizi", "1 ottobre 2026"),
    ("lettere/2026/lm-01-10-2026-imprese-vigilate", "Lettera al mercato del 1 ottobre 2026", "Contributo di vigilanza anno 2026 a carico delle imprese vigilate", "1 ottobre 2026"),
    ("lettere/2026/lm-segnal.stat.vig.-09-03-2026", "Lettera al mercato del 9 marzo 2026", "Segnalazioni statistiche e di vigilanza - tempistica e modalità operative per la comunicazione delle informazioni.", "9 marzo 2026"),
    ("lettere/2026/lm-catna-23-01-2026", "Lettera al mercato del 23 gennaio 2026", "Rilevazione sull'andamento dei prezzi delle coperture catastrofali. Aggiornamenti e successive rilevazioni", "23 gennaio 2026"),
    ("lettere/2025/lm-24-11-2025", "Lettera al mercato del 24 novembre 2025", "Polizze Dormienti - Avviso nuove procedure richiesta voucher PDND", "24 novembre 2025"),
    ("lettere/2025/lm-30-05-2025", "Lettera al mercato del 30 maggio 2025", "Rilevazione su \"contenzioso r. c. auto e natanti - Portafoglio diretto italiano\"", "29 maggio 2025"),
    ("lettere/2025/lm-11-03-2025", "Lettera al mercato dell'11 marzo 2025", "Lettera al mercato in materia di esternalizzazione", "11 marzo 2025"),
    ("lettere/2025/lm-07-03-2025", "Lettera al mercato del 7 marzo 2025", "Segnalazione DORA - Registro delle informazioni", "7 marzo 2025"),
    ("lettere/2020/lm-25-09", "Lettera al mercato del 23 settembre 2020", "Comunicazione sulle Gestioni separate - Regolamento ISVAP n. 38/2011 (come modificato dal Provvedimento IVASS n. 68/2018)", "23 settembre 2020"),
    ("lettere/2017/lm-04-09", "Lettera al mercato del 4 settembre 2017", "Orientamenti preparatori EIOPA sui presìdi in materia di governo e controllo del prodotto", "4 settembre 2017"),
    ("lettere/2015/lm-08-03", "Lettera al mercato del 3 agosto 2015", "Solvency II - Calcolo del requisito patrimoniale di solvibilità con la formula standard: aggiustamento per la capacità di assorbimento delle perdite delle imposte differite", "3 agosto 2015"),
    ("lettere/2010/lm-01-02", "Lettera al mercato del 2 gennaio 2010", "Regolamento n. 7/2007 - chiarimenti", "2 gennaio 2010"),
]


def _list_template() -> tuple[str, str]:
    s = (PAGES / "provv_list_page1.html").read_text(encoding="utf-8")
    i = s.index("<li>", s.index('class="page-info"'))
    return s[:i], s[s.index("</ol>", i):]


def listing(entries, page: int, last: int) -> str:
    head, tail = _list_template()
    tail = re.sub(r"\?page=\d+", f"?page={last}", tail)
    rows = "".join(
        f'<li><a href="{SEC}/{path}/index.html"><span class="link-title">{escape(h)}</span></a>\n<span class="link-desc">{escape(d)}</span>\n'
        + (f'<span class="link-end"><span>Termine presentazione contributi:</span> {limit}</span>\n' if limit else "")
        + f'<span class="link-date"><span class="sr-only">data:</span>{day}</span>\n</li>\n' for path, h, d, limit, day in entries)
    return head + rows + tail


def detail(path, heading, desc, day, limit=None, category="Consultazioni concluse", sections=(), summary=None, updated="1 ottobre 2026") -> str:
    """sections: [(heading, [(href, label, "pdf"|None, size)])]"""
    s = (PAGES / "provv_detail_sample1.html").read_text(encoding="utf-8")
    i, j = s.index('<h1 class="inspector-title">'), s.index('<div class="local-nav')
    body = (f'<h1 class="inspector-title">{escape(heading)}</h1>\n<dl>\n<dt>Descrizione</dt>\n<dd>{escape(desc)}</dd>\n<dt>Categoria</dt>\n<dd>\n'
            f"Normativa secondaria emanata da IVASS - {category}</dd>\n<dt>data</dt>\n<dd>{day}</dd>\n"
            + (f"<dt>Termine presentazione contributi</dt>\n<dd>{limit}</dd>\n" if limit else "")
            + f'<div class="ivass-last-modified">\n<h2>Ultimo aggiornamento</h2>\n<p>{updated}</p>\n</div>\n'
            + (f"<dt>Sintesi</dt>\n<dd><p>{escape(summary)}</p></dd>\n" if summary else "") + "</dl>\n")
    for name, links in sections:
        body += f'<h2 class="ivass-collapsible-trigger">{name}</h2>\n<div class="ivass-collapsible"><ol>\n'
        for href, label, ext, size in links:
            info = f'<span class="link-type">{ext}</span>\n<span class="link-size"> {size}\n</span>' if ext else ""
            body += f'<li>\n<a href="{href}\n">\n<span class="link-title">{escape(label)}</span>\n{info}\n</a></li>\n'
        body += "</ol></div>\n"
    return s[:i] + body + s[j:]


def _pages(cons=CONS, lett=LETT) -> dict[str, str]:
    out = {}
    by = {c[0]: c for c in cons}
    sections = {
        "pubbliche-consultazioni/2026/pc_5_2026": [
            ("Documento di consultazione", [(f"{SEC}/pubbliche-consultazioni/2026/pc_5_2026/Documento_di_consultazione_n_5_2026.pdf", "Documento di consultazione n. 5/2026", "pdf", "519.0 KB"),
                                            (f"{SEC}/pubbliche-consultazioni/2026/pc_5_2026/Doc_consultazione_n_05_2026_contributi_e_proposte.docx", "Documento di consultazione n. 5/2026 - Contributi e proposte", "docx", "49.2 KB")]),
            ("Esiti della pubblica consultazione", [(f"{SEC}/pubbliche-consultazioni/2026/pc_5_2026/Esiti_pubblica_consultazione_n_5_2026-Provv_175_2026.pdf", "Esiti pubblica consultazione Provvedimento n. 175 del 29 settembre 2026", "pdf", "61.5 KB")]),
            ("Documento finale", [(f"{SEC}/normativi-provv/2026/provv-175/index.html", "Provvedimento n. 175 del 29 settembre 2026", None, None)])],
        "pubbliche-consultazioni/2026/pc_4_2026": [
            ("Documento di consultazione", [(f"{SEC}/pubbliche-consultazioni/2026/pc_4_2026/Documento_di_consultazione_04_2026.pdf", "Documento di consultazione n. 4/2026", "pdf", "55.6 KB")]),
            ("Esiti della pubblica consultazione", [(f"{SEC}/pubbliche-consultazioni/2026/pc_4_2026/Esiti_documento_consultazione_REG._RIGA.pdf", "Esito pubblica consultazione Provvedimento IVASS n. 171 del 29 luglio 2026", "pdf", "73.2 KB")]),
            ("Documento finale", [(f"{SEC}/normativi-provv/2026/provv-171/index.html", "Provvedimento IVASS n. 171 del 29 luglio 2026", None, None)])],
        "pubbliche-consultazioni/2026/pc_3_2026": [
            ("Documento di consultazione", [(f"{SEC}/pubbliche-consultazioni/2026/pc_3_2026/Documento_di_consultazione_3_2026.pdf", "Documento di consultazione n. 3/2026", "pdf", "492.4 KB")]),
            ("Allegati", [(f"{SEC}/pubbliche-consultazioni/2026/pc_3_2026/Allegato_D_Doc.Cons._3_2026-Giudizio_revisore.pdf", "Allegato D - Giudizio revisore", "pdf", "129.4 KB")]),
            ("Esiti della pubblica consultazione", [(f"{SEC}/pubbliche-consultazioni/2026/pc_3_2026/Esiti_Consultazione_Provv._172_2026.pdf", "Esito pubblica consultazione Provvedimento IVASS n. 172 del 02/09/2026", "pdf", "147.1 KB")]),
            ("Documento finale", [(f"{SEC}/normativi-provv/2026/provv.172/index.html", "Provvedimento IVASS n. 172 del 2 settembre 2026", None, None)])],
        "pubbliche-consultazioni/2026/pc_1_2026": [
            ("Documento di consultazione", [(f"{SEC}/pubbliche-consultazioni/2026/pc_1_2026/Documento_di_consultazione_n_1_2026.pdf", "Documento di consultazione n. 1/2026", "pdf", "206.9 KB")]),
            ("Documento finale", [(f"{SEC}/regolamenti/2026/n57/index.html", "Regolamento IVASS n. 57 del 9 febbraio 2026", None, None)])],
        "pubb-cons/2025/02-pc": [
            ("Documento di consultazione", [(f"{SEC}/pubb-cons/2025/02-pc/Doc_pubblica_consultazione_2_2025.pdf", "Documento di consultazione n. 2/2025", "pdf", "412.4 KB")]),
            ("Esiti della pubblica consultazione", [(f"{SEC}/pubb-cons/2025/02-pc/Esiti_pubblica_consultazione_Doc_2_2025_Reg_n_58_del_10_02_2026.pdf", "Esiti pubblica cosultazione Documento n. 2/2025", "pdf", "358.7 KB")]),
            ("Documento finale", [(f"{SEC}/regolamenti/2026/n58/index.html", "Regolamento IVASS n. 58 del 10 febbraio 2026", None, None)])],
        "esiti-pubb-cons/2024/epc-doc-cons-5-2024": [
            ("Documento di consultazione", [(f"{SEC}/pubb-cons/2024/05-pc/Documento_Pubblica_Consultazione_5_2024.pdf", "Documento di consultazione n. 5/2024", "pdf", "355.3 KB")]),
            ("Esiti della pubblica consultazione", [(f"{SEC}/esiti-pubb-cons/2024/epc-doc-cons-5-2024/esiti_pubblica_consultazione_doc_5_2024.pdf", "Esito pubblica consultazione Provvedimento IVASS n. 156/2024", "pdf", "885.9 KB")]),
            ("Documento finale", [(f"{SEC}/normativi-provv/2024/provv-156/index.html", "Provvedimento n. 156 del 18 dicembre 2024", None, None)])],
        "pubbliche-consultazioni/2026/pc_2_2026": [("Documento finale", [(f"{SEC}/regolamenti/2026/n59/index.html", "Regolamento IVASS n. 59 del 22 settembre 2026", None, None)])],
        "esiti-pubb-cons/2026/epc-doc-n-9-2024-oblio-oncologico": [
            ("Documento di consultazione", [(f"{SEC}/pubb-cons/2024/09-pc/Documento_di_consultazione_9_2024.pdf", "Documento di consultazione n. 9/2024", "pdf", "1.0 MB")]),
            ("Allegati al documento di consultazione", [(f"{SEC}/pubb-cons/2024/09-pc/All.6_DIP_aggiuntivo_per_i_prodotti_assicurativi_danni.pdf", "Allegato 6 - DIP aggiuntivo per i prodotti assicurativi danni", "pdf", "916.4 KB")]),
            ("Documento finale", [(f"{SEC}/normativi-provv/2026/provv-169/index.html", "Provvedimento n. 169 del 15 gennaio 2026", None, None)])],
        "esiti-pubb-cons/2025/epc-doc-n-8-2024-lett_esternalizzazione": [("Documento finale", [(f"{SEC}/lettere/2025/lm-11-03-2025/index.html", "Lettera al mercato dell'11 marzo 2025", None, None)])],
        "esiti-pubb-cons/2018/reg-38-epc": [("Documenti", [
            (f"{SEC}/esiti-pubb-cons/2018/reg-38-epc/Esiti_Reg_38_2018_TabellaA.pdf", "Esiti pubblica consultazione Regolamento n. 38 del 3/7/2017 - Tabella A", "pdf", "1.6 MB"),
            (f"{SEC}/lettere/2018/lm-05-07/Lettera_mercato_5_7_18.pdf", "Lettera al mercato del 5/7/2018", "pdf", "389.3 KB")])],
        "esiti-pubb-cons/2024/epc-doc-3-2023": [("Esiti della pubblica consultazione", [(f"{SEC}/esiti-pubb-cons/2024/epc-doc-3-2023/Esiti.pdf", "Esiti", "pdf", "1 MB")])],
    }
    for path, h, d, limit, day in by.values():
        out[f"{SEC}/{path}/index.html"] = detail(path, h, d, day, limit, sections=sections.get(path, [("Documento di consultazione", [(f"{SEC}/{path}/doc.pdf", "Documento di consultazione", "pdf", "1 MB")])]))
    for path, h, d, day in lett:
        summary = "L'IVASS chiede informazioni a supporto dei dati sulla capacità di assorbimento delle imposte differite." if "2015" in path else None
        out[f"{SEC}/{path}/index.html"] = detail(path, h, d, day, category="Lettere al mercato dispositive", summary=summary,
                                                 sections=[("Documenti", [(f"{SEC}/{path}/lettera.PDF", h, "PDF", "350.6 KB")])])
    return out


def notice_pages(cons=CONS, lett=LETT, per_page=5) -> dict[str, str]:
    out = _pages(cons, lett)
    for base, rows in ((CONS_LIST, cons), (LETT_LIST, [(p, h, d, None, day) for p, h, d, day in lett])):
        last = max(1, -(-len(rows) // per_page))
        for p in range(1, last + 1):
            out[base if p == 1 else f"{base}?page={p}"] = listing(rows[(p - 1) * per_page: p * per_page], p, last)
    return out
