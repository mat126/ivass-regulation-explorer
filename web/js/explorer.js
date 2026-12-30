/* Catalogue: search, combinable filters, sorted and paginated list, act cards with links to IVASS. */
(function (root) {
  "use strict";
  const App = root.App;
  const F = root.ActFilters;
  const { h } = App;
  const { t, fmtNum, fmtDate, monthName } = root.I18N;
  const PAGE = 25;

  let state = F.emptyState();
  let dom = null;
  let lastQuery = null;
  const open = new Set();

  const FACETS = [
    { key: "kind", title: () => t("f_kind"), label: (v) => t("kinds_" + v), order: ["regolamento", "provvedimento", "consultazione", "lettera"] },
    { key: "state", title: () => t("f_state"), label: (v) => t("cs_" + v), order: ["open", "closed", "concluded"] },
    { key: "authority", title: () => t("f_authority"), label: (v) => v, order: ["IVASS", "ISVAP"] },
    { key: "topic", title: () => t("f_topic"), label: (v) => App.topicLabel(v) },
  ];

  // ------------------------------------------------------------ results
  function compute() {
    let candidates, scores = null;
    if (state.q.trim()) {
      const res = App.search.search(state.q);
      candidates = res.indices;
      if (!res.idMatch) { scores = new Map(); res.indices.forEach((i, r) => scores.set(i, r)); }
    } else {
      candidates = App.acts.map((a) => a._i);
    }
    const filtered = candidates.filter((i) => F.passes(App.acts[i], state));
    const byDate = (a, b) => (App.acts[b].date || "").localeCompare(App.acts[a].date || "") || App.acts[a].key.localeCompare(App.acts[b].key);
    if (state.sort === "relevance" && scores) filtered.sort((a, b) => scores.get(a) - scores.get(b));
    else if (state.sort === "oldest") filtered.sort((a, b) => -byDate(a, b));
    else if (state.sort === "number") filtered.sort((a, b) => App.acts[a].kind.localeCompare(App.acts[b].kind)
      || App.acts[a].authority.localeCompare(App.acts[b].authority) || (App.acts[b].number || 0) - (App.acts[a].number || 0) || byDate(a, b));
    else filtered.sort(byDate);
    return { candidates, filtered };
  }

  // ------------------------------------------------------------ filters
  function facetBlock(f, counts) {
    const c = counts[f.key];
    const values = f.order ? f.order.filter((v) => c.has(v) || state[f.key].has(v))
      : [...new Set([...c.keys(), ...state[f.key]])].sort((a, b) => (c.get(b) || 0) - (c.get(a) || 0) || f.label(a).localeCompare(f.label(b)));
    if (!values.length) return null;
    const det = h("details", { class: "facet", open: true },
      h("summary", null, f.title(), state[f.key].size ? h("span", { class: "count-active", text: ` (${state[f.key].size})` }) : null));
    const box = h("div", { class: "facet-options" });
    if (f.key === "topic") {
      const cb = h("input", { type: "checkbox", checked: state.primaryOnly });
      cb.addEventListener("change", () => { state.primaryOnly = cb.checked; update(true); });
      box.appendChild(h("label", { class: "toggle" }, cb, t("f_primary")));
    }
    for (const v of values) {
      const n = c.get(v) || 0;
      const cb = h("input", { type: "checkbox", checked: state[f.key].has(v) });
      cb.addEventListener("change", () => {
        if (cb.checked) state[f.key].add(v); else state[f.key].delete(v);
        update(true);
      });
      box.appendChild(h("label", { class: "facet-option" + (n ? "" : " zero") }, cb,
        h("span", { text: f.label(v) }), h("span", { class: "n", text: fmtNum(n) })));
    }
    det.appendChild(box);
    return det;
  }

  // CAP article "30-septies" -> [30, 6]: numeric order with the Latin suffixes
  const SUFFIX = ["", "bis", "ter", "quater", "quinquies", "sexies", "septies", "octies", "novies", "decies"];
  function capOrder(c) { const m = String(c).match(/^(\d+)(?:-(\w+))?$/); return m ? [+m[1], Math.max(0, SUFFIX.indexOf(m[2] || ""))] : [9999, 0]; }

  function capFilter(capCounts) {
    const values = [...new Set([...capCounts.keys(), ...(state.cap ? [state.cap] : [])])]
      .sort((a, b) => { const x = capOrder(a), y = capOrder(b); return x[0] - y[0] || x[1] - y[1]; });
    if (!values.length) return null;
    const sel = h("select", { "aria-label": t("f_cap") }, h("option", { value: "", text: t("f_cap_all") }),
      values.map((c) => h("option", { value: c, selected: state.cap === c, text: `art. ${c} (${fmtNum(capCounts.get(c) || 0)})` })));
    sel.addEventListener("change", () => { state.cap = sel.value; update(true); });
    return h("div", { class: "facet" }, h("h3", { text: t("f_cap") }), sel, h("p", { class: "small muted", text: t("f_cap_note") }));
  }

  function dateFilters(years) {
    const ys = h("select", { "aria-label": t("f_year") }, h("option", { value: "", text: t("f_all_years") }),
      years.slice().reverse().map((y) => h("option", { value: y, selected: String(state.year) === String(y), text: y })));
    ys.addEventListener("change", () => { state.year = ys.value; update(true); });
    const ms = h("select", { "aria-label": t("f_month") }, h("option", { value: "", text: t("f_all_months") }),
      Array.from({ length: 12 }, (_, i) => i + 1).map((m) =>
        h("option", { value: m, selected: String(state.month) === String(m), text: monthName(m) })));
    ms.addEventListener("change", () => { state.month = ms.value; update(true); });
    const toggle = (key, label) => {
      const cb = h("input", { type: "checkbox", checked: state[key] });
      cb.addEventListener("change", () => { state[key] = cb.checked; update(true); });
      return h("label", { class: "toggle" }, cb, label);
    };
    return [
      h("div", { class: "facet" }, h("h3", { text: `${t("f_year")} / ${t("f_month")}` }), h("div", { class: "range" }, ys, ms)),
      h("div", { class: "facet" }, h("h3", { text: t("f_other") }), toggle("hideRepealed", t("f_hide_repealed")),
        toggle("amending", t("f_amending")), toggle("review", t("f_review"))),
    ];
  }

  // ------------------------------------------------------------ card
  function actLink(key) {
    const a = App.byKey.get(key);
    if (!a) return h("span", { class: "code", text: key });
    return h("a", { href: "#act/" + encodeURIComponent(key) }, `${App.actLabel(a)}`);
  }

  function topicChips(a) {
    return [h("span", { class: "topic-chip", text: App.topicLabel(a.primary_topic) }),
            ...(a.secondary_topics || []).map((x) => h("span", { class: "topic-chip secondary", text: App.topicLabel(x) }))];
  }

  function kv(rows) {
    return h("dl", { class: "kv" }, rows.filter(Boolean).map(([k, v]) => [h("dt", { text: k }), h("dd", null, v)]));
  }

  function textBlock(a) {
    const ex = a.excerpt;
    if (!ex) return null;
    const rows = [];
    if (ex.scope) rows.push([`${ex.scope.title} (art. ${ex.scope.article})`, h("span", { class: "ex-text", text: ex.scope.text })]);
    if (ex.purpose && ex.purpose.length) rows.push([t("ex_purpose"), h("ul", { class: "ex-list" }, ex.purpose.map((x) => h("li", { class: "ex-text", text: x })))]);
    if (ex.operative) rows.push([t("ex_operative"), h("span", { class: "ex-text", text: ex.operative.text })]);
    if (ex.cap_articles && ex.cap_articles.length) rows.push([t("ex_cap"), h("span", { class: "cap-chips" }, ex.cap_articles.map((c) =>
      h("button", { class: "cap-chip", type: "button", title: t("ex_cap_filter"), onclick: () => {
        state = F.emptyState(); state.cap = c; update(true); window.scrollTo({ top: 0 });
      } }, "art. " + c)))]);
    if (ex.articles && ex.articles.length) rows.push([t("ex_structure"),
      h("details", { class: "ex-articles", open: ex.articles.length <= 8 },
        h("summary", { text: t("ex_articles", { n: fmtNum(ex.articles.length) }) }),
        h("ol", { class: "ex-art-list" }, ex.articles.map((x) => h("li", null, h("span", { class: "code", text: "Art. " + x.n }), " ", x.title))))]);
    if (!rows.length) return null;
    return h("div", { class: "block-text" },
      h("div", { class: "block-label", text: t("from_pdf") }),
      kv(rows),
      h("p", { class: "small muted ex-note" }, t("from_pdf_note"), " ",
        App.safeUrl(ex.doc_url) ? h("a", { href: ex.doc_url, target: "_blank", rel: "noopener" }, (ex.doc_label || t("doc_document")) + " ↗") : null));
  }

  function linked(label, keys) {
    return keys && keys.length ? [t(label), h("span", null, keys.flatMap((k, i) => [i ? ", " : "", actLink(k)]))] : null;
  }

  function cardBody(a) {
    const it = root.I18N.getLang() === "it";
    const docs = (a.documents || []).filter((d) => App.safeUrl(d.url));
    const official = h("div", { class: "block-official" },
      h("div", { class: "block-label", text: t("official") }),
      h("div", { class: "act-links" },
        App.safeUrl(a.url) ? h("a", { href: a.url, target: "_blank", rel: "noopener" }, t("open_ivass") + " ↗") : null),
      kv([
        a._state ? [t("f_state"), t("cs_" + a._state)] : null,
        a.deadline ? [t("deadline"), fmtDate(a.deadline)] : null,
        a.summary ? [t("summary"), h("span", { class: "ex-text", text: a.summary })] : null,
        docs.length ? [t("documents"), h("ul", { class: "doc-list" }, docs.map((d) =>
          h("li", null, h("a", { href: d.url, target: "_blank", rel: "noopener" }, d.label || t("doc_" + d.type)),
            ` (${t("doc_" + d.type)}, ${d.format.toUpperCase()})`)))] : null,
        a.gu_number ? [t("gu"), t("gu_value", { n: a.gu_number, date: fmtDate(a.gu_date) })] : null,
        a.last_updated ? [t("last_updated"), fmtDate(a.last_updated)] : null,
      ]));
    const expl = a.explanation ? (it ? a.explanation.it : a.explanation.en) : null;
    const derived = h("div", { class: "block-derived" },
      h("div", { class: "block-label", text: t("derived") }),
      kv([
        linked("final_act", a.final_acts), linked("about_acts", a.about),
        expl ? [t("explanation"), h("span", { class: "explanation", text: expl })] : null,
        a.amends && a.amends.length ? [t("amends"), h("span", null, a.amends.flatMap((k, i) => [i ? ", " : "", actLink(k)]))] : null,
        a.amended_by && a.amended_by.length ? [t("amended_by"), h("span", null, a.amended_by.flatMap((k, i) => [i ? ", " : "", actLink(k)]))] : null,
        a.cites && a.cites.length ? [t(App.isNotice(a) ? "cites_acts" : "cites"), h("span", null, a.cites.flatMap((k, i) => [i ? ", " : "", actLink(k)]))] : null,
        F.isRepealed(a) ? [t("repealed_by"), h("span", null,
          (a.repealed_by || []).flatMap((k, i) => [i ? ", " : "", actLink(k)]),
          (a.repealed_by_unresolved || []).map((r) => ` Regolamento ${r.authority || ""} n. ${r.number}${r.year ? "/" + r.year : ""} (${t("not_in_catalogue")})`))] : null,
        a.repeals && a.repeals.length ? [t("repeals"), h("span", null, a.repeals.flatMap((k, i) => [i ? ", " : "", actLink(k)]))] : null,
        linked("consultations", a.consultations), linked("letters", a.letters),
        [t("topics"), h("span", null, topicChips(a))],
        [t("method"), h("span", null, t("m_" + a.classification_method),
          a.inherited_from ? [" (", a.inherited_from.flatMap((k, i) => [i ? ", " : "", actLink(k)]), ")"] : null,
          a.classification_score != null ? ` · ${a.classification_score.toFixed(2)}` : null,
          a.override_note ? ` · ${a.override_note}` : null)],
        a.classification_evidence && Object.keys(a.classification_evidence).length
          ? [t("evidence"), h("span", { class: "small" }, Object.entries(a.classification_evidence)
            .map(([k, v]) => `${App.topicLabel(k)}: ${v.map((x) => x.split(": ")[1]).join(", ")}`).join(" · "))] : null,
      ]));
    return h("div", { class: "card-body" }, official, textBlock(a), derived);
  }

  function card(a, forceOpen) {
    const isOpen = forceOpen || open.has(a.key);
    const head = h("button", { class: "card-head", type: "button", "aria-expanded": isOpen ? "true" : "false" },
      h("div", { class: "card-top" },
        h("span", { class: "badge " + App.kindClass(a.kind), text: App.kindLabel(a.kind) }),
        h("span", { class: "qa-id", text: App.actLabel(a) }),
        h("span", { text: fmtDate(a.date) }),
        a._state && a._state !== "concluded" ? h("span", { class: "badge cs-" + a._state,
          text: t("cs_" + a._state) + (a._state === "open" ? ` ${t("until", { date: fmtDate(a.deadline) })}` : "") }) : null,
        a.authority === "ISVAP" ? h("span", { class: "badge isvap", text: "ISVAP" }) : null,
        F.isRepealed(a) ? h("span", { class: "badge repealed", text: t("badge_repealed") }) : null,
        a.review_required ? h("span", { class: "badge review", text: t("badge_review") }) : null,
        a.listed === false ? h("span", { class: "badge review", text: t("not_listed") }) : null),
      h("div", { class: "card-title", text: a.title }),
      h("div", { class: "card-meta" }, topicChips(a)));
    const box = h("article", { class: "card" }, head, isOpen ? cardBody(a) : null);
    head.addEventListener("click", () => {
      if (open.has(a.key)) open.delete(a.key); else open.add(a.key);
      box.replaceWith(card(a, false));
    });
    return box;
  }

  // ------------------------------------------------------------ render
  function syncHash() {
    const p = F.toParams(state);
    lastQuery = p;
    const target = "#explorer" + (p ? "?" + p : "");
    if (location.hash !== target) history.replaceState(null, "", target);
  }

  function update(resetPage, focusKey) {
    if (resetPage) state.page = 1;
    const res = compute();
    const counts = F.facetCounts(App.acts, res.candidates, state);
    const years = [...new Set(App.acts.map((a) => a.year).filter(Boolean))].sort();
    const capCounts = new Map();
    for (const i of res.candidates) {
      const a = App.acts[i];
      if (!F.passes(a, state, "cap")) continue;
      for (const c of F.capArticles(a)) capCounts.set(c, (capCounts.get(c) || 0) + 1);
    }
    dom.filters.replaceChildren(
      h("h2", null, t("filters"), F.activeCount(state) ? h("button", { class: "linklike", type: "button", onclick: () => {
        const q = state.q; state = F.emptyState(); state.q = q; update(true);
      } }, t("clear")) : null),
      ...[...FACETS.map((f) => facetBlock(f, counts)), capFilter(capCounts), ...dateFilters(years)].filter(Boolean));
    const total = res.filtered.length;
    const pages = Math.max(1, Math.ceil(total / PAGE));
    state.page = Math.min(state.page, pages);
    const slice = res.filtered.slice((state.page - 1) * PAGE, state.page * PAGE);
    dom.resultbar.replaceChildren(h("span", { text: t("results", { n: fmtNum(total) }) }));
    const focus = focusKey ? App.byKey.get(focusKey) : null;
    const items = [];
    if (focus) items.push(card(focus, true));
    for (const i of slice) if (!focus || App.acts[i] !== focus) items.push(card(App.acts[i], false));
    dom.results.replaceChildren(...(items.length ? items : [h("div", { class: "empty", text: t("no_results") })]));
    const pager = h("div", { class: "pager" });
    if (pages > 1) {
      const btn = (label, p, disabled) => h("button", { class: "btn", type: "button", disabled,
        onclick: () => { state.page = p; update(false); window.scrollTo({ top: 0 }); } }, label);
      pager.append(btn(t("prev"), state.page - 1, state.page <= 1), h("span", { text: t("page", { p: state.page, n: pages }) }),
                   btn(t("next"), state.page + 1, state.page >= pages));
    }
    dom.pager.replaceChildren(pager);
    if (!focusKey) syncHash();
  }

  App.registerView("explorer", (sec, ctx) => {
    if (ctx.actKey) {
      state = F.emptyState();
    } else if (ctx.query !== lastQuery || !dom) {
      state = F.fromParams(ctx.query);
    }
    const input = h("input", { type: "search", value: state.q, placeholder: t("search_ph"), "aria-label": t("search_ph") });
    let timer = null;
    input.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        state.q = input.value;
        if (state.q && state.sort === "newest") state.sort = "relevance";
        if (!state.q && state.sort === "relevance") state.sort = "newest";
        sort.value = state.sort;
        update(true);
      }, 200);
    });
    const sort = h("select", { "aria-label": "sort" }, ["newest", "oldest", "relevance", "number"].map((v) =>
      h("option", { value: v, selected: state.sort === v, text: t("sort_" + v) })));
    sort.addEventListener("change", () => { state.sort = sort.value; update(true); });
    dom = { filters: h("aside", { class: "filters panel" }), resultbar: h("div", { class: "resultbar" }),
            results: h("div", { class: "results" }), pager: h("div") };
    sec.replaceChildren(h("div", { class: "explorer" }, dom.filters,
      h("div", null, h("div", { class: "searchbar" }, input, sort), dom.resultbar, dom.results, dom.pager)));
    update(false, ctx.actKey);
  });
})(window);
