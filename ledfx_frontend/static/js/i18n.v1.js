/*
 * Local addition to the LedFx frontend: the interface in French, from a file of its own.
 *
 * The built bundle has every word of the page written into it, in English, and no way to
 * change language. So the words are translated where they land: this script loads /i18n.json
 * (the texts of the page and their French), and puts the French in place of the English in
 * every text, tooltip and placeholder of the page, those that are there and those that React
 * draws later. A small FR / EN button at the bottom right switches back to the English (what
 * was replaced is kept, so nothing is lost), and the choice is remembered.
 *
 * i18n.json:
 *   language  the language of the translations ("fr")
 *   exact     { "English text": "Texte français" }, the whole text of a node of the page
 *   patterns  [{ "match": "regular expression", "replace": "with $1 for each group" }]
 *             for the texts that carry a number or a name
 *
 * ledfxI18n.missing() lists the texts the page showed that the file does not translate, to be
 * added to it.
 */
(function () {
  "use strict";
  var LANGUAGE_KEY = "ledfx-lang";
  var FILE = "/i18n.json";
  // The attributes that carry words the user reads
  var ATTRIBUTES = ["placeholder", "title", "aria-label", "alt"];
  // Where the words are not for translating: code, logs and the like; and what marks itself
  // (data-no-i18n) as having its words already, as the room simulator does
  var SKIP = { SCRIPT: 1, STYLE: 1, NOSCRIPT: 1, TEXTAREA: 1, CODE: 1, PRE: 1 };
  var MARK = "data-no-i18n";
  // How many untranslated texts are kept for missing()
  var KEEP = 5000;

  var table = null;
  var patterns = [];
  var wanted = "fr";
  var observer = null;
  // What each node held before it was translated: node -> { original, shown }; for an
  // element's attributes, element -> { attribute: { original, shown } }
  var texts = new WeakMap();
  var attributes = new WeakMap();
  var untranslated = {};
  var count = 0;
  var button = null;

  try {
    wanted = window.localStorage.getItem(LANGUAGE_KEY) || "fr";
  } catch (error) {
    wanted = "fr";
  }

  function translating() {
    return table !== null && wanted === table.language;
  }

  function clean(text) {
    return text.replace(/\s+/g, " ");
  }

  // The French of a text, or null when there is none: its words as they are, then the patterns
  function lookup(core) {
    var key = clean(core);
    if (Object.prototype.hasOwnProperty.call(table.exact, key)) return table.exact[key];
    for (var i = 0; i < patterns.length; i++) {
      if (patterns[i].re.test(key)) return key.replace(patterns[i].re, patterns[i].to);
    }
    return null;
  }

  // A text in French, with the white space round it as it was
  function translate(text) {
    var parts = /^(\s*)([\s\S]*?)(\s*)$/.exec(text);
    if (!parts[2] || table === null) return text;
    var found = lookup(parts[2]);
    if (found === null) {
      note(clean(parts[2]));
      return text;
    }
    return parts[1] + found + parts[3];
  }

  // Remember a text that has no translation (if it looks like words)
  function note(core) {
    if (count >= KEEP || untranslated[core] || !/[A-Za-z]{2}/.test(core)) return;
    if (/^[\w./:#@%-]+$/.test(core) && !/[A-Z]/.test(core.charAt(0))) return;
    untranslated[core] = true;
    count += 1;
  }

  function rewrite(node) {
    var record = texts.get(node);
    var current = node.nodeValue;
    // Written over by the page since: a new text, whose original is what is there now
    if (record && current !== record.shown) record = null;
    var original = record ? record.original : current;
    var shown = translating() ? translate(original) : original;
    if (shown !== current) node.nodeValue = shown;
    if (shown !== original) texts.set(node, { original: original, shown: shown });
    else texts.delete(node);
  }

  function rewriteAttributes(element) {
    var held = attributes.get(element) || {};
    ATTRIBUTES.forEach(function (name) {
      var current = element.getAttribute(name);
      if (current === null) {
        delete held[name];
        return;
      }
      var record = held[name];
      if (record && current !== record.shown) record = null;
      var original = record ? record.original : current;
      var shown = translating() ? translate(original) : original;
      if (shown !== current) element.setAttribute(name, shown);
      if (shown !== original) held[name] = { original: original, shown: shown };
      else delete held[name];
    });
    attributes.set(element, held);
  }

  // Whether a node is where words are left alone: itself or something it is in
  function skipped(node) {
    for (var element = node.nodeType === 1 ? node : node.parentNode; element && element.nodeType === 1; element = element.parentNode) {
      if (SKIP[element.nodeName] || (element.hasAttribute && element.hasAttribute(MARK))) return true;
    }
    return false;
  }

  function descend(node) {
    if (node.nodeType === 3) {
      rewrite(node);
    } else if (node.nodeType === 1) {
      if (SKIP[node.nodeName] || node.hasAttribute(MARK)) return;
      rewriteAttributes(node);
      for (var child = node.firstChild; child; child = child.nextSibling) descend(child);
    }
  }

  function walk(node) {
    if (!skipped(node)) descend(node);
  }

  function changed(records) {
    records.forEach(function (record) {
      if (record.type === "childList") {
        for (var i = 0; i < record.addedNodes.length; i++) walk(record.addedNodes[i]);
      } else if (record.type === "characterData") {
        if (!skipped(record.target)) rewrite(record.target);
      } else if (record.type === "attributes") {
        if (!skipped(record.target)) rewriteAttributes(record.target);
      }
    });
  }

  function look() {
    if (!document.body) return;
    if (observer) observer.disconnect();
    walk(document.body);
    if (window.MutationObserver) {
      observer = observer || new MutationObserver(changed);
      observer.observe(document.body, {
        childList: true,
        subtree: true,
        characterData: true,
        attributes: true,
        attributeFilter: ATTRIBUTES,
      });
    }
    label();
  }

  function label() {
    if (!button) return;
    button.textContent = translating() ? "FR" : "EN";
    button.title = translating() ? "Interface en français (cliquer pour l'anglais)" : "Interface in English (click for French)";
    button.setAttribute("aria-label", button.title);
  }

  function setLanguage(language) {
    wanted = language;
    try {
      window.localStorage.setItem(LANGUAGE_KEY, language);
    } catch (error) {
      // The choice lasts until the page closes
    }
    look();
    return wanted;
  }

  function load(data) {
    if (!data || typeof data.exact !== "object" || !data.language) return false;
    patterns = [];
    (data.patterns || []).forEach(function (pattern) {
      try {
        patterns.push({ re: new RegExp(pattern.match), to: pattern.replace });
      } catch (error) {
        // A pattern that is no regular expression is left out
      }
    });
    table = { language: data.language, exact: data.exact };
    look();
    return true;
  }

  function build() {
    button = document.createElement("button");
    button.setAttribute(MARK, "");
    button.style.cssText =
      "position:fixed;right:68px;bottom:16px;z-index:1450;width:44px;height:44px;border-radius:50%;" +
      "border:1px solid rgba(255,255,255,0.25);color:#fff;cursor:pointer;font-size:13px;font-weight:600;" +
      "box-shadow:0 2px 10px rgba(0,0,0,0.5);padding:0;background:rgba(28,28,32,0.92)";
    button.addEventListener("click", function () {
      setLanguage(translating() ? "en" : table ? table.language : "fr");
    });
    document.body.appendChild(button);
    label();
  }

  function start() {
    build();
    fetch(FILE, { cache: "no-cache" })
      .then(function (answer) {
        return answer.json();
      })
      .then(load)
      .catch(function () {
        // Without the file the page stays as it is
      });
  }

  window.ledfxI18n = {
    language: function () {
      return translating() && table ? table.language : "en";
    },
    setLanguage: setLanguage,
    toggle: function () {
      return setLanguage(translating() ? "en" : table ? table.language : "fr");
    },
    translate: translate,
    load: load,
    missing: function () {
      return Object.keys(untranslated).sort();
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
