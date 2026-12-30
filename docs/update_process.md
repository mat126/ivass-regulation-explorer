# Update process

## First build

```bash
python scripts/update.py --full --cache data/cache
```

It reads about 28 listing pages and about 280 act pages, 5 seconds apart (about 25 minutes), the
lists and pages of consultations and letters (about 425 requests, 35 minutes),
then the PDF of each act (about 270 PDFs, another 25-30 minutes; see *PDF excerpts* below).
`--cache` keeps pages and PDFs in `data/cache/` (not versioned), so that a second run, for
example after changing a parser or the extractor, does not download them again.

Commit `data/`, `reports/` and `web/assets/data/catalog_data.js`.

## Later updates

```bash
python scripts/update.py
```

1. Reads page 1 of each list, then the next pages while they contain new acts.
2. Downloads the pages of the new acts and of the regulations they amend (their consolidated
   text changes).
3. Reads the PDFs of the acts without an excerpt or whose document changed (see below).
4. Reads page 1 of the lists of consultations and letters (the next ones while there is something
   new), then the pages of the new entries and of the consultations of the last three years still
   without an outcome.
5. Classifies and exports the whole catalogue. This step is deterministic and quick.

`data/history/runs.json` records only the runs that added documents, read PDFs or found an outcome, so a run with
nothing new changes nothing that matters to Git.

## Consultations and letters to the market

The first `python scripts/update.py` after version 0.3.0 finds none in the catalogue and reads both
lists in full: about 40 list pages and 385 pages of single entries. Use `--cache data/cache`: if the
run is interrupted, the next one starts from the pages already downloaded. Nothing is written until
the end. After it, check in `reports/update_<date>.md`:

- the topics, and the entries "to review" (corrections go in `data/overrides/overrides.json`);
- the consultations whose outcome names an act that is not in the catalogue;
- the warnings: list pages with fewer entries than expected (an address the parser does not know),
  the same number twice, pages missing on the site.

Keys: `PC-5-2026` (numbered consultation), `PC-2018-reg-38-epc` (older ones, known only by the page of
the outcome), `LM-2026-lm-01-10-2026-imprese-vigilate` (letter: year and address). For the pages of an
outcome the date is that of the outcome.

## PDF excerpts

For each act the pipeline reads one PDF: for regulations the consolidated text if there is one
in PDF, otherwise the act; for provvedimenti the act itself. `ivass_reg/excerpts.py` then copies,
without rewording:

| Field | From | Acts |
|---|---|---|
| `scope` | the "Oggetto" / "Ambito di applicazione" / "Finalità" article among the first six (up to about 600 characters, always ending with a full period; the first period is completed up to 1,500 characters) | regulations |
| `cap_articles` | the "Fonti normative" article: the articles listed before "del Codice" / "del decreto legislativo 7 settembre 2005, n. 209" | regulations based on the CAP |
| `purpose` | the CONSIDERATO / RITENUTO clauses of the preamble (up to four) | where present |
| `articles` | number and title of the act's own articles (the index and the articles quoted from an amended act are left out) | acts with titled articles |
| `operative` | the start of the text after "Dispone" / "Adotta" | acts without titled articles (1990s provvedimenti) |

Page headers and footers, page numbers, footnotes of the consolidated texts and note markers
are removed; nothing else is changed. Everything is stored in the act (`excerpt` in
`data/processed/catalog.json`) with the PDF address, its size label and SHA-256 and the
extractor version.

- **When a PDF is read again:** when the address or size of the chosen document changes on the
  IVASS page (for example a new consolidated text), or when `EXTRACTOR_VERSION` in
  `ivass_reg/excerpts.py` changes. After a change to the extractor, `--offline --cache data/cache`
  recomputes the excerpts from the PDFs already downloaded.
- **Errors:** a PDF that cannot be downloaded or read does not stop the run. The act keeps its
  previous excerpt (if any) and is tried again at the next run. After three failed downloads in a
  row, or if the site refuses the requests, the remaining PDFs wait for the next run.
- **No text** (a scanned PDF): the act is listed in the update report.
- `--no-pdf` skips the PDFs; `excerpts.max_downloads_per_run` in `config/settings.json` limits
  the downloads of a single run (`null`: no limit).
- The text is extracted with `pypdfium2` (PDFium). If it is not installed, the excerpts are
  skipped with a message and everything else works.

**Diagnosing an excerpt.** `python scripts/debug_excerpts.py KEY ... --out excerpt_debug.zip`
saves the raw text of the PDFs of the given acts, read from the cache (nothing is downloaded).

**Checking a sample.** `python scripts/make_check_sheet.py --keys sample_keys.txt --out check.xlsx`
builds an Excel sheet with the excerpts of the given acts, links to the PDFs, cells for the
verdicts (ok / errore / n.a.) and a summary. The sample must be drawn from acts never looked at
while writing or fixing the rules, otherwise it measures nothing.

**Checking the excerpts.** The rules were written on 15 PDFs (regulations 2006-2026, consolidated
and original texts, provvedimenti 1998-2026). After the first complete run, check a sample of
about 30 acts not among those 15 against the PDF: start and end of the scope excerpt, page
residues, missing or extra articles, CAP articles. The errors to expect are cuts and page
residues, not invented content.

## Automatic update (GitHub Actions)

`.github/workflows/update.yml` runs on weekday mornings (06:47 UTC) and can be started by hand
from Actions -> Update from IVASS -> Run workflow (tick *full* for the first build).

- **Normal run:** it runs the tests, then `update.py`, and commits only when there are new documents,
  outcomes of consultations or new PDF excerpts. The first run after version 0.2.0 reads all the PDFs (about 30 minutes).
- **Requests refused** (HTTP 429/503 after the retries, or 403): the run ends with a warning
  and changes nothing. In that case run `update.py` from a computer that reaches the site and
  push the result.
- **Inactivity:** GitHub disables scheduled workflows of public repositories after 60 days
  without activity. If nothing has been committed for 45 days, the workflow commits
  `data/history/last_check.txt`.

## Manual corrections

`data/overrides/overrides.json`, keyed by act:

```json
{
  "PROVV-IVASS-179": {"primary_topic": "ivass_procedures", "note": "checked on the PDF"},
  "PROVV-IVASS-120": {"amends": ["REG-IVASS-38", "REG-IVASS-40"], "note": "title does not list the regulations"}
}
```

`primary_topic` and `secondary_topics` win over the rules. `amends` replaces the regulations
found in the title.

## Publishing to a shared folder

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\publish_local.ps1 `
    -Destination "\\server\share\folder" -Tool ivass-normativa -Page "IVASS Normativa secondaria.html"
```

The script:

1. runs `git pull` (fast-forward only);
2. copies `web/` through a temporary folder;
3. writes the page at the top level, with its paths pointing to `Risorse/ivass-normativa/`.

If the commit has already been published, it does nothing.

Keep the command with the real destination in a launcher named `*.local.cmd`: these files are
excluded from Git.

## Checks that stop an update

- Full mode: fewer than 95% of the acts already in the catalogue read from the lists. This
  usually means the site has changed its structure.
- No act read at all.

In both cases nothing is written.
