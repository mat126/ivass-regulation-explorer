/* Interface strings: Italian (main language) and English. Act titles are always shown as published by IVASS. */
(function (root) {
  "use strict";
  const S = {
    it: {
      skip: "Vai al contenuto", app_name: "IVASS Normativa secondaria",
      tagline: "Catalogo non ufficiale di atti, consultazioni e lettere al mercato IVASS", theme: "Tema", loading: "Caricamento del catalogo…",
      nav_dashboard: "Cruscotto", nav_explorer: "Elenco", nav_monitor: "Novità", nav_about: "Informazioni",
      notice_auto_label: "Classificazione automatica.",
      notice_auto: "Gli argomenti sono assegnati da regole, non da IVASS, e possono essere errati; gli estratti sono copiati in automatico dai PDF. L'elenco comprende anche atti abrogati: fa fede il documento sul sito IVASS.",
      foot_unofficial: "Strumento non ufficiale, non approvato da IVASS.",
      no_data: "File dei dati non trovato: esegui la pipeline (python scripts/update.py --full).",
      dash_title: "Normativa secondaria IVASS",
      dash_lead: "Catalogo aggiornato al {date}; atto più recente del {latest}. Ogni atto rimanda alla sua pagina sul sito IVASS.",
      kpi_total: "Documenti nel catalogo", kpi_reg: "Regolamenti", kpi_reg_note: "{ivass} IVASS, {isvap} ISVAP",
      kpi_provv: "Provvedimenti", kpi_provv_note: "{n} modificano regolamenti", kpi_review: "Da rivedere",
      kpi_review_note: "classificazione incerta", kpi_latest: "Atto più recente", kpi_open: "Apri nell'elenco",
      chart_topic: "Documenti per argomento principale", chart_time_year: "Regolamenti e provvedimenti per anno",
      chart_time_month: "Regolamenti e provvedimenti per mese, {year}", chart_time_year_month: "Regolamenti e provvedimenti per anno, solo {month}",
      series_reg: "Regolamenti", series_provv: "Provvedimenti",
      show_table: "Tabella", hide_table: "Grafico", col_category: "Argomento", col_count: "Documenti", col_year: "Anno", col_month: "Mese",
      f_year: "Anno", f_month: "Mese", f_all_years: "Tutti gli anni", f_all_months: "Tutti i mesi", clear: "Azzera",
      dash_filter_note: "Anno e mese si riferiscono alla data dell'atto. I filtri valgono per numeri e grafici.",
      dash_filter_empty: "Nessun atto in questo periodo.",
      search_ph: "Cerca in titoli ed estratti, oppure un numero (38, 38/2018, provv 179)…",
      sort_newest: "Più recenti", sort_oldest: "Meno recenti", sort_relevance: "Pertinenza", sort_number: "Numero",
      results: "{n} risultati", filters: "Filtri", f_kind: "Tipo di documento", f_authority: "Autorità", f_topic: "Argomento",
      f_primary: "Solo argomento principale", f_other: "Altro", f_review: "Solo da rivedere", f_amending: "Solo atti che modificano regolamenti",
      kind_regolamento: "Regolamento", kind_provvedimento: "Provvedimento",
      kinds_regolamento: "Regolamenti", kinds_provvedimento: "Provvedimenti",
      kind_consultazione: "Consultazione", kind_lettera: "Lettera al mercato", kinds_consultazione: "Consultazioni", kinds_lettera: "Lettere al mercato",
      f_state: "Stato della consultazione", cs_open: "aperta ai commenti", cs_closed: "commenti chiusi, esito non pubblicato", cs_concluded: "conclusa",
      until: "fino al {date}", closed_on: "commenti chiusi il {date}", deadline: "Termine per i commenti", summary: "Sintesi (IVASS)",
      final_act: "Atto finale", about_acts: "Si riferisce a", consultations: "Consultazioni", letters: "Lettere al mercato che lo citano", cites_acts: "Atti citati",
      doc_outcome: "Esiti", doc_final: "Documento finale", m_inherited_linked: "dall'atto collegato",
      cons_title: "Consultazioni", cons_open: "Aperte ai commenti", cons_none: "Nessuna consultazione aperta ai commenti.", cons_waiting: "In attesa dell'esito", cons_last: "Ultime concluse",
      cons_all: "Tutte le consultazioni", lett_title: "Ultime lettere al mercato", lett_all: "Tutte le lettere", kpi_cons_note: "{n} aperte ai commenti",
      mon_added: "Aggiunte al catalogo per la prima volta:", mon_outcomes: "Esiti di consultazioni",
      open_ivass: "Pagina sul sito IVASS", documents: "Documenti", doc_document: "Testo", doc_consolidated: "Testo consolidato",
      doc_report: "Relazione", doc_annex: "Allegato", doc_consultation: "Consultazione", doc_translation: "Traduzione",
      amends: "Modifica", amended_by: "Modificato da", cites: "Regolamenti citati nel titolo",
      repealed_by: "Abrogato da (secondo il titolo)", repeals: "Abroga", badge_repealed: "abrogato",
      f_hide_repealed: "Escludi gli atti indicati come abrogati", not_in_catalogue: "non nel catalogo", explanation: "Cosa modifica", gu: "Gazzetta Ufficiale",
      gu_value: "n. {n} del {date}", last_updated: "Ultimo aggiornamento della pagina", topics: "Argomenti",
      method: "Come è stato assegnato", m_keywords: "parole chiave nel titolo", m_inherited: "dal regolamento modificato",
      m_override: "correzione manuale", m_inherited_cited: "dall'atto citato nel titolo", evidence: "evidenze", badge_review: "da rivedere", not_listed: "non più nell'elenco IVASS",
      derived: "Dati derivati in automatico - non ufficiali", official: "Dati della pagina IVASS",
      no_results: "Nessun atto corrisponde ai filtri.", prev: "← Precedenti", next: "Successivi →", page: "Pagina {p} di {n}",
      mon_title: "Novità", mon_lead: "Documenti comparsi negli aggiornamenti del catalogo, dal più recente.",
      mon_run: "Aggiornamento del {date}", mon_new: "{n} novità", mon_none: "Nessun nuovo documento.",
      mon_first: "Costruzione iniziale del catalogo ({n} atti).", mon_recent: "Documenti più recenti nel catalogo",
      about_title: "Informazioni", unknown_date: "data non indicata",
      from_pdf: "Dal testo dell'atto (PDF) - copiato senza riformulazioni",
      from_pdf_note: "Estratti copiati in automatico dal PDF ufficiale: il taglio o la pulizia del testo possono essere imperfetti. Fa fede il documento:",
      ex_purpose: "Motivazione (preambolo)", ex_operative: "Dispositivo (inizio)", ex_cap: "Articoli del CAP (Fonti normative)",
      ex_cap_filter: "Mostra gli atti adottati ai sensi di questo articolo", ex_structure: "Articoli", ex_articles: "{n} articoli",
      f_cap: "Articolo del CAP", f_cap_all: "Tutti gli articoli",
      f_cap_note: "Articoli del d.lgs. 209/2005 citati nell'articolo «Fonti normative» del regolamento.",
    },
    en: {
      skip: "Skip to content", app_name: "IVASS secondary regulation",
      tagline: "Unofficial catalogue of IVASS acts, consultations and letters to the market", theme: "Theme", loading: "Loading the catalogue…",
      nav_dashboard: "Dashboard", nav_explorer: "Catalogue", nav_monitor: "What's new", nav_about: "About",
      notice_auto_label: "Automatic classification.",
      notice_auto: "Topics are assigned by rules, not by IVASS, and may be wrong; excerpts are copied automatically from the PDFs. The list also includes repealed acts: the document on the IVASS website prevails.",
      foot_unofficial: "Unofficial tool, not endorsed by IVASS.",
      no_data: "Data file not found: run the pipeline (python scripts/update.py --full).",
      dash_title: "IVASS secondary regulation",
      dash_lead: "Catalogue updated on {date}; latest act dated {latest}. Each act links to its page on the IVASS website. Titles are in Italian, as published.",
      kpi_total: "Documents in the catalogue", kpi_reg: "Regulations", kpi_reg_note: "{ivass} IVASS, {isvap} ISVAP",
      kpi_provv: "Provvedimenti", kpi_provv_note: "{n} amend regulations", kpi_review: "To be reviewed",
      kpi_review_note: "uncertain classification", kpi_latest: "Latest act", kpi_open: "Open in the catalogue",
      chart_topic: "Documents by primary topic", chart_time_year: "Regulations and provvedimenti by year",
      chart_time_month: "Regulations and provvedimenti by month, {year}", chart_time_year_month: "Regulations and provvedimenti by year, {month} only",
      series_reg: "Regulations", series_provv: "Provvedimenti",
      show_table: "Table", hide_table: "Chart", col_category: "Topic", col_count: "Documents", col_year: "Year", col_month: "Month",
      f_year: "Year", f_month: "Month", f_all_years: "All years", f_all_months: "Any month", clear: "Clear",
      dash_filter_note: "Year and month refer to the date of the act. Filters apply to the figures and charts.",
      dash_filter_empty: "No act in this period.",
      search_ph: "Search titles and excerpts (Italian), or a number (38, 38/2018, provv 179)…",
      sort_newest: "Newest", sort_oldest: "Oldest", sort_relevance: "Relevance", sort_number: "Number",
      results: "{n} results", filters: "Filters", f_kind: "Type of document", f_authority: "Authority", f_topic: "Topic",
      f_primary: "Primary topic only", f_other: "Other", f_review: "To be reviewed only", f_amending: "Only acts amending regulations",
      kind_regolamento: "Regulation", kind_provvedimento: "Provvedimento",
      kinds_regolamento: "Regulations", kinds_provvedimento: "Provvedimenti",
      kind_consultazione: "Consultation", kind_lettera: "Letter to the market", kinds_consultazione: "Consultations", kinds_lettera: "Letters to the market",
      f_state: "State of the consultation", cs_open: "open for comments", cs_closed: "comments closed, no outcome published", cs_concluded: "concluded",
      until: "until {date}", closed_on: "comments closed on {date}", deadline: "Deadline for comments", summary: "Summary (IVASS)",
      final_act: "Final act", about_acts: "Refers to", consultations: "Consultations", letters: "Letters to the market citing it", cites_acts: "Acts cited",
      doc_outcome: "Outcome", doc_final: "Final document", m_inherited_linked: "from the linked act",
      cons_title: "Consultations", cons_open: "Open for comments", cons_none: "No consultation is open for comments.", cons_waiting: "Waiting for the outcome", cons_last: "Latest concluded",
      cons_all: "All consultations", lett_title: "Latest letters to the market", lett_all: "All letters", kpi_cons_note: "{n} open for comments",
      mon_added: "Added to the catalogue for the first time:", mon_outcomes: "Outcomes of consultations",
      open_ivass: "Page on the IVASS website", documents: "Documents", doc_document: "Text", doc_consolidated: "Consolidated text",
      doc_report: "Explanatory report", doc_annex: "Annex", doc_consultation: "Consultation", doc_translation: "Translation",
      amends: "Amends", amended_by: "Amended by", cites: "Regulations cited in the title",
      repealed_by: "Repealed by (according to the title)", repeals: "Repeals", badge_repealed: "repealed",
      f_hide_repealed: "Exclude acts stated as repealed", not_in_catalogue: "not in the catalogue", explanation: "What it amends", gu: "Official Journal (GU)",
      gu_value: "No {n} of {date}", last_updated: "Page last updated", topics: "Topics",
      method: "How it was assigned", m_keywords: "keywords in the title", m_inherited: "from the amended regulation",
      m_override: "manual correction", m_inherited_cited: "from the act cited in the title", evidence: "evidence", badge_review: "to be reviewed", not_listed: "no longer in the IVASS list",
      derived: "Derived automatically - not official", official: "Data from the IVASS page",
      no_results: "No act matches the filters.", prev: "← Previous", next: "Next →", page: "Page {p} of {n}",
      mon_title: "What's new", mon_lead: "Documents that appeared in the catalogue updates, newest first.",
      mon_run: "Update of {date}", mon_new: "{n} new documents", mon_none: "No new documents.",
      mon_first: "Initial build of the catalogue ({n} acts).", mon_recent: "Latest documents in the catalogue",
      about_title: "About", unknown_date: "date not stated",
      from_pdf: "From the text of the act (PDF) - copied verbatim, in Italian",
      from_pdf_note: "Excerpts copied automatically from the official PDF: cuts or text clean-up may be imperfect. The document prevails:",
      ex_purpose: "Reasons (preamble)", ex_operative: "Operative part (start)", ex_cap: "CAP articles (legal basis)",
      ex_cap_filter: "Show the acts adopted under this article", ex_structure: "Articles", ex_articles: "{n} articles",
      f_cap: "CAP article", f_cap_all: "Any article",
      f_cap_note: "Articles of the Insurance Code (d.lgs. 209/2005) cited in the regulation's \"Fonti normative\" article.",
    },
  };
  let lang = "it";
  try { lang = localStorage.getItem("ivass_lang") || "it"; } catch (e) { lang = "it"; }
  if (!S[lang]) lang = "it";

  function t(key, params) {
    let s = (S[lang] && S[lang][key]) || S.it[key] || key;
    if (params) for (const [k, v] of Object.entries(params)) s = s.split("{" + k + "}").join(v);
    return s;
  }
  function setLang(l) {
    lang = S[l] ? l : "it";
    try { localStorage.setItem("ivass_lang", lang); } catch (e) { /* ignore */ }
    document.documentElement.lang = lang;
  }
  function getLang() { return lang; }
  function fmtDate(iso) {
    if (!iso) return t("unknown_date");
    const [y, m, d] = iso.split("-");
    return lang === "it" ? `${d}/${m}/${y}` : iso;
  }
  function monthName(m, short) {
    return new Date(2000, m - 1, 1).toLocaleString(lang === "it" ? "it-IT" : "en-GB", { month: short ? "short" : "long" });
  }
  function fmtNum(n) { return Number(n).toLocaleString(lang === "it" ? "it-IT" : "en-GB"); }
  function fmtPct(x) { return x == null ? "-" : (x * 100).toFixed(1).replace(".", lang === "it" ? "," : ".") + "%"; }

  root.I18N = { t, setLang, getLang, fmtDate, fmtNum, fmtPct, monthName };
})(window);
