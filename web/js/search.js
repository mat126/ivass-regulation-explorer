/* Search over the acts (BM25 on Italian text) - same logic as ivass_reg/search.py, checked by
   tests/test_search_parity.py. Classic script (no modules): the page also works from disk. */
(function (root) {
  "use strict";

  const TOKEN_RE = /[a-z0-9]+/g;
  const STOPWORDS = new Set((
    "a ad al allo alla ai agli alle anche che chi con col come da dal dallo dalla dai dagli dalle dei degli " +
    "del dell della delle dello di e ed gli i il in la le lo ma ne nei negli nel nell nella nelle nello non " +
    "o od per piu po quale quali quella quelle quelli quello questa queste questi questo se si sia sono " +
    "su sul sull sulla sulle sullo sui sugli tra fra un una uno l d dall all n art").split(" "));
  const ID_RE = /^\s*(?:(reg|regolamento|provv|provvedimento|consultazione)\.?\s*)?(?:(ivass|isvap)\s*)?(?:n\.?\s*)?(\d{1,4})(?:\s*\/\s*(\d{4}))?\s*$/i;

  const NOTICE_WEIGHT = 0.45;     // consultations and letters rank below the acts on the same words

  function fold(text) { return (text || "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase(); }
  function stem(t) { return t.length > 4 && "aeio".includes(t[t.length - 1]) ? t.slice(0, -1) : t; }
  function tokenize(text) {
    const out = [];
    for (const m of fold(text).matchAll(TOKEN_RE)) if (!STOPWORDS.has(m[0])) out.push(stem(m[0]));
    return out;
  }
  // text of the PDF excerpts that is searched too (same as excerpt_text in ivass_reg/search.py)
  function excerptText(a) {
    const ex = a.excerpt || {};
    if (ex.status !== "ok") return "";
    const parts = [(ex.scope && ex.scope.text) || "", ...(ex.purpose || []),
                   (ex.operative && ex.operative.text) || "", ...(ex.articles || []).map((x) => x.title)];
    return parts.filter(Boolean).join("\n");
  }

  function docText(a) {
    if (a.label) return `${a.label} ${a.authority} ${a.year || ""}\n${a.title || ""}\n${a.summary || ""}`;   // consultations and letters
    const kind = a.kind === "regolamento" ? "regolamento" : "provvedimento";
    const expl = (a.explanation && a.explanation.it) || "";
    return `${kind} ${a.authority} ${a.number} ${a.year || ""}\n${a.title || ""}\n${expl}\n${excerptText(a)}`;
  }

  class BM25 {
    constructor(corpusTokens, { k1 = 1.5, b = 0.75, epsilon = 0.25 } = {}) {
      this.k1 = k1; this.b = b; this.N = corpusTokens.length;
      this.docLen = new Float64Array(this.N); this.postings = new Map();
      let total = 0;
      corpusTokens.forEach((toks, d) => {
        this.docLen[d] = toks.length; total += toks.length;
        const tf = new Map();
        for (const t of toks) tf.set(t, (tf.get(t) || 0) + 1);
        for (const [t, f] of tf) { if (!this.postings.has(t)) this.postings.set(t, []); this.postings.get(t).push([d, f]); }
      });
      this.avgdl = this.N ? total / this.N : 0;
      this.idf = new Map();
      let idfSum = 0; const negative = [];
      for (const [t, list] of this.postings) {
        const n = list.length;
        const idf = Math.log(this.N - n + 0.5) - Math.log(n + 0.5);
        this.idf.set(t, idf); idfSum += idf; if (idf < 0) negative.push(t);
      }
      const eps = this.idf.size ? epsilon * (idfSum / this.idf.size) : 0;
      for (const t of negative) this.idf.set(t, eps);
    }
    scores(queryTokens) {
      const s = new Float64Array(this.N);
      for (const q of queryTokens) {
        const list = this.postings.get(q);
        if (!list) continue;
        const idf = this.idf.get(q);
        for (const [d, f] of list) {
          const denom = f + this.k1 * (1 - this.b + (this.b * this.docLen[d]) / this.avgdl);
          s[d] += idf * ((f * (this.k1 + 1)) / denom);
        }
      }
      return s;
    }
  }

  function rank(scores, n) {
    const idx = [];
    for (let i = 0; i < scores.length; i++) if (scores[i] > 0) idx.push(i);
    idx.sort((a, b) => scores[b] - scores[a] || a - b);
    return n == null ? idx : idx.slice(0, n);
  }

  const KINDS = { reg: "regolamento", regolamento: "regolamento", provv: "provvedimento", provvedimento: "provvedimento", consultazione: "consultazione" };

  class ActSearch {
    constructor(acts, opts) { this.acts = acts; this.bm25 = new BM25(acts.map((a) => tokenize(docText(a))), opts); }
    parseId(query) {
      const m = (query || "").match(ID_RE);
      if (!m) return null;
      return { kind: KINDS[(m[1] || "").toLowerCase()] || null, authority: m[2] ? m[2].toUpperCase() : null,
               number: parseInt(m[3], 10), year: m[4] ? parseInt(m[4], 10) : null };
    }
    search(query) {
      const p = this.parseId(query);
      if (p) {
        const hits = [];
        this.acts.forEach((a, i) => {
          if (a.number === p.number && (!p.kind || a.kind === p.kind) && (!p.authority || a.authority === p.authority)
              && (!p.year || (a.number_year || a.year) === p.year)) hits.push(i);
        });
        if (hits.length) return { indices: hits, idMatch: true };
      }
      const scores = this.bm25.scores(tokenize(query));
      this.acts.forEach((a, i) => { if (a.label) scores[i] *= NOTICE_WEIGHT; });
      return { indices: rank(scores), idMatch: false };
    }
  }

  const api = { fold, stem, tokenize, docText, excerptText, BM25, rank, ActSearch, STOPWORDS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.IvassSearch = api;
})(typeof window !== "undefined" ? window : globalThis);
