/* State of a public consultation on a given day - same logic as state() in ivass_reg/notices.py, checked by
   tests/test_notices.py. Computed in the browser, so that it is right on the day the page is opened. */
(function (root) {
  "use strict";

  // open | closed (comments closed, no outcome published) | concluded; null for the other kinds
  function state(a, today) {
    if (a.kind !== "consultazione") return null;
    if (a.deadline && a.deadline >= today && !a.outcome) return "open";
    return a.outcome ? "concluded" : "closed";
  }

  function localToday() {
    const n = new Date();
    return `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, "0")}-${String(n.getDate()).padStart(2, "0")}`;
  }

  const api = { state, localToday };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Consultations = api;
})(typeof window !== "undefined" ? window : globalThis);
