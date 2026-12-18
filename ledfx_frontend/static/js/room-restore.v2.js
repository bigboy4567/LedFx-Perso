/*
 * Local addition to the LedFx frontend: a button that puts back what a Room effect silenced.
 *
 * A Room effect lights the whole room, so the other virtuals of its devices (the keyboard's
 * own effect, the fans', the wall's...) are paused, each keeping its effect and settings. While
 * the server says some are (/api/room/restore), a button at the bottom right offers to put
 * them all back in one click: the Room effect stops and each virtual plays again.
 *
 * Nothing of the bundle is touched: the script adds its own button to the page.
 */
(function () {
  "use strict";
  // Milliseconds between two looks at what the server says, and how long the answer to a
  // click stays on the button
  var REFRESH = 4000;
  var ANSWER_FOR = 3000;
  var LABEL = "↩ Remettre mes effets";
  var button = null;
  var busy = false;

  function base() {
    var host = null;
    try {
      host = window.localStorage.getItem("ledfx-host");
    } catch (error) {
      host = null;
    }
    return (host || window.location.origin).replace(/\/+$/, "");
  }

  function ask(method) {
    return fetch(base() + "/api/room/restore", { method: method, cache: "no-store" }).then(function (answer) {
      return answer.json();
    });
  }

  function hide() {
    button.style.display = "none";
  }

  function show(paused) {
    var title =
      "Remettre " +
      paused
        .map(function (item) {
          return item.name + " : " + item.effect_name;
        })
        .join(" ; ");
    button.textContent = LABEL + " (" + paused.length + ")";
    button.title = title;
    button.setAttribute("aria-label", title);
    button.style.display = "block";
  }

  function look() {
    if (busy || document.hidden) return;
    ask("GET")
      .then(function (state) {
        var paused = state.paused || [];
        if (!paused.length) hide();
        else show(paused);
      })
      .catch(hide);
  }

  function answer(text) {
    button.textContent = text;
    setTimeout(function () {
      busy = false;
      button.disabled = false;
      look();
    }, ANSWER_FOR);
  }

  function restore() {
    if (busy) return;
    busy = true;
    button.disabled = true;
    button.textContent = "…";
    ask("POST")
      .then(function (done) {
        // (the server refuses in safe mode, for one: its words say why)
        if (done.status === "failed") return answer((done.payload && done.payload.reason) || "Échec");
        var back = (done.restored || []).length;
        var left = (done.skipped || []).length;
        if (!back) answer(left ? "Rien n'a pu être remis" : "Rien à remettre");
        else answer("✓ " + back + " remis" + (left ? " · " + left + " ignoré" + (left > 1 ? "s" : "") : ""));
      })
      .catch(function () {
        answer("Échec");
      });
  }

  function build() {
    button = document.createElement("button");
    button.style.cssText =
      "position:fixed;right:120px;bottom:16px;z-index:1450;display:none;height:44px;padding:0 16px;" +
      "border-radius:22px;border:1px solid rgba(255,255,255,0.25);background:rgba(28,28,32,0.92);color:#fff;" +
      "cursor:pointer;font-size:14px;font-family:inherit;box-shadow:0 2px 10px rgba(0,0,0,0.5);white-space:nowrap";
    // (its words are French already: the translator leaves them alone)
    button.setAttribute("data-no-i18n", "");
    button.addEventListener("click", restore);
    document.body.appendChild(button);
    look();
    setInterval(look, REFRESH);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", build);
  } else {
    build();
  }
})();
