# Changelog

## 0.3.0 - 2026-12-30 (consultations and letters to the market)

- **Public consultations and letters to the market** in the same catalogue and page, from the two IVASS
  lists (`ivass_reg/notices.py`): new filters by type and by state of the consultation, links between a
  consultation and its final act, between a letter and the regulations it names, a panel in the
  dashboard, outcomes in the "what's new" page, both kinds in `novita.js` and in the search.
- The regulations and the provvedimenti are processed as before: on the published catalogue of
  269 acts no field and no topic changes (`test_acts_do_not_change`). Extra keywords for the new kinds are
  kept apart (`notices` in `config/keywords_it.json`).
- In the search, consultations and letters rank below the acts on the same words (weight 0.45).
- The first update reads all the pages of the new kinds (about 425 requests, 35 minutes); they are
  counted in the report and not listed one by one as news. A page missing on the site (404) does not
  stop the update; more than one in ten does.
- After the first complete run (153 consultations, 232 letters): the "Sintesi" of IVASS is read where it
  really is on the page; a cited act must have the stated year ("Regolamento IVASS 36/2011" is the ISVAP
  one); more keywords (43 entries had no topic); pages are read again, from the cache, when their parser changes.
- Topic corrected by hand for three regulations: IVASS 5/2014 (AML), IVASS 21/2016 (reporting) and
  ISVAP 12/2008 (non-life covers).
- `web/js/consultations.js`: state of a consultation, same logic as `state()` in Python (parity test).
- The charts by year and month still count only regulations and provvedimenti.

- `web/assets/data/novita.js`: latest news in the format shared by the tools (`docs/news_format.md`),
  written at every update; `scripts/write_news.py` rebuilds it from the data already there.

- `pyproject.toml`: licence as an SPDX string (`license = "MIT"`, `license-files`), setuptools
  77 or later. The table form `{text = "MIT"}` is deprecated and setuptools stops accepting it
  from 18 February 2027, which would break the installs in the workflows.

- `scripts/publish_local.ps1 -Links "Label|file.html;..."`: buttons in the toolbar to other pages
  of the same shared folder (a readme, another tool), written at the `shared-links` placeholder of
  `web/index.html`. Without `-Links`, as on GitHub, the page has no such buttons.

**Generated summaries, prototype, stopped** (never shown by the web app): three prompt versions
on 20 development acts still produced false statements (invented amendments, the Codice "modified"
by regulations, wrong addressees), so the tool stays deterministic. Code and results are kept in
`docs/summaries.md`.
- `ivass_reg/summaries.py`: source text for the model (catalogue data, preamble, the act's own
  articles, signatures removed), prompt, automatic checks, `summaries.json` handling.
- `ivass_reg/generate.py`: generation with an open model (default Qwen2.5-7B-Instruct, float16,
  greedy), imported only on the GPU.
- `scripts/export_summary_inputs.py`, `notebooks/summaries_kaggle.ipynb`,
  `scripts/make_summary_check_sheet.py`.
- Prompt version 2, after reading the 20 development summaries of version 1: scope article given
  on its own line, amended acts written as "Regolamento IVASS n. 36" instead of internal keys,
  explicit rule that regulations implement the Codice and do not modify it, no conditional; new
  checks for these errors and for more than three sentences.
- Prompt version 3, after version 2: the summary says only what the act governs or amends; no
  addressees, dates or amounts (shown by the deterministic excerpts). Checks: at most 60 words and
  two sentences, no "Ambito di applicazione:" label.
- Tests of the source text and of the checks (94 tests).

## 0.2.3 - 2026-12-23 (after the second sample check)

Second check by hand on 30 acts never looked at before (version 0.2.2): no errors in the CAP
articles (0 of 13), reasons (0 of 18) and articles (0 of 30); 5 errors in 20 scope excerpts,
4 of them cuts at a ";" inside a list and 1 scope article not recognised. Extractor version 4.

- **Scope excerpts end with a full period:** as many periods as fit in about 600 characters,
  otherwise the first period up to 1,500 characters, so that a list ("si applicano: a) ...;
  b) ...;") is shown whole. Only a longer first period is cut at the end of a list item.
- Scope titles such as "Ambito di applicazione ed entrata in vigore" (Provv. IVASS 15/2014).

## 0.2.2 - 2026-12-22 (after the first sample check)

A random sample of 30 acts (not used to write the rules) was checked by hand against the PDFs
on version 0.2.0: errors in 6 of 18 scope excerpts, 3 of 15 CAP lists, 3 of 17 reason lists and
7 of 30 article lists (two of these were caused by the checking sheet, which cut long lists).
Those 30 acts have now been used to fix the rules, so a new sample is needed for the final
measurement. Extractor version 3.

- **Cut of the excerpts:** never after a paragraph number ("3.") or an abbreviation ("n.", "art.",
  "lett."); if no sentence ends within the limit, the first end within 1.6 times the limit, then
  the last comma. Reason clauses up to 600 characters.
- **CAP articles:** when "Fonti normative" first cites another law and then the CAP, the list
  starts after the other law (Reg. IVASS 6/2014 showed "22, 18, 2012"); "lettera b), numero 2
  e 216-ter" keeps 216-ter (Reg. IVASS 14 and 15/2015); a second CAP reference in the same
  article is read from the right position.
- **Reasons:** only CONSIDERATO, RITENUTO and RAVVISATO clauses, as stated in the documentation;
  TENUTO CONTO, PRESO ATTO and similar are no longer shown.
- **Footnotes:** a note number alone on its line ("7" / "Lettera inserita ...") is recognised,
  and a note marker printed after a number is removed ("n. 1429;" -> "n. 142;", "n. 2092" -> "n. 209").
- **Signatures** ("Per il Direttorio Integrato Il Presidente ...") no longer end up in an article.
- **Headings:** "(Modifiche all'articolo 2, comma 1, lettera n), del Regolamento ...)" is no
  longer cut at "lettera n"; "Art. 25-bis72" (note marker after the suffix) is read.
- Checked and correct: article titles that differ between the index and the body of the act
  (e.g. Reg. IVASS 21/2016, art. 14): the title of the body is used, as it should be.
- 7 more real texts in the tests (82 tests).

## 0.2.1 - 2026-12-22 (after the first complete reading of the PDFs)

First complete run: 268 PDFs read, 265 acts with an excerpt, 3 PDFs without text (scans:
Provv. ISVAP 1377/1999, 2171/2003, 2768/2009), 1 act without a PDF. The anomalies were checked
on the text of 53 acts (`scripts/debug_excerpts.py`); extractor version 2.

- **Wrong document** for 2 acts: the FAQ of Provv. IVASS 97/2020 and the technical specifications
  of Reg. ISVAP 24/2008 were labelled by IVASS as text / consolidated text. Documents whose label
  says FAQ, chiarimenti, caratteristiche tecniche, documento tecnico, allegato, istruzioni,
  relazione and the like are now used only when there is nothing else.
- **Footnotes:** a paragraph written "1 Le disposizioni ..." (number without the dot) at the
  bottom of a page was taken for a footnote and cut (Reg. IVASS 5/2014). A footnote must now read
  like an amendment note ("Lettera inserita ...", "Comma sostituito ...") or have its marker on the page.
- **Titles without parentheses** ("Art. 1" / "Ambito di applicazione" on the next line), as in
  many ISVAP provvedimenti: read when the act has no titled articles in parentheses.
- **Inline "DISPONE:"** in the middle of a line (1990s provvedimenti): reasons and operative part are now found.
- **Headings:** titles over up to five lines, "(Art. 2)", and articles whose heading is unreadable
  in the body but present in the index.
- **CAP articles:** ISVAP regulations that define "decreto" as the d.lgs. 209/2005 and write
  "... del decreto." (e.g. Reg. ISVAP 36/2011, 33/2010).
- **Scope:** titles such as "Fonti normative, finalità e ambito di applicazione" (Reg. IVASS 58/2025).
- ISVAP letterhead and ".doc" page footers removed; the word "PROVVEDIMENTO" no longer opens the operative part.
- Checked and correct: 8 regulations whose "Fonti normative" cite other laws (d.lgs. 231/2007,
  decree-laws on accounting), long article titles.
- Not fixable from the text: three provvedimenti whose PDF text is garbled (Provv. IVASS 7/2014
  and 12/2014, Provv. ISVAP 9/2013) miss one article title.
- New `scripts/debug_excerpts.py`: saves the text of chosen acts' PDFs from the cache.
- 9 more real texts in the tests (76 tests).

## 0.2.0 - 2026-12-22

**Excerpts from the PDF of each act**, copied verbatim (no generated text):
- regulations: the "Ambito di applicazione" / "Oggetto" / "Finalità" article, and the articles of
  the CAP listed in "Fonti normative" (new filter "Articolo del CAP" in the catalogue);
- all acts: the CONSIDERATO / RITENUTO clauses of the preamble, and the act's own articles
  (number and title), without the index and without the articles quoted from an amended act;
- provvedimenti without titled articles: the start of the operative part.

Details:
- PDF chosen per act: consolidated text for regulations, the act itself for provvedimenti.
- Page headers and footers, page numbers and footnotes of the consolidated texts are removed.
- A PDF is downloaded only for acts without an excerpt, when the document address or size changes,
  or when the extractor version changes. A failed PDF does not stop the run and is retried next time.
- The excerpts are in the act cards, in the search, in the Excel export and in the update report
  (acts whose PDF has no text are listed there).
- New option `--no-pdf`; new setting `excerpts` in `config/settings.json`.
- New dependency `pypdfium2`; without it the excerpts are skipped and the rest works.
- The first run after the upgrade reads about 270 PDFs (25-30 minutes); the workflow timeout is now 120 minutes.
- Tests on the text of 14 real IVASS PDFs and on one real PDF; the search parity test covers the excerpts.

**Web app in the HDI corporate colours.**

- Web app in the HDI corporate colours. Verde HDI is used for accents, titles and the first chart
  series, and Verde Chiaro for the second; text is grigio antracite; the notice uses Rosso HDI,
  which the guidelines reserve for warnings; the font is Arial. No logo, since the repository is
  public. Light theme only (the guidelines have no dark variant): the theme button is removed.
  The two chart colours were checked for colour-blind separation; their contrast with white is
  below 3:1, which the legend, tooltips and table view compensate for.

## 0.1.1 - 2026-12-22 (after the first full build)

First full build: 269 acts, 52 to review. The causes:
- 44 titles had no keyword, and 14 of these only cite other provvedimenti;
- 5 amended regulations are no longer in the IVASS list;
- 3 inherited "to review" from the regulation they amend.

- **Fix:** the authority now comes from the heading of the entry only. 18 IVASS provvedimenti
  whose description cites an ISVAP regulation had been keyed as ISVAP (e.g. `PROVV-ISVAP-97`
  instead of `PROVV-IVASS-97`). Rebuild the catalogue once (see below).
- **References to provvedimenti** ("Provvedimento IVASS del 5 agosto 2014, n. 18", "Provv. 72/2018"):
  an act that amends or derogates a provvedimento inherits its topic. Chains (provvedimento ->
  provvedimento -> regolamento) are followed.
- **More reference formats:** lists without "n." ("Regolamenti 24/2016, 38/2018 e 45/2020") or with
  labels between items ("nn. 15/2008 (gruppo), 18/2008 ..."). Earlier amendments mentioned as
  context ("come modificato dai Provv. ...", "Modificato dal Provvedimento n. 158") are no longer
  taken as amended acts.
- **Inheritance:**
  - A strong topic in the amending act's own title that the amended acts do not have becomes
    primary, for example "in materia di finanza sostenibile".
  - Ties between amended acts are broken by the act's own title.
  - An act with no signal of its own takes the topic of the act it cites.
  - When the amended act is missing, the act's own title decides, without forcing a review.
- **New national topic** `crisis_resolution` (recovery plans, compulsory liquidation, liquidators).
  Keywords added from the real titles.
- **Overrides** for three isolated acts, with a note.
- **`scripts/update.py --offline`:** recomputes links, topics and outputs from the saved catalogue,
  without any request.

Expected result after the rebuild: 1 act to review (`PROVV-ISVAP-2833`, whose IVASS title is only
its number). The rules were written looking at these titles: the share of acts to review is not
a measure of accuracy, which needs an annotated sample.

## 0.1.0 - 2026-12-22 (block 1)

- Catalogue of the IVASS and ISVAP regulations and of the IVASS provvedimenti normativi, built
  from the IVASS lists and act pages. The crawler waits 5 seconds between requests, retries
  after `Retry-After`, and has an optional page cache.
- Act keys `REG-IVASS-38`, `REG-ISVAP-5`, `PROVV-IVASS-179`. The authority is decided by the
  text, or else by the date: IVASS from 1 January 2013.
- Regulations cited in titles are found, including lists and ISVAP references; EU regulations
  and decrees are ignored. They give the links *modifica* / *modificato da*, also read from the
  consolidated-text label.
- Topics from Italian keywords (strong, medium and weak weights combined with a noisy-OR), on a
  taxonomy shared with EIOPA QA Explorer plus 9 national topics.
  - Amending acts inherit the topic of the amended regulation, unless their own title gives a
    strong national topic.
  - Uncertain cases are flagged for review; manual overrides are supported.
- Deterministic explanation of what an amending act changes (level 1, from the titles).
- Update mode: reads from the newest act until a page of known acts, then the pages of the new
  acts and of the regulations they amend. The full mode refuses to write if the lists shrink
  below 95% of the catalogue.
- Exports: `catalog.json`, the web data file, an Excel file and an update report.
- Static web app in Italian (English as second language):
  - dashboard with a year/month filter;
  - catalogue with filters (type, authority, topic, year, month, amending acts, to review) and
    BM25 search adapted to Italian;
  - act cards with the IVASS links;
  - "what's new" page;
  - notice that the classification is automatic.
- GitHub Actions workflow for weekday updates. Local publishing script for a shared folder.
- Checked on real IVASS pages saved on 2026-12-22 (`tests/fixtures/pages`):
  - irregular addresses of provvedimenti (`provv_164`, `provv.172`, `provv-0719`);
  - link texts carrying format, size and notes;
  - "Modificato ex provv. IVASS n. 23" read as a consolidated text;
  - footer documents excluded.
- References: "nn." lists, two-digit years (`n. 22/08`), abbreviations (`Provv.`, `Reg.`, `D.L.`),
  and repeals stated in titles ("abrogato dal Regolamento …"), shown as *abrogato da* / *abroga*
  with a filter. Regulations cited by a title that does not amend them are shown as cited, not
  as amended.
