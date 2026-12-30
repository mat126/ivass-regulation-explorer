"""`novita.js`: latest acts in the format shared by the tools of the folder (docs/news_format.md)."""
from __future__ import annotations

import json
from pathlib import Path

SOURCE, LABEL, MAX_ITEMS = "ivass", "IVASS", 30
KIND = {"regolamento": ("Regolamento", "Reg."), "provvedimento": ("Provvedimento", "Provv.")}

NOTICE = {"consultazione": "Consultazione", "lettera": "Lettera al mercato"}


def news(data: dict) -> dict:
    """Latest regulations, measures, consultations and letters, by the date IVASS gives them."""
    items = []
    for a in data["acts"]:
        if not a.get("date"):
            continue
        if a.get("label"):                                     # consultations and letters to the market
            d = a.get("deadline")
            items.append({"date": a["date"], "type": "new", "kind": NOTICE[a["kind"]], "ref": a["label"], "title": a["title"],
                          **({"about": f"commenti entro il {d[8:]}/{d[5:7]}/{d[:4]}"} if d else {}),
                          "topic": a.get("primary_topic"), "anchor": "#act/" + a["key"], "url": a["url"]})
            continue
        name, short = KIND.get(a["kind"], (a["kind"], a["kind"]))
        items.append({"date": a["date"], "type": "new", "kind": name, "ref": f"{short} {a['authority']} n. {a['number']}/{a['year']}",
                      "title": a.get("title") or "", "topic": a.get("primary_topic"), "anchor": "#act/" + a["key"], "url": a["url"]})
    items.sort(key=lambda i: (i["date"], i["anchor"]), reverse=True)
    return {"source": SOURCE, "label": LABEL, "version": 1, "updated": data["meta"]["generated_at"][:10], "items": items[:MAX_ITEMS]}


def write_news(data_file) -> Path:
    """Reads the web data file just written and writes `novita.js` next to it."""
    data_file = Path(data_file)
    text = data_file.read_text(encoding="utf-8")
    data = json.loads(text[text.index("{"):].rstrip().rstrip(";"))
    # classic script, so that it also loads from file://; "</" escaped so that no text can close the tag
    body = json.dumps(news(data), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = data_file.with_name("novita.js")
    out.write_text(f'(window.NOVITA = window.NOVITA || {{}})["{SOURCE}"] = {body};\n', encoding="utf-8")
    return out
