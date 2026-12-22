/* What's new: acts added at each update of the catalogue, newest first. */
(function (root) {
  "use strict";
  const App = root.App;
  const { h } = App;
  const { t, fmtNum, fmtDate } = root.I18N;

  function actRow(a) {
    return h("div", { class: "change" },
      h("div", { class: "card-top" },
        h("span", { class: "badge " + (a.kind === "regolamento" ? "kind-reg" : "kind-provv"), text: App.kindLabel(a.kind) }),
        h("a", { class: "qa-id", href: "#act/" + encodeURIComponent(a.key) }, App.actLabel(a)),
        h("span", { text: fmtDate(a.date) }),
        h("span", { class: "topic-chip", text: App.topicLabel(a.primary_topic) }),
        App.safeUrl(a.url) ? h("a", { href: a.url, target: "_blank", rel: "noopener" }, t("open_ivass") + " ↗") : null),
      h("div", { class: "card-title", text: a.title }),
      a.explanation ? h("div", { class: "small muted", text: root.I18N.getLang() === "it" ? a.explanation.it : a.explanation.en }) : null);
  }

  App.registerView("monitor", (sec) => {
    const runs = (App.data.meta.history || []).slice().reverse();
    const blocks = runs.map((r) => {
      const acts = (r.new || []).map((k) => App.byKey.get(k)).filter(Boolean)
        .sort((a, b) => (b.date || "").localeCompare(a.date || ""));
      const first = r.mode === "full" && acts.length > 30;
      return h("div", { class: "panel", style: "margin-bottom:14px" },
        h("h2", null, t("mon_run", { date: fmtDate(r.run_at.slice(0, 10)) }), " · ",
          first ? t("mon_first", { n: fmtNum(r.acts_total) }) : (acts.length ? t("mon_new", { n: fmtNum(acts.length) }) : t("mon_none"))),
        first ? null : h("div", { class: "change-list" }, acts.map(actRow)));
    });
    const recent = App.acts.slice().sort((a, b) => (b.date || "").localeCompare(a.date || "")).slice(0, 10);
    sec.replaceChildren(
      h("h1", { text: t("mon_title") }),
      h("p", { class: "lead", text: t("mon_lead") }),
      ...blocks,
      h("div", { class: "panel" }, h("h2", { text: t("mon_recent") }), h("div", { class: "change-list" }, recent.map(actRow))));
  });
})(window);
