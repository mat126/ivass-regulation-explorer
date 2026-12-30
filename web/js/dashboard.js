/* Dashboard: headline numbers, acts by topic and over time, with a year/month filter. */
(function (root) {
  "use strict";
  const App = root.App;
  const { h, svg } = App;
  const { t, fmtNum, fmtDate, monthName } = root.I18N;

  function kpi(label, value, note, link) {
    return h("div", { class: "kpi" },
      h("div", { class: "kpi-label", text: label }),
      h("div", { class: "kpi-value", text: value }),
      note ? h("div", { class: "kpi-note", text: note }) : null,
      link ? h("button", { class: "linklike", type: "button", onclick: () => App.go(link) }, t("kpi_open") + " →") : null);
  }

  function tableView(headers, rows) {
    return h("table", { class: "data-table" },
      h("thead", null, h("tr", null, headers.map((x, i) => h("th", { class: i ? "num" : null, text: x })))),
      h("tbody", null, rows.map((r) => h("tr", null, r.map((c, i) => h("td", { class: i ? "num" : null, text: c }))))));
  }

  function chartPanel(title, chart, table) {
    let showingTable = false;
    const body = h("div", null, chart);
    const btn = h("button", { class: "tool", type: "button" }, t("show_table"));
    btn.addEventListener("click", () => {
      showingTable = !showingTable;
      body.replaceChildren(showingTable ? table : chart);
      btn.textContent = showingTable ? t("hide_table") : t("show_table");
    });
    return h("div", { class: "panel" }, h("div", { class: "chart-head" }, h("h2", { text: title }), btn), body);
  }

  // Horizontal bars, one series: no legend; a click opens the catalogue filtered
  function hbars(items, onPick) {
    const max = Math.max(1, ...items.map((x) => x.value));
    return h("div", { class: "hbars" }, items.map((it) =>
      h("button", {
        class: "hbar", type: "button", onclick: () => onPick(it),
        onmousemove: (e) => App.showTip(e, [it.label, `${fmtNum(it.value)} ${t("col_count").toLowerCase()}`]),
        onmouseleave: App.hideTip, "aria-label": `${it.label}: ${it.value}`,
      },
      h("span", { class: "hbar-label", text: it.label }),
      h("span", { class: "hbar-track" }, h("span", { class: "hbar-fill", style: `width:${(100 * it.value) / max}%` })),
      h("span", { class: "hbar-value", text: fmtNum(it.value) }))));
  }

  // Stacked columns, regulations and provvedimenti. rows: [{key, reg, provv}]
  function colChart(rows, { label, tip, link, title, keyHeader, highlight }) {
    const main = document.getElementById("main");
    const W = Math.max(360, Math.min(1240, (main ? main.clientWidth : 720) - 88)), H = 250, L = 44, R = 8, T = 10, B = 26;
    const max = Math.max(1, ...rows.map((r) => r.reg + r.provv));
    const mag = Math.pow(10, Math.floor(Math.log10(max)));
    const tick = Math.max(1, [0.1, 0.2, 0.5, 1, 2, 5].map((x) => x * mag).find((x) => Math.ceil(max / x) <= 5));
    const top = Math.ceil(max / tick) * tick;
    const yScale = (v) => T + (H - T - B) * (1 - v / top);
    const band = (W - L - R) / rows.length;
    const bw = Math.min(34, band - 8);
    const s = svg("svg", { class: "colchart", viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": title });
    for (let v = 0; v <= top + 1e-9; v += tick) {
      const y = yScale(v);
      s.appendChild(svg("line", { class: "gridline", x1: L, x2: W - R, y1: y, y2: y }));
      const lab = svg("text", { x: L - 6, y: y + 4, "text-anchor": "end" }); lab.textContent = fmtNum(Math.round(v));
      s.appendChild(lab);
    }
    const css = getComputedStyle(document.documentElement);
    const c1 = css.getPropertyValue("--series-1").trim(), c2 = css.getPropertyValue("--series-2").trim();
    rows.forEach((r, i) => {
      const x = L + i * band + (band - bw) / 2;
      const dim = highlight != null && r.key !== highlight;
      const g = svg("g", { class: "col" + (dim ? " dim" : "") });
      const segs = [[r.reg, c1], [r.provv, c2]];
      let base = 0;
      segs.forEach(([v, color], si) => {
        if (!v) return;
        const y0 = yScale(base), y1 = yScale(base + v);
        const isTop = segs.slice(si + 1).every(([w]) => !w);
        const hgt = Math.max(1, y0 - y1 - (base > 0 ? 2 : 0));       // 2px surface gap between segments
        const yTop = y0 - (base > 0 ? 2 : 0) - hgt;
        const rad = isTop ? Math.min(4, hgt, bw / 2) : 0;
        const d = `M${x},${yTop + hgt} V${yTop + rad} Q${x},${yTop} ${x + rad},${yTop} H${x + bw - rad} Q${x + bw},${yTop} ${x + bw},${yTop + rad} V${yTop + hgt} Z`;
        g.appendChild(svg("path", { d, fill: color }));
        base += v;
      });
      s.appendChild(g);
      const lab = svg("text", { x: x + bw / 2, y: H - 8, "text-anchor": "middle" });
      lab.textContent = label(r.key, rows.length);
      s.appendChild(lab);
      const hit = svg("rect", { class: "hit", x: L + i * band, y: T, width: band, height: H - T - B });
      hit.addEventListener("mousemove", (e) => App.showTip(e, [tip(r.key),
        `${t("series_reg")}: ${fmtNum(r.reg)}`, `${t("series_provv")}: ${fmtNum(r.provv)}`]));
      hit.addEventListener("mouseleave", App.hideTip);
      hit.addEventListener("click", () => App.go(link(r.key)));
      s.appendChild(hit);
    });
    const legend = h("div", { class: "legend" },
      h("span", null, h("i", { style: `background:${c1}` }), t("series_reg")),
      h("span", null, h("i", { style: `background:${c2}` }), t("series_provv")));
    const table = tableView([keyHeader, t("series_reg"), t("series_provv")],
      rows.map((r) => [tip(r.key), fmtNum(r.reg), fmtNum(r.provv)]));
    return { chart: h("div", null, legend, s), table };
  }

  function byPeriod(acts, period) {
    const m = new Map();
    for (const a of acts) {
      const k = period(a);
      if (k == null || App.isNotice(a)) continue;            // the chart counts regulations and provvedimenti only
      const e = m.get(k) || { key: k, reg: 0, provv: 0 };
      if (a.kind === "regolamento") e.reg++; else e.provv++;
      m.set(k, e);
    }
    return m;
  }

  // Yearly columns, or the 12 months of the selected year (the chosen month highlighted)
  function timePanel(acts, sel, dateParams) {
    if (sel.year) {
      const by = byPeriod(acts, (a) => a.month);
      const rows = Array.from({ length: 12 }, (_, i) => by.get(i + 1) || { key: i + 1, reg: 0, provv: 0 });
      const title = t("chart_time_month", { year: sel.year });
      const c = colChart(rows, {
        title, keyHeader: t("col_month"), highlight: sel.month ? +sel.month : null,
        label: (m) => monthName(m, true), tip: (m) => `${monthName(m)} ${sel.year}`,
        link: (m) => App.explorerLink({ year: sel.year, month: m }),
      });
      return chartPanel(title, c.chart, c.table);
    }
    const by = byPeriod(acts, (a) => a.year);
    const years = [...by.keys()].sort();
    const rows = [];
    for (let y = years[0]; y <= years[years.length - 1]; y++) rows.push(by.get(y) || { key: y, reg: 0, provv: 0 });
    const title = sel.month ? t("chart_time_year_month", { month: monthName(+sel.month) }) : t("chart_time_year");
    const c = colChart(rows, {
      title, keyHeader: t("col_year"),
      label: (y, n) => (n > 12 ? String(y).slice(2) : String(y)), tip: (y) => String(y),
      link: (y) => App.explorerLink({ ...dateParams, year: y }),
    });
    return chartPanel(title, c.chart, c.table);
  }

  function filterBar(sel, years) {
    const go = (next) => {
      const p = new URLSearchParams();
      if (next.year) p.set("year", next.year);
      if (next.month) p.set("month", next.month);
      const q = p.toString();
      App.go("#dashboard" + (q ? "?" + q : ""));
    };
    const ys = h("select", { "aria-label": t("f_year") }, h("option", { value: "", text: t("f_all_years") }),
      years.slice().reverse().map((y) => h("option", { value: y, selected: String(sel.year) === String(y), text: y })));
    ys.addEventListener("change", () => go({ ...sel, year: ys.value }));
    const ms = h("select", { "aria-label": t("f_month") }, h("option", { value: "", text: t("f_all_months") }),
      Array.from({ length: 12 }, (_, i) => i + 1).map((m) =>
        h("option", { value: m, selected: String(sel.month) === String(m), text: monthName(m) })));
    ms.addEventListener("change", () => go({ ...sel, month: ms.value }));
    return h("div", { class: "dash-filters panel" },
      h("label", null, h("span", { text: t("f_year") }), ys),
      h("label", null, h("span", { text: t("f_month") }), ms),
      sel.year || sel.month ? h("button", { class: "linklike", type: "button", onclick: () => go({}) }, t("clear")) : null,
      h("p", { class: "small muted", text: t("dash_filter_note") }));
  }

  function countBy(acts, fn) {
    const c = new Map();
    for (const a of acts) for (const v of [].concat(fn(a))) c.set(v, (c.get(v) || 0) + 1);
    return [...c.entries()].sort((x, y) => y[1] - x[1] || String(x[0]).localeCompare(String(y[0])));
  }

  // Consultations to follow and latest letters: they do not depend on the year/month filter
  function rowList(items, note) {
    return h("ul", { class: "row-list" }, items.map((a) => h("li", null,
      h("div", null, h("a", { href: "#act/" + encodeURIComponent(a.key) }, App.actLabel(a)), note(a)),
      h("div", { class: "row-title", text: a.title }))));
  }
  function currentPanels() {
    const byDate = (x, y) => (y.date || "").localeCompare(x.date || "");
    const cons = App.acts.filter((a) => a.kind === "consultazione"), letters = App.acts.filter((a) => a.kind === "lettera").sort(byDate);
    if (!cons.length && !letters.length) return null;
    const open = cons.filter((a) => a._state === "open").sort((x, y) => x.deadline.localeCompare(y.deadline));
    const since = `${+App.today.slice(0, 4) - 2}${App.today.slice(4)}`;
    const waiting = cons.filter((a) => a._state === "closed" && (a.date || "") >= since).sort(byDate);
    const last = cons.filter((a) => a._state === "concluded").sort(byDate).slice(0, Math.max(0, 4 - open.length - waiting.length));
    const finalAct = (a) => (a.final_acts || []).map((k) => App.byKey.get(k)).filter(Boolean).slice(0, 1)
      .flatMap((x) => [" → ", h("a", { href: "#act/" + encodeURIComponent(x.key) }, App.actLabel(x))]);
    return h("div", { class: "grid grid-2", style: "margin-bottom:16px" },
      h("div", { class: "panel" }, h("h2", { text: t("cons_title") }),
        open.length ? [h("h3", { text: t("cons_open") }), rowList(open, (a) => ` · ${t("until", { date: fmtDate(a.deadline) })}`)]
          : h("p", { class: "muted", text: t("cons_none") }),
        waiting.length ? [h("h3", { text: t("cons_waiting") }), rowList(waiting, (a) => (a.deadline ? ` · ${t("closed_on", { date: fmtDate(a.deadline) })}` : ""))] : null,
        last.length ? [h("h3", { text: t("cons_last") }), rowList(last, finalAct)] : null,
        h("button", { class: "linklike", type: "button", onclick: () => App.go(App.explorerLink({ kind: "consultazione" })) }, t("cons_all") + " →")),
      h("div", { class: "panel" }, h("h2", { text: t("lett_title") }), rowList(letters.slice(0, 5), (a) => ` · ${App.topicLabel(a.primary_topic)}`),
        h("button", { class: "linklike", type: "button", onclick: () => App.go(App.explorerLink({ kind: "lettera" })) }, t("lett_all") + " →")));
  }

  App.registerView("dashboard", (sec, ctx) => {
    const meta = App.data.meta;
    const p = new URLSearchParams((ctx && ctx.query) || "");
    const sel = { year: p.get("year") || "", month: p.get("month") || "" };
    const years = [...new Set(App.acts.map((a) => a.year).filter(Boolean))].sort();
    const acts = App.acts.filter((a) => (!sel.year || a.year === +sel.year) && (!sel.month || a.month === +sel.month));
    const dateParams = {};
    if (sel.year) dateParams.year = sel.year;
    if (sel.month) dateParams.month = sel.month;
    const link = (params) => App.explorerLink({ ...dateParams, ...params });
    const head = [
      h("h1", { text: t("dash_title") }),
      h("p", { class: "lead", text: t("dash_lead", { date: fmtDate(meta.generated_at.slice(0, 10)), latest: fmtDate(meta.latest_act) }) }),
      currentPanels(),
      filterBar(sel, years),
    ].filter(Boolean);
    if (!acts.length) {
      sec.replaceChildren(...head, h("p", { class: "muted", text: t("dash_filter_empty") }));
      return;
    }
    const regs = acts.filter((a) => a.kind === "regolamento");
    const provv = acts.filter((a) => a.kind === "provvedimento");
    const cons = acts.filter((a) => a.kind === "consultazione"), letters = acts.filter((a) => a.kind === "lettera");
    const latest = acts.filter((a) => !App.isNotice(a)).reduce((m, a) => (!m || (a.date || "") > (m.date || "") ? a : m), null);
    const kpis = h("div", { class: "kpis" },
      kpi(t("kpi_total"), fmtNum(acts.length), null, link({})),
      kpi(t("kpi_reg"), fmtNum(regs.length), t("kpi_reg_note", {
        ivass: fmtNum(regs.filter((a) => a.authority === "IVASS").length),
        isvap: fmtNum(regs.filter((a) => a.authority === "ISVAP").length) }), link({ kind: "regolamento" })),
      kpi(t("kpi_provv"), fmtNum(provv.length), t("kpi_provv_note", { n: fmtNum(provv.filter((a) => a.amends && a.amends.length).length) }),
          link({ kind: "provvedimento" })),
      cons.length ? kpi(t("kinds_consultazione"), fmtNum(cons.length), t("kpi_cons_note", { n: fmtNum(cons.filter((a) => a._state === "open").length) }), link({ kind: "consultazione" })) : null,
      letters.length ? kpi(t("kinds_lettera"), fmtNum(letters.length), null, link({ kind: "lettera" })) : null,
      kpi(t("kpi_review"), fmtNum(acts.filter((a) => a.review_required).length), t("kpi_review_note"), link({ review: "1" })),
      latest ? kpi(t("kpi_latest"), fmtDate(latest.date), App.actLabel(latest), "#act/" + encodeURIComponent(latest.key)) : null);

    const top = countBy(acts, (a) => a.primary_topic).map(([k, v]) => ({ key: k, label: App.topicLabel(k), value: v }));
    const topPanel = chartPanel(t("chart_topic"), hbars(top, (it) => App.go(link({ topic: it.key, primaryOnly: "1" }))),
      tableView([t("col_category"), t("col_count")], top.map((x) => [x.label, fmtNum(x.value)])));
    const byYear = sel.year ? App.acts.filter((a) => a.year === +sel.year) : acts;
    sec.replaceChildren(...head, kpis,
      h("div", { class: "grid" }, timePanel(byYear, sel, dateParams)),
      h("div", { class: "grid", style: "margin-top:16px" }, topPanel));
  });
})(window);
