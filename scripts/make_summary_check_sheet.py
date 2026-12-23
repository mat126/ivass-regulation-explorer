"""Build the Excel sheet for checking a sample of generated summaries by hand.

For each act: the summary (as the app would show it), whether it passed the automatic checks,
the link to the PDF, and yellow cells for the verdict (corretto / impreciso / errato).

Example:
    python scripts/make_summary_check_sheet.py --keys summary_test_keys.txt --summaries summaries.json
"""
import argparse
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

REPO = Path(__file__).resolve().parent.parent

INSTRUCTIONS = [
    ("Controllo a campione dei riassunti generati - IVASS Normativa Explorer", True),
    ("Per ogni riga apri il PDF (colonna E), leggi il riassunto (colonna F) e metti un giudizio nella colonna H. "
     "Valuta solo le righe con 'sì' nella colonna G: sono i riassunti che l'app mostrerebbe.", False),
    ("", False),
    ("errato: il riassunto afferma almeno una cosa falsa rispetto al PDF. Esempi: destinatari sbagliati, data o numero "
     "sbagliati, atto modificato scambiato con quello che modifica, contenuti che nell'atto non ci sono.", False),
    ("impreciso: niente di falso, ma manca il punto principale dell'atto, è troppo generico per essere utile o "
     "lascia intendere qualcosa di sbagliato per omissione.", False),
    ("corretto: tutto vero e dice che cosa fa l'atto.", False),
    ("Nel dubbio tra due giudizi scegli il più severo. Se metti 'errato' o 'impreciso', scrivi in breve perché (colonna I).", False),
    ("", False),
    ("Esempio di riga compilata: H = errato, I = 'dice che si applica agli intermediari, ma l'art. 2 parla solo di imprese'.", False),
    ("Il foglio 'Riepilogo' conta i risultati in automatico.", False),
]
HEAD = ["Chiave", "Atto", "Data", "Titolo pubblicato da IVASS", "PDF", "Riassunto", "Mostrato nell'app",
        "Giudizio", "Note", "Controlli automatici"]
WIDTHS = (18, 26, 11, 50, 7, 70, 10, 12, 40, 35)


def build(rows: list[dict], out: Path) -> None:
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
    for r in rows:
        ws.append([r["key"], r["label"], r["date"], r["title"], "PDF" if r["doc_url"] else None, r["summary"],
                   "sì" if r["status"] == "ok" else "no", None, None, "; ".join(r["reasons"]) or "superati"])
        n = ws.max_row
        if r["doc_url"]:
            ws.cell(n, 5).hyperlink = r["doc_url"]
        for col in range(1, 11):
            c = ws.cell(n, col)
            c.font = Font(name="Arial", size=10, color="0563C1" if col == 5 else "000000", underline="single" if col == 5 else None)
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for col in (8, 9):
            ws.cell(n, col).fill = yellow
    last = ws.max_row
    dv = DataValidation(type="list", formula1='"corretto,impreciso,errato"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"H2:H{last}")
    for col, w in zip("ABCDEFGHIJ", WIDTHS):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B2"
    sm = wb.create_sheet("Riepilogo")
    sm.append(["Giudizio", "Numero", "Quota sui valutati"])
    for c in sm[1]:
        c.font = b
    rng = f"Controllo!$H$2:$H${last}"
    for i, label in enumerate(["corretto", "impreciso", "errato"], 2):
        sm.append([label, f'=COUNTIF({rng},"{label}")', f'=IF(SUM($B$2:$B$4)=0,"-",B{i}/SUM($B$2:$B$4))'])
        sm.cell(i, 3).number_format = "0.0%"
    sm.append(["mostrati nell'app", f'=COUNTIF(Controllo!$G$2:$G${last},"sì")', None])
    sm.append(["scartati dai controlli", f'=COUNTIF(Controllo!$G$2:$G${last},"no")', None])
    for row in sm.iter_rows(min_row=2):
        for c in row:
            c.font = f
    sm.column_dimensions["A"].width = 24
    sm.column_dimensions["C"].width = 20
    wb.save(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--keys", required=True, help="Text file with one act key per line")
    p.add_argument("--summaries", default=str(REPO / "data" / "summaries" / "summaries.json"))
    p.add_argument("--out", default="controllo_riassunti.xlsx")
    a = p.parse_args(argv)
    keys = [k.strip() for k in Path(a.keys).read_text(encoding="utf-8").splitlines() if k.strip()]
    acts = {x["key"]: x for x in json.loads((REPO / "data/processed/catalog.json").read_text(encoding="utf-8"))["acts"]}
    items = json.loads(Path(a.summaries).read_text(encoding="utf-8"))["items"]
    rows, missing = [], []
    for k in keys:
        if k not in acts or k not in items:
            missing.append(k)
            continue
        act, it = acts[k], items[k]
        kind = "Regolamento" if act["kind"] == "regolamento" else "Provvedimento"
        rows.append({"key": k, "label": f"{kind} {act['authority']} n. {act['number']}/{act.get('year') or ''}",
                     "date": act.get("date"), "title": act.get("title"),
                     "doc_url": (act.get("excerpt") or {}).get("doc_url"), "summary": it["summary"],
                     "status": it["status"], "reasons": it.get("reasons") or []})
    if missing:
        print("Without act or summary: " + ", ".join(missing), file=sys.stderr)
    build(rows, Path(a.out))
    print(f"{len(rows)} summaries written to {a.out} ({sum(r['status'] == 'ok' for r in rows)} shown by the app)")


if __name__ == "__main__":
    main()
