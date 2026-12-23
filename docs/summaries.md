# Generated summaries (prototype)

An optional layer on top of the deterministic excerpts: two or three sentences in plain Italian
per act, written by an open model. It is a prototype: the summaries are **not shown by the web
app yet**. They will be, labelled as automatic, only if a check by hand on a sample of acts never
used to write the prompt gives an error rate agreed in advance.

## Why a separate layer

The excerpts are copied from the PDFs: at worst they are incomplete. A generated summary can
state something false in good Italian (wrong addressees, an invented date, the amended act taken
for the amending one). So:

- the model writes only the summary: topics, references, CAP articles and links stay deterministic;
- every summary goes through automatic checks and is kept, but not used, if it fails one;
- a summary is valid only for the source text and prompt version it was made from.

## Flow

| Step | Where | What |
|---|---|---|
| 1 | PC, after `update.py --cache data/cache` | `python scripts/export_summary_inputs.py` writes `summary_inputs.jsonl`: per act, catalogue data and the source text (preamble and the act's own articles, at most 12,000 characters, signatures removed) with its SHA-256 |
| 2 | Kaggle, GPU T4 x2 | `notebooks/summaries_kaggle.ipynb`: the inputs as a **private** dataset, the package installed from the private repository with a `GITHUB_TOKEN` secret; first the 20 development acts, then all |
| 3 | Repository | the resulting `summaries.json` goes to `data/summaries/summaries.json` |
| 4 | PC | `python scripts/make_summary_check_sheet.py --keys summary_test_keys.txt --summaries data/summaries/summaries.json` builds the sheet for the check by hand |

`summary_inputs.jsonl` contains text of the acts: it is not versioned and on Kaggle it must stay
in a private dataset.

## Model and prompt

- Default model: `Qwen/Qwen2.5-7B-Instruct` in float16 over two T4 GPUs, greedy decoding
  (same input, same output). Newer open models may exist: check Hugging Face before a full run
  and change `DEFAULT_MODEL` in `ivass_reg/generate.py` or pass `model_id`.
- The prompt (`SYSTEM_PROMPT` in `ivass_reg/summaries.py`) asks for 2-3 sentences, at most 60
  words, only facts written in the source, what the act governs, whom it applies to if the text
  says so, and which act it amends. Changing the prompt means raising `PROMPT_VERSION`: every
  summary is then generated again.

## Automatic checks (`check_summary`)

A summary is rejected when:

- it is shorter than 15 or longer than 80 words, or does not end with a full stop;
- it contains formatting or stock phrases ("in sintesi", "è importante", lists, bold);
- it looks English;
- it contains a number (act number, year, article, date) that is not in the source text;
- it names a subject or matter from a fixed list (intermediari, riassicurazione, sedi secondarie,
  gruppi, consumatori, RC auto, ...) that the source text does not name;
- it cites "Regolamento/Provvedimento n. N" and the source has no act with that number.

These checks catch invented numbers and subjects, not every false statement: the check by hand
measures the rest.

## Evaluation

- **Development set:** 20 acts already used for the extraction rules (`DEV_KEYS` in the notebook).
  The prompt may be changed looking at these.
- **Test set:** 30 acts never looked at, drawn at random and stratified by type and authority
  (`summary_test_keys.txt`). Their summaries are read only for the evaluation.
- Verdicts: *errato* (at least one false statement), *impreciso* (nothing false, but the main
  point is missing or it is too vague), *corretto*.
- The threshold for showing the summaries in the app is set before the evaluation.
