"""Generated summaries of the acts (optional layer, prototype).

The model never sees the IVASS site directly and never decides anything the app relies on
(topics, links, references): it only writes two or three sentences in plain Italian, from a
source text built here from the act's PDF and catalogue data. Every summary then goes through
deterministic checks; a summary that fails one is kept in the file, marked "rejected", and is
not shown.

Flow:
1. On the PC (PDFs in data/cache): scripts/export_summary_inputs.py -> summary_inputs.jsonl
   (one record per act: catalogue data, source text, hashes). Not versioned.
2. On Kaggle (GPU): notebooks/summaries_kaggle.ipynb reads the records, builds the prompts with
   build_messages(), generates, runs check_summary() and writes summaries.json.
3. In the repository: data/summaries/summaries.json. A summary is valid only for the PDF
   (source_sha256) and the prompt version it was made from; when either changes it is made again.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from .excerpts import clean_pages, cut_structure, find_articles, flatten, scope_article, scope_excerpt, split_preamble
from .text import fold

PROMPT_VERSION = "2"
SOURCE_CHARS = 12000          # about 4,000 tokens of Italian text
PREAMBLE_CHARS = 3000
MIN_WORDS, MAX_WORDS = 15, 80

SYSTEM_PROMPT = (
    "Sei un assistente che scrive brevi riassunti di atti normativi dell'IVASS (regolamenti e provvedimenti) "
    "per i colleghi di una compagnia di assicurazione. Regole:\n"
    "1. Scrivi in italiano, in 2 o 3 frasi, al massimo 60 parole, senza elenchi, titoli o grassetti. "
    "Inizia con il nome dell'atto, per esempio 'Il Regolamento IVASS n. 38/2018 disciplina ...'.\n"
    "2. Usa solo le informazioni presenti nel testo fornito. Non aggiungere conoscenze esterne e non usare il condizionale.\n"
    "3. Non inventare date, numeri, scadenze o destinatari: riporta solo quelli scritti nel testo.\n"
    "4. Di' che cosa disciplina l'atto. Per dire a chi si applica usa la riga 'Ambito di applicazione', "
    "con le stesse parole del testo (per esempio 'sedi secondarie in Italia di imprese con sede in uno Stato terzo'); "
    "se quella riga manca, non indicare i destinatari.\n"
    "5. Le righe 'Modifica:' indicano gli atti del catalogo che l'atto modifica; può modificarne altri solo se il titolo "
    "o il testo lo dicono espressamente. Non confondere l'atto che modifica con quello modificato. I regolamenti IVASS e "
    "ISVAP attuano il Codice delle assicurazioni private (d.lgs. 209/2005): non scrivere mai che lo modificano, anche se "
    "l'intestazione cita un decreto che ha modificato il Codice.\n"
    "6. Non dare giudizi, consigli o commenti e non scrivere frasi generiche come 'questo atto è importante'.\n"
    "7. Rispondi solo con il riassunto."
)


# ------------------------------------------------------------------ source text
def act_label(act: dict) -> str:
    kind = "Regolamento" if act["kind"] == "regolamento" else "Provvedimento"
    return f"{kind} {act['authority']} n. {act['number']}" + (f"/{act['year']}" if act.get("year") else "")


def key_label(key: str) -> str:
    """REG-IVASS-38 -> "Regolamento IVASS n. 38" (the keys are internal: the model must not see them)."""
    m = re.match(r"(REG|PROVV)-(IVASS|ISVAP)-(\d+)$", key)
    if not m:
        return key
    return f"{'Regolamento' if m.group(1) == 'REG' else 'Provvedimento'} {m.group(2)} n. {m.group(3)}"


def build_source(act: dict, pages: list[str] | None, titles: dict[str, str] | None = None) -> str:
    """Source text for one act: catalogue data, the scope article, then the preamble and the act's
    own articles (not the index at the start), cut at SOURCE_CHARS. Without a PDF, catalogue data only."""
    titles = titles or {}
    head = [f"Atto: {act_label(act)}" + (f" del {act['date']}" if act.get("date") else ""),
            f"Titolo pubblicato da IVASS: {act.get('title') or '-'}"]
    for k in act.get("amends") or []:
        head.append(f"Modifica: {key_label(k)}" + (f" ({titles[k]})" if titles.get(k) else ""))
    if not pages:
        return "\n".join(head)
    text = clean_pages(pages)
    sc = scope_article(find_articles(text))
    if sc:
        scope_text, _ = scope_excerpt(flatten(cut_structure(sc["body"])))
        head.append(f"Ambito di applicazione (art. {sc['n']}, dal testo dell'atto): {scope_text}")
    body = []
    parts = split_preamble(text)
    if parts:
        pre = parts[0].strip()
        if len(pre) > PREAMBLE_CHARS:       # heading of the act, then the end of the preamble (the reasons)
            pre = pre[:600].rsplit(" ", 1)[0] + " [...]\n" + pre[-(PREAMBLE_CHARS - 600):].split(" ", 1)[-1]
        body.append(pre)
    articles = find_articles(text)
    if articles:            # cut_structure also drops the signature at the end of the last article
        body += [f"Art. {a['n']} ({a['title']})\n{cut_structure(a['body']).strip()}" for a in articles]
    elif parts:
        body.append(cut_structure(parts[1]).strip())
    else:
        body.append(text)
    source = "\n".join(head) + "\n\nTesto dell'atto:\n" + "\n\n".join(body)
    if len(source) > SOURCE_CHARS:
        source = source[:SOURCE_CHARS].rsplit(" ", 1)[0] + " [...]"
    return source


def source_hash(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def build_messages(record: dict) -> list[dict]:
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": record["source"] + "\n\nScrivi il riassunto."}]


# ------------------------------------------------------------------ checks
DOMAIN_TERMS = {
    # stem -> label; a summary may name these only if the source names them too
    "riassicura": "riassicurazione", "intermediar": "intermediari", "sedi secondari": "sedi secondarie",
    "sede secondari": "sedi secondarie", "conglomerat": "conglomerati", "controllant": "controllanti",
    "gruppo": "gruppi", "gruppi": "gruppi", "perit": "periti", "consumator": "consumatori",
    "contraent": "contraenti", "assicurat": "assicurati", "danneggiat": "danneggiati", "banche": "banche",
    "broker": "broker", "agenti": "agenti", "fondi pension": "fondi pensione", "solvibilit": "solvibilità",
    "riserve tecnich": "riserve tecniche", "bilancio consolidat": "bilancio consolidato",
    "antiriciclaggio": "antiriciclaggio", "sanzion": "sanzioni", "reclam": "reclami", "rc auto": "RC auto",
    "responsabilita civile": "responsabilità civile", "vita": "rami vita", "danni": "rami danni",
    "terzi": "Stati terzi", "comunitari": "imprese comunitarie", "liquidazione": "liquidazione",
    "esternalizza": "esternalizzazione", "governo societario": "governo societario",
}
CONDITIONAL_RE = re.compile(r"(?i)\b(?:dovrebbe(?:ro)?|potrebbe(?:ro)?|sembra(?:no)?|sarebbe(?:ro)?|presumibilmente|probabilmente)\b")
INTERNAL_KEY_RE = re.compile(r"\b(?:REG|PROVV)-(?:IVASS|ISVAP)-\d+\b")
AMENDS_CODE_RE = re.compile(r"(?i)\b(?:modific|integr)\w*\b[^.]{0,80}\b(?:Codice|d\.\s?lgs\.?\s*(?:n\.\s*)?209|decreto legislativo[^.]{0,30}209)")
OWN_BRANCHES_RE = re.compile(r"(?i)\b(?:loro|proprie)\s+sedi\s+secondarie\b")
FORBIDDEN_RE = re.compile(r"(?i)\b(?:si consiglia|è importante|e importante|in conclusione|in sintesi|riassunto|"
                          r"questo atto è|il presente riassunto|non è possibile|non posso|secondo me)\b|[*#]|^\s*[-•]")
ENGLISH_RE = re.compile(r"(?i)\b(?:the|and|of|which|this|regulation|insurance|undertakings)\b")


def _numbers(text: str) -> set[str]:
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+", text)}


def check_summary(summary: str, source: str) -> list[str]:
    """Reasons why a summary must not be shown (empty list: it passes)."""
    reasons = []
    s = summary.strip()
    words = re.findall(r"\w+", s)
    if not (MIN_WORDS <= len(words) <= MAX_WORDS):
        reasons.append(f"lunghezza {len(words)} parole")
    if not re.search(r"[.!?]$", s):
        reasons.append("frase non conclusa")
    if FORBIDDEN_RE.search(s):
        reasons.append("formula o formattazione non ammessa")
    if len(ENGLISH_RE.findall(s)) >= 3:
        reasons.append("non in italiano")
    if CONDITIONAL_RE.search(s):
        reasons.append("condizionale o forma dubitativa")
    if INTERNAL_KEY_RE.search(s):
        reasons.append("chiave interna del catalogo")
    if AMENDS_CODE_RE.search(s):
        reasons.append("dice che l'atto modifica il Codice")
    if OWN_BRANCHES_RE.search(s):
        reasons.append("'loro sedi secondarie': nel testo le sedi secondarie sono di imprese di altri Stati")
    sentences = len(re.findall(r"(?<!\bn)(?<!\bart)(?<!\bnn)\.\s+(?=[A-ZÀ-Ý])", s)) + 1
    if sentences > 3:
        reasons.append(f"{sentences} frasi")
    missing = sorted(_numbers(s) - _numbers(source), key=int)
    if missing:
        reasons.append("numeri assenti dal testo: " + ", ".join(missing))
    fs, fsrc = fold(s), fold(source)
    absent = sorted({label for stem, label in DOMAIN_TERMS.items() if stem in fs and stem not in fsrc})
    if absent:
        reasons.append("termini assenti dal testo: " + ", ".join(absent))
    # an act cited as "Regolamento ... n. N" must be in the source with the same number
    for m in re.finditer(r"(?i)(regolamento|provvedimento)\s+(?:ivass\s+|isvap\s+)?n\.\s*(\d+)", s):
        if not re.search(rf"(?i){m.group(1)[:6]}\w*\s+(?:ivass\s+|isvap\s+)?(?:n\.\s*)?{m.group(2)}\b", source):
            reasons.append(f"atto citato non nel testo: {m.group(0)}")
    return reasons


def clean_output(text: str) -> str:
    """The model's answer without a leading label or quotes."""
    t = re.sub(r"^\s*(?:riassunto|sintesi)\s*:\s*", "", text.strip(), flags=re.I)
    t = t.strip().strip('"“”').strip()
    return re.sub(r"\s+", " ", t)


# ------------------------------------------------------------------ file
def load_summaries(path: Path) -> dict:
    if Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return {"prompt_version": PROMPT_VERSION, "items": {}}


def needs_summary(record: dict, store: dict) -> bool:
    it = store.get("items", {}).get(record["key"])
    return not it or it.get("source_sha256") != record["source_sha256"] or it.get("prompt_version") != PROMPT_VERSION


def make_item(record: dict, raw_output: str, model: str) -> dict:
    summary = clean_output(raw_output)
    reasons = check_summary(summary, record["source"])
    return {"summary": summary, "status": "rejected" if reasons else "ok", "reasons": reasons,
            "source_sha256": record["source_sha256"], "pdf_sha256": record.get("pdf_sha256"),
            "prompt_version": PROMPT_VERSION, "model": model,
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def save_summaries(store: dict, path: Path) -> None:
    store["prompt_version"] = PROMPT_VERSION
    store["items"] = dict(sorted(store.get("items", {}).items()))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(store, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")