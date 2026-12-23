"""Build the Excel sheet for checking the PDF excerpts of a sample of acts by hand.

The sheet shows, for each act, what the web app shows (scope, CAP articles, reasons, operative
part, articles) next to links to the IVASS page and to the PDF used, with yellow cells for the
verdicts (ok / errore / n.a.) and a summary sheet that counts them.

Example:
    python scripts/make_check_sheet.py --keys sample2_keys.txt --out controllo_estratti_campione_2.xlsx
"""
import argparse
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

REPO = Path(__file__).resolve().parent.parent
CELL_MAX = 32000          # Excel limit per cell is 32,767 characters

INSTRUCTIONS = [
    ("Controllo a campione degli estratti dai PDF - IVASS Normativa Explorer", True),
    ("Per ogni riga del foglio 'Controllo' apri il PDF (colonna E) e confronta le colonne G-L con il PDF. "
     "Compila solo le celle gialle (colonne M-Q). Valori ammessi in M-P: ok / errore / n.a. (menu a tendina).", False),
    ("", False),
    ("M Ambito: l'estratto è l'inizio dell'articolo indicato (Oggetto / Ambito di applicazione / Finalità), senza parti di "
     "altri articoli, intestazioni, numeri di pagina, note o firme. Il taglio con '…' alla fine di una frase va bene. "
     "'errore' se manca l'inizio, c'è testo estraneo, è l'articolo sbagliato, o G è vuota ma tra i primi sei articoli "
     "c'è un Oggetto/Ambito/Finalità. 'n.a.' se G è vuota e l'articolo non c'è.", False),
    ("N CAP: i numeri degli articoli del d.lgs. 209/2005 (o 'del Codice' / 'del decreto' se il regolamento lo definisce così) "
     "citati nell'articolo 'Fonti normative', né più né meno; commi e lettere non contano. 'n.a.' se non c'è 'Fonti "
     "normative' o non cita il CAP.", False),
    ("O Motivazione: solo le clausole CONSIDERATO / RITENUTO / RAVVISATO del preambolo (non VISTO, TENUTO CONTO, SENTITO), "
     "le prime quattro, copiate correttamente. 'n.a.' se il preambolo non ne ha.", False),
    ("P Articoli: l'elenco contiene tutti e soli gli articoli dell'atto (non quelli citati da un altro atto) con il titolo "
     "scritto SOPRA L'ARTICOLO NEL TESTO. Non usare l'indice iniziale: a volte IVASS vi riporta titoli diversi. "
     "Se c'è il Dispositivo (colonna J) valuta quello: deve essere l'inizio del testo dopo 'Dispone'/'Adotta', senza "
     "intestazioni. 'n.a.' se L e J sono vuote e l'atto non ha articoli con titolo.", False),
    ("Q Note: se metti 'errore', scrivi in breve cosa non va.", False),
    ("", False),
    ("Esempio di riga compilata: M = ok, N = errore, O = n.a., P = ok, Q = 'manca l'art. 191 citato in Fonti normative'.", False),
    ("Il foglio 'Riepilogo' conta i risultati in automatico.", False),
]
HEAD = ["Chiave", "Tipo", "Data", "Pagina IVASS", "PDF usato", "Pagine", "Ambito (estratto)", "Articoli CAP",
        "Motivazione", "Dispositivo (inizio)", "N. articoli", "Articoli (numero e titolo)",
        "Ambito ok?", "CAP ok?", "Motivazione ok?", "Articoli ok?", "Note"]
WIDTHS = (18, 20, 11, 9, 7, 7, 60, 22, 50, 40, 9, 55, 11, 11, 13, 11, 35)


def clip(text):
    if text and len(text) > CELL_MAX:
        return text[:CELL_MAX] + "\n… (testo troppo lungo per una cella Excel)"
    return text


def build(acts: list[dict], out: Path) -> None:
    f, b = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
    wb = Workbook()
    ins = wb.active
    ins.title = "Istruzioni"
    for i, (text, bold) in enumerate(INSTRUCTIONS, 1):
        c = ins.cell(row=i, column=1, value=text)
        c.font = b if bold else f
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ins.column_dimensions["A"].width = 140

    ws = wb.create_sheet("Controllo")
    ws.append(HEAD)
    for c in ws[1]:
        c.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="006729")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    yellow = PatternFill("solid", fgColor="FFFF00")
    for a in acts:
        e = a.get("excerpt") or {}
        sc = e.get("scope")
        arts = "\n".join(f"Art. {x['n']} - {x['title']}" for x in e.get("articles") or [])
        status = "" if e.get("status") == "ok" else f" [estratto: {e.get('status') or 'assente'}]"
        ws.append([a["key"], f"{a['kind']} {a['authority']}{status}", a.get("date"), "pagina",
                   "PDF" if e.get("doc_url") else None, e.get("pages"),
                   clip(f"art. {sc['article']} ({sc['title']}): {sc['text']}") if sc else None,
                   ", ".join(e.get("cap_articles") or []) or None, clip("\n".join(e.get("purpose") or [])) or None,
                   clip((e.get("operative") or {}).get("text")), len(e.get("articles") or []), clip(arts) or None,
                   None, None, None, None, None])
        r = ws.max_row
        ws.cell(r, 4).hyperlink = a["url"]
        if e.get("doc_url"):
            ws.cell(r, 5).hyperlink = e["doc_url"]
        for col in range(1, 18):
            c = ws.cell(r, col)
            link = col in (4, 5)
            c.font = Font(name="Arial", size=10, color="0563C1" if link else "000000", underline="single" if link else None)
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for col in range(13, 18):
            ws.cell(r, col).fill = yellow
    n = ws.max_row
    dv = DataValidation(type="list", formula1='"ok,errore,n.a."', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"M2:P{n}")
    for col, w in zip("ABCDEFGHIJKLMNOPQ", WIDTHS):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B2"

    sm = wb.create_sheet("Riepilogo")
    sm.append(["Verifica", "ok", "errore", "n.a.", "non compilati", "Quota errori sui valutati"])
    for c in sm[1]:
        c.font = b
    for i, (label, col) in enumerate([("Ambito", "M"), ("CAP", "N"), ("Motivazione", "O"), ("Articoli / dispositivo", "P")], 2):
        rng = f"Controllo!${col}$2:${col}${n}"
        sm.append([label, f'=COUNTIF({rng},"ok")', f'=COUNTIF({rng},"errore")', f'=COUNTIF({rng},"n.a.")',
                   f"={len(acts)}-B{i}-C{i}-D{i}", f'=IF(B{i}+C{i}=0,"-",C{i}/(B{i}+C{i}))'])
        for c in sm[i]:
            c.font = f
        sm.cell(i, 6).number_format = "0.0%"
    sm.column_dimensions["A"].width = 24
    sm.column_dimensions["F"].width = 24
    wb.save(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--keys", required=True, help="Text file with one act key per line")
    p.add_argument("--out", default="controllo_estratti_campione.xlsx")
    a = p.parse_args(argv)
    keys = [k.strip() for k in Path(a.keys).read_text(encoding="utf-8").splitlines() if k.strip()]
    by_key = {x["key"]: x for x in json.loads((REPO / "data/processed/catalog.json").read_text(encoding="utf-8"))["acts"]}
    missing = [k for k in keys if k not in by_key]
    if missing:
        print("Not in the catalogue: " + ", ".join(missing), file=sys.stderr)
    acts = [by_key[k] for k in keys if k in by_key]
    versions = {(x.get("excerpt") or {}).get("extractor_version") for x in acts}
    build(acts, Path(a.out))
    print(f"{len(acts)} acts written to {a.out} (extractor version {', '.join(sorted(v or '-' for v in versions))})")


if __name__ == "__main__":
    main()
