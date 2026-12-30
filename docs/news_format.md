# `novita.js`: news shared by the tools

Each tool writes a small classic script next to its data (`web/assets/data/novita.js`), so that one
page of the shared folder can list the latest news of all the tools, also when opened from disk.

```js
(window.NOVITA = window.NOVITA || {})["eurlex"] = {
  "source": "eurlex",               // eiopa_qa | ivass | eurlex
  "label": "EUR-Lex",
  "version": 1,
  "updated": "2026-12-30",          // date of the data
  "items": [{
    "date": "2026-12-10",           // publication (EUR-Lex), answer (EIOPA) or act (IVASS); for "modified", the day it was noticed
    "type": "new",                  // new | modified
    "kind": "Regolamento delegato",
    "ref": "Reg. delegato (UE) 2026/2736",
    "about": "ITS 2023/894 (reporting)",   // optional: what the item refers to (EIOPA)
    "title": "...",                 // EIOPA: beginning of the question, in English
    "topic": "group_solvency",      // topic id
    "anchor": "#act/32026R2736",    // to append to the page of the tool
    "url": "https://eur-lex.europa.eu/..."
  }]
};
```

At most 30 items, newest first. The same text is kept in the three repositories (EIOPA QA Explorer,
IVASS Regulation Explorer, EUR-Lex Solvency II Monitor): change it in all of them.
