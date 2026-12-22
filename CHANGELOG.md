# Changelog

## Unreleased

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
