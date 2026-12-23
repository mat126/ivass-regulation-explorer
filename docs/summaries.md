# Generated summaries (prototype, stopped)

An optional layer on top of the deterministic excerpts: a few sentences in plain Italian per act,
written by an open model. **Status (23 December 2026): stopped after three prompt versions on the
development set; the web app shows only the deterministic content.** The code stays in the
repository as a documented experiment and is not used by the pipeline.

## Outcome

| Prompt | Development acts (20) | Main problem |
|---|---|---|
| 1 | all pass the automatic checks; about 5 contain a false statement | 4 regulations "modify the Codice" (heading misread), "le loro sedi secondarie", nonsense on addressees |
| 2 | 12 shown, 8 rejected | an "Ambito di applicazione:" slot filled by copying the example in the prompt; addressees paraphrased wrongly |
| 3 | 16 shown, 4 rejected | invented amendments taken from the VISTO clauses of the preamble (laws, an EU delegated regulation); "modifies the Codice" again |

Each rule removed one error and another appeared; among the summaries that passed the checks,
3-4 false statements out of 16 remained, far from the target of no errors in 30 test acts.

Why stop rather than try a larger model:

- the errors come from the task (deciding what an act amends, whom it applies to) as much as from
  the size of the model (Qwen2.5-7B-Instruct);
- what a summary could still add safely, one sentence on the object of the act, is close to the
  IVASS title, while the card already shows the title, the scope copied from the PDF, the list of
  articles and the amended acts, all deterministic and checked by hand;
- a generated summary adds readability, not accuracy: the residual errors of the tool were in the
  cuts of the excerpts, and those are fixed.

The 30 test acts (`summary_test_keys.txt`) were never read, so they remain usable as a test set
if the layer is resumed with a different model or task.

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
- The prompt (`SYSTEM_PROMPT` in `ivass_reg/summaries.py`, version 3) asks for one or two
  sentences, at most 45 words, starting with the name of the act, saying only what the act
  governs and, for an amending act, which acts it amends (from the catalogue, written as
  "Regolamento IVASS n. 36") and on what matter. No addressees, dates, deadlines or amounts:
  the app already shows them in the excerpts copied from the PDF.
- Prompt version 2 (after the 20 development acts of version 1): version 1 wrote in 4 of 20
  cases that a regulation "modifies the Codice" (misreading "Codice ... modificato dal d.lgs.
  74/2015" in the heading), turned "sedi secondarie di imprese di Stati terzi" into "le loro sedi
  secondarie", used internal keys and the conditional.
- Prompt version 3 (after version 2): given the scope on its own line, the model filled an
  "Ambito di applicazione:" slot in every summary and, where the act has no scope article, copied
  the example from the prompt ("sedi secondarie in Italia di imprese con sede in uno Stato terzo")
  in 8 of 20 cases. The summary now covers only the object of the act; whom it applies to stays
  in the deterministic scope excerpt. Changing the prompt means raising `PROMPT_VERSION`: every
  summary is then generated again.

## Automatic checks (`check_summary`)

A summary is rejected when:

- it is shorter than 12 or longer than 60 words, or does not end with a full stop;
- it contains formatting or stock phrases ("in sintesi", "è importante", lists, bold);
- it looks English;
- it contains a number (act number, year, article, date) that is not in the source text;
- it names a subject or matter from a fixed list (intermediari, riassicurazione, sedi secondarie,
  gruppi, consumatori, RC auto, ...) that the source text does not name;
- it cites "Regolamento/Provvedimento n. N" and the source has no act with that number;
- it says that the act amends the Codice delle assicurazioni private (regulations implement it);
- it uses the conditional ("dovrebbe", "potrebbe"), an internal catalogue key (REG-IVASS-38),
  "loro sedi secondarie" (in the acts the branches belong to companies of other States), or has
  more than two sentences, or a label such as "Ambito di applicazione:".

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