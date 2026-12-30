/* Filter state of the catalogue, matching and facet counts; state <-> address (#explorer?...). */
(function (root) {
  "use strict";

  const SET_KEYS = ["kind", "state", "authority", "topic"];

  function emptyState() {
    return { q: "", sort: "newest", page: 1, kind: new Set(), state: new Set(), authority: new Set(), topic: new Set(),
             primaryOnly: false, year: "", month: "", cap: "", review: false, amending: false, hideRepealed: false };
  }

  const FACET_VALUES = {
    kind: (a) => [a.kind],
    state: (a) => (a._state ? [a._state] : []),              // only consultations have one
    authority: (a) => [a.authority],
    topic: (a, s) => (s.primaryOnly ? [a.primary_topic] : [a.primary_topic, ...(a.secondary_topics || [])]),
  };

  function capArticles(a) { return (a.excerpt && a.excerpt.cap_articles) || []; }

  function isRepealed(a) { return !!((a.repealed_by && a.repealed_by.length) || (a.repealed_by_unresolved && a.repealed_by_unresolved.length)); }

  function passes(a, s, skip) {
    for (const k of SET_KEYS) {
      if (k === skip || !s[k].size) continue;
      if (!FACET_VALUES[k](a, s).some((v) => s[k].has(v))) return false;
    }
    if (skip !== "year" && s.year && a.year !== +s.year) return false;
    if (skip !== "month" && s.month && a.month !== +s.month) return false;
    if (skip !== "cap" && s.cap && !capArticles(a).includes(s.cap)) return false;
    if (s.review && !a.review_required) return false;
    if (s.amending && !(a.amends && a.amends.length)) return false;
    if (s.hideRepealed && isRepealed(a)) return false;
    return true;
  }

  function facetCounts(acts, candidates, s) {
    const out = {};
    for (const k of SET_KEYS) {
      const c = new Map();
      for (const i of candidates) {
        const a = acts[i];
        if (!passes(a, s, k)) continue;
        for (const v of new Set(FACET_VALUES[k](a, s))) c.set(v, (c.get(v) || 0) + 1);
      }
      out[k] = c;
    }
    return out;
  }

  function activeCount(s) {
    let n = 0;
    for (const k of SET_KEYS) n += s[k].size;
    for (const k of ["year", "month", "cap", "review", "amending", "hideRepealed"]) if (s[k]) n++;
    return n;
  }

  function toParams(s) {
    const p = new URLSearchParams();
    if (s.q) p.set("q", s.q);
    if (s.sort !== "newest") p.set("sort", s.sort);
    if (s.page > 1) p.set("page", s.page);
    for (const k of SET_KEYS) if (s[k].size) p.set(k, [...s[k]].join("|"));
    for (const k of ["year", "month", "cap"]) if (s[k]) p.set(k, s[k]);
    for (const k of ["primaryOnly", "review", "amending", "hideRepealed"]) if (s[k]) p.set(k, "1");
    return p.toString();
  }

  function fromParams(str) {
    const s = emptyState();
    const p = new URLSearchParams(str || "");
    s.q = p.get("q") || "";
    s.sort = p.get("sort") || (s.q ? "relevance" : "newest");
    s.page = Math.max(1, parseInt(p.get("page") || "1", 10) || 1);
    for (const k of SET_KEYS) if (p.get(k)) s[k] = new Set(p.get(k).split("|").filter(Boolean));
    for (const k of ["year", "month", "cap"]) s[k] = p.get(k) || "";
    for (const k of ["primaryOnly", "review", "amending", "hideRepealed"]) s[k] = p.get(k) === "1";
    return s;
  }

  root.ActFilters = { SET_KEYS, emptyState, passes, facetCounts, activeCount, toParams, fromParams, isRepealed, capArticles };
})(window);
