/* Application shell: data, helpers, routing, theme and language (same structure as EIOPA QA Explorer). */
(function (root) {
  "use strict";
  const { t } = root.I18N;

  // ------------------------------------------------------------ DOM helpers (text only, never innerHTML)
  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v == null || v === false) continue;
        if (k === "class") el.className = v;
        else if (k === "text") el.textContent = v;
        else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
        else el.setAttribute(k, v === true ? "" : v);
      }
    }
    for (const c of children.flat(Infinity)) {
      if (c == null || c === false) continue;
      el.appendChild(c instanceof Node ? c : document.createTextNode(String(c)));
    }
    return el;
  }
  function svg(tag, attrs) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null) el.setAttribute(k, v);
    return el;
  }
  // Only http(s) links to the IVASS website are rendered as links
  function safeUrl(u) { return /^https:\/\/(www\.)?ivass\.it\//.test(u || "") ? u : null; }

  const tip = () => document.getElementById("tooltip");
  function showTip(evt, lines) {
    const el = tip();
    el.replaceChildren(...lines.map((l, i) => h("div", i === 0 ? { style: "font-weight:600" } : null, l)));
    el.hidden = false;
    el.style.left = Math.min(evt.clientX + 14, window.innerWidth - el.offsetWidth - 8) + "px";
    el.style.top = Math.min(evt.clientY + 14, window.innerHeight - el.offsetHeight - 8) + "px";
  }
  function hideTip() { tip().hidden = true; }

  const App = { h, svg, safeUrl, showTip, hideTip, data: null, acts: [], byKey: new Map(), search: null };

  App.topicLabel = (id) => {
    const m = App.topics.get(id);
    if (!m) return id;
    return root.I18N.getLang() === "it" ? m.label_it : m.label;
  };
  App.kindLabel = (k) => t("kind_" + k);
  App.kindClass = (k) => ({ regolamento: "kind-reg", provvedimento: "kind-provv", consultazione: "kind-cons", lettera: "kind-lett" }[k]);
  App.isNotice = (a) => a.kind === "consultazione" || a.kind === "lettera";
  App.actLabel = (a) => {
    if (a.label) return root.I18N.getLang() === "it" ? a.label : a.label_en;
    const year = a.date ? a.date.slice(0, 4) : (a.year || "");
    return root.I18N.getLang() === "it"
      ? `${t("kind_" + a.kind)} ${a.authority} n. ${a.number}${year ? "/" + year : ""}`
      : `${a.authority} ${t("kind_" + a.kind)} No ${a.number}${year ? "/" + year : ""}`;
  };
  App.explorerLink = (params) => "#explorer?" + new URLSearchParams(params).toString();

  // ------------------------------------------------------------ routing
  const views = {};
  App.registerView = (name, render) => { views[name] = render; };
  App.go = (hash) => { if (location.hash !== hash) location.hash = hash; else route(); };

  function route() {
    if (!App.data) return;
    const raw = location.hash.replace(/^#/, "") || "dashboard";
    const [path, query] = raw.split("?");
    let [name, arg] = path.split("/");
    if (name === "act") arg = decodeURIComponent(arg || "");
    const view = name === "act" ? "explorer" : (views[name] ? name : "dashboard");
    for (const v of Object.keys(views)) {
      const sec = document.getElementById("view-" + v);
      if (sec) sec.hidden = v !== view;
    }
    document.querySelectorAll(".tabs a").forEach((a) => {
      if (a.dataset.view === view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    views[view](document.getElementById("view-" + view), { query: query || "", actKey: name === "act" ? arg : null });
  }

  function applyStaticText() {
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
    document.getElementById("lang-toggle").textContent = root.I18N.getLang() === "it" ? "EN" : "IT";
    document.title = t("app_name");
    const meta = App.data && App.data.meta;
    if (meta) document.getElementById("foot-source").textContent = meta.source.attribution;
  }



  // Height of the sticky header (with the notice), used by the sticky filters
  function trackHeaderHeight() {
    const top = document.querySelector(".top");
    const set = () => {
      const sticky = getComputedStyle(top).position === "sticky";
      document.documentElement.style.setProperty("--header-h", (sticky ? top.offsetHeight : 0) + "px");
    };
    set();
    window.addEventListener("resize", set);
    if (window.ResizeObserver) new ResizeObserver(set).observe(top);
  }

  function init() {
    // light theme only (HDI colours); clear a dark theme saved by an earlier version
    delete document.documentElement.dataset.theme;
    trackHeaderHeight();
    root.I18N.setLang(root.I18N.getLang());
    document.getElementById("lang-toggle").addEventListener("click", () => {
      root.I18N.setLang(root.I18N.getLang() === "it" ? "en" : "it");
      applyStaticText();
      route();
    });
    const loading = document.getElementById("loading");
    if (!root.IVASS_DATA) { loading.textContent = t("no_data"); return; }
    App.data = root.IVASS_DATA;
    App.acts = App.data.acts;
    App.today = root.Consultations.localToday();
    App.acts.forEach((a, i) => { a._i = i; a._state = root.Consultations.state(a, App.today); App.byKey.set(a.key, a); });
    App.topics = new Map(App.data.meta.taxonomy.map((m) => [m.id, m]));
    App.search = new root.IvassSearch.ActSearch(App.acts);
    loading.hidden = true;
    applyStaticText();
    window.addEventListener("hashchange", route);
    route();
  }

  // ------------------------------------------------------------ about
  App.registerView("about", (sec) => {
    const meta = App.data.meta;
    const it = root.I18N.getLang() === "it";
    const L = (a, b) => (it ? a : b);
    sec.replaceChildren(h("div", { class: "about panel" },
      h("h1", { text: t("about_title") }),
      h("p", null, L(
        "Questo strumento raccoglie i regolamenti (IVASS ed ex ISVAP), i provvedimenti normativi, le pubbliche consultazioni e le lettere al mercato pubblicati da IVASS, assegna a ciascuno un argomento e rimanda alla pagina ufficiale. Dei testi riporta solo brevi estratti copiati dal PDF: fa fede il documento sul sito IVASS.",
        "This tool lists the regulations (IVASS and former ISVAP), the provvedimenti, the public consultations and the letters to the market published by IVASS, assigns a topic to each and links to the official page. Of the texts it shows only short excerpts copied from the PDF: the document on the IVASS website prevails.")),
      h("h2", null, L("Fonte", "Source")),
      h("ul", null, Object.entries(meta.source.listings).map(([k, u]) =>
        h("li", null, h("a", { href: safeUrl(u), target: "_blank", rel: "noopener" }, t("kinds_" + k) + " - ivass.it")))),
      h("p", null, meta.source.attribution),
      h("h2", null, L("Avvertenze", "Disclaimers")),
      h("ul", null, meta.disclaimers.map((d) => h("li", null, d))),
      h("h2", null, L("Come sono ricavati i dati", "How the data are derived")),
      h("ul", null,
        h("li", null, L("Numero, data e titolo vengono dagli elenchi IVASS; documenti e Gazzetta Ufficiale dalla pagina di ciascun atto.",
                        "Number, date and title come from the IVASS lists; documents and Official Journal from the page of each act.")),
        h("li", null, L("L'argomento viene da parole chiave nel titolo. Un provvedimento che modifica un regolamento prende l'argomento di quel regolamento.",
                        "The topic comes from keywords in the title. A provvedimento that amends a regulation takes the topic of that regulation.")),
        h("li", null, L("\"Cosa modifica\" è ricavato dal titolo dell'atto: nessun testo è generato da modelli di intelligenza artificiale.",
                        "\"What it amends\" is derived from the title of the act: no text is generated by AI models.")),
        h("li", null, L("Gli estratti vengono dal PDF dell'atto (per i regolamenti il testo consolidato, se c'è): l'articolo «Ambito di applicazione» o «Oggetto», le clausole CONSIDERATO/RITENUTO del preambolo, i titoli degli articoli e gli articoli del CAP indicati in «Fonti normative». Il testo è copiato, non riformulato; vengono tolti solo intestazioni di pagina e note.",
                        "Excerpts come from the PDF of the act (for regulations the consolidated text, if any): the \"Ambito di applicazione\" or \"Oggetto\" article, the CONSIDERATO/RITENUTO clauses of the preamble, the article titles and the Insurance Code articles listed in \"Fonti normative\". The text is copied, not reworded; only page headers and footnotes are removed.")),
        h("li", null, L("Consultazioni e lettere al mercato: titolo, date, termine per i commenti, documenti e sintesi vengono dalla pagina IVASS. L'atto finale è quello indicato da IVASS nella pagina o nel titolo dell'esito; lo stato è calcolato sulla data di oggi. Dei PDF di questi documenti non viene letto il testo.",
                        "Consultations and letters to the market: title, dates, deadline for comments, documents and summary come from the IVASS page. The final act is the one IVASS states on the page or in the title of the outcome; the state is computed on today's date. The PDFs of these documents are not read.")),
        h("li", null, L("Lo stato di vigenza non è indicato: l'elenco IVASS comprende anche atti abrogati.",
                        "Whether an act is in force is not stated: the IVASS list also includes repealed acts."))),
      h("h2", null, L("Versioni", "Versions")),
      h("p", { class: "small" }, Object.entries(meta.versions).map(([k, x]) => `${k} ${x}`).join(" · ")),
      h("p", { class: "small muted" }, `${L("Generato il", "Generated at")} ${meta.generated_at}.`)));
  });

  root.App = App;
  document.addEventListener("DOMContentLoaded", init);
})(window);
