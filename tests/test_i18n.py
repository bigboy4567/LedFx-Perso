"""The interface in French: the translator the page runs, and the file of texts it reads."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parent.parent / "ledfx_frontend"
SCRIPT = FRONTEND / "static" / "js" / "i18n.v1.js"
TEXTS = FRONTEND / "i18n.json"
STATIC = FRONTEND / "static"

node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="node is not installed")

# A page that is just enough of one: nodes with their parents and attributes, the observer of the
# changes made to it (which the test fires by hand), the fetch of the file and the storage
DRIVER = r"""
const fs = require("fs");
const vm = require("vm");
// (the file of texts is too long to be an argument of the command: it is read from a file)
const table = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const stored = JSON.parse(process.argv[3] || "{}");
const calls = { fetched: [], observed: [], storage: stored };
let observerCallback = null;
function text(value) {
  const node = { nodeType: 3, nodeValue: value, parentNode: null, nextSibling: null, firstChild: null };
  return node;
}
function element(name, attrs) {
  const el = {
    nodeType: 1, nodeName: name.toUpperCase(), parentNode: null, nextSibling: null, firstChild: null,
    attrs: Object.assign({}, attrs || {}), kids: [],
    getAttribute(key) { return key in el.attrs ? el.attrs[key] : null; },
    setAttribute(key, value) { el.attrs[key] = String(value); },
    hasAttribute(key) { return key in el.attrs; },
    addEventListener(type, fn) { el.listener = fn; },
    appendChild(child) {
      child.parentNode = el;
      if (el.kids.length) el.kids[el.kids.length - 1].nextSibling = child;
      else el.firstChild = child;
      el.kids.push(child);
      return child;
    },
    style: {},
  };
  Object.defineProperty(el, "textContent", {
    get() { return el.kids.map((k) => k.nodeValue || "").join(""); },
    set(value) { el.kids = []; el.firstChild = null; el.appendChild(text(value)); },
  });
  return el;
}
const body = element("body");
const sandbox = {
  console, Object, JSON, RegExp, Promise, Array, String,
  document: { readyState: "complete", body, createElement: element, addEventListener() {} },
  fetch: (url, options) => {
    calls.fetched.push(url);
    if (process.argv[4] === "offline") return Promise.reject(new Error("down"));
    return Promise.resolve({ json: () => Promise.resolve(table) });
  },
  MutationObserver: function (callback) {
    observerCallback = callback;
    this.observe = (target, options) => calls.observed.push(options);
    this.disconnect = () => {};
  },
  localStorage: {
    getItem: (key) => (key in calls.storage ? calls.storage[key] : null),
    setItem: (key, value) => { calls.storage[key] = String(value); },
  },
};
sandbox.window = sandbox;
vm.createContext(sandbox);
const settle = () => new Promise((resolve) => setImmediate(resolve));
// a node of the page: p("Hello") is <p>Hello</p>, in the body
function p(value, attrs, parent) {
  const el = element("p", attrs);
  if (value !== null && value !== undefined) el.appendChild(text(value));
  (parent || body).appendChild(el);
  return el;
}
function fire(records) { observerCallback(records); }
async function start() {
  vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), sandbox);
  await settle(); await settle();
}
(async () => {
"""


def run_page(
    script: str, table: dict, storage: dict | None = None, offline: bool = False
) -> dict:
    program = DRIVER + textwrap.indent(textwrap.dedent(script), "  ") + "\n})();\n"
    table_file = Path(tempfile.mkdtemp()) / "table.json"
    table_file.write_text(json.dumps(table), encoding="utf-8")
    result = subprocess.run(
        [
            str(node),
            "-e",
            program,
            str(SCRIPT),
            str(table_file),
            json.dumps(storage or {}),
            "offline" if offline else "online",
        ],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    return json.loads(result.stdout)


TABLE = {
    "language": "fr",
    "exact": {
        "Devices": "Appareils",
        "Add Device": "Ajouter un appareil",
        "Settings": "Paramètres",
        "Search": "Rechercher",
        "Close": "Fermer",
    },
    "patterns": [
        {"match": "^Pixels: (\\d+)$", "replace": "Pixels : $1"},
        {"match": "^(\\d+) virtuals?$", "replace": "$1 virtuel(s)"},
        {"match": "([", "replace": "never used: not a regular expression"},
    ],
}


@needs_node
def test_a_text_is_put_in_french_with_the_white_space_round_it_kept() -> None:
    out = run_page(
        """
        const a = p("  Devices\\n  ");
        const b = p("Add\\n      Device");
        await start();
        console.log(JSON.stringify({ a: a.kids[0].nodeValue, b: b.kids[0].nodeValue }));
        """,
        TABLE,
    )
    assert out == {"a": "  Appareils\n  ", "b": "Ajouter un appareil"}


@needs_node
def test_a_text_with_no_translation_is_left_alone_and_listed() -> None:
    out = run_page(
        """
        const known = p("Devices");
        const unknown = p("Brightness of strip");
        const number = p("150");
        const symbol = p("—");
        const id = p("led-du-mur");
        await start();
        console.log(JSON.stringify({
          unknown: unknown.kids[0].nodeValue, missing: sandbox.ledfxI18n.missing(),
        }));
        """,
        TABLE,
    )
    assert out["unknown"] == "Brightness of strip"
    assert out["missing"] == ["Brightness of strip"]


@needs_node
def test_the_tooltips_and_placeholders_are_translated_and_nothing_else_of_an_element() -> (
    None
):
    out = run_page(
        """
        const el = p("Close", { placeholder: "Search", title: "Settings", "aria-label": "Devices", alt: "Close",
                              class: "Search", value: "Search", "data-x": "Devices" });
        await start();
        console.log(JSON.stringify(el.attrs));
        """,
        TABLE,
    )
    assert out == {
        "placeholder": "Rechercher",
        "title": "Paramètres",
        "aria-label": "Appareils",
        "alt": "Fermer",
        "class": "Search",
        "value": "Search",
        "data-x": "Devices",
    }


@needs_node
def test_a_text_with_a_number_in_it_is_translated_by_a_pattern() -> None:
    out = run_page(
        """
        const a = p("Pixels: 150");
        const b = p("3 virtuals");
        const c = p("1 virtual");
        const d = p("Pixels: many");
        await start();
        console.log(JSON.stringify([a, b, c, d].map((e) => e.kids[0].nodeValue)));
        """,
        TABLE,
    )
    # (the pattern that is no regular expression is left out, the others work)
    assert out == ["Pixels : 150", "3 virtuel(s)", "1 virtuel(s)", "Pixels: many"]


@needs_node
def test_code_logs_and_what_marks_itself_are_left_alone() -> None:
    out = run_page(
        """
        const code = element("code"); code.appendChild(text("Devices")); body.appendChild(code);
        const pre = element("pre"); pre.appendChild(text("Devices")); body.appendChild(pre);
        const area = element("textarea"); area.appendChild(text("Devices")); body.appendChild(area);
        const marked = element("div", { "data-no-i18n": "" });
        const inner = p("Devices", { title: "Devices" }, marked);
        body.appendChild(marked);
        const plain = p("Devices");
        await start();
        console.log(JSON.stringify({
          code: code.kids[0].nodeValue, pre: pre.kids[0].nodeValue, area: area.kids[0].nodeValue,
          inner: inner.kids[0].nodeValue, title: inner.attrs.title, plain: plain.kids[0].nodeValue,
        }));
        """,
        TABLE,
    )
    assert out == {
        "code": "Devices",
        "pre": "Devices",
        "area": "Devices",
        "inner": "Devices",
        "title": "Devices",
        "plain": "Appareils",
    }


@needs_node
def test_what_marks_itself_is_left_alone_when_it_changes_later_too() -> None:
    out = run_page(
        """
        const marked = element("div", { "data-no-i18n": "" });
        const status = p("Devices", {}, marked);
        body.appendChild(marked);
        await start();
        // Words put in it later, a new node and a text written over
        const added = p("Settings", {}, marked);
        fire([{ type: "childList", addedNodes: [added], target: marked }]);
        status.kids[0].nodeValue = "Close";
        fire([{ type: "characterData", target: status.kids[0] }]);
        added.setAttribute("title", "Search");
        fire([{ type: "attributes", target: added, attributeName: "title" }]);
        console.log(JSON.stringify({ added: added.kids[0].nodeValue, status: status.kids[0].nodeValue, title: added.attrs.title }));
        """,
        TABLE,
    )
    assert out == {"added": "Settings", "status": "Close", "title": "Search"}


@needs_node
def test_what_the_page_draws_later_is_translated_too() -> None:
    out = run_page(
        """
        await start();
        const late = p("Settings");
        fire([{ type: "childList", addedNodes: [late], target: body }]);
        // A text the page writes over (React putting another English text in the node)
        const live = p("Devices");
        fire([{ type: "childList", addedNodes: [live], target: body }]);
        const before = live.kids[0].nodeValue;
        live.kids[0].nodeValue = "Close";
        fire([{ type: "characterData", target: live.kids[0] }]);
        // An attribute written later
        late.setAttribute("title", "Search");
        fire([{ type: "attributes", target: late, attributeName: "title" }]);
        console.log(JSON.stringify({ late: late.kids[0].nodeValue, before, after: live.kids[0].nodeValue, title: late.attrs.title,
          watched: sandbox.document.body !== null, options: calls.observed[0] }));
        """,
        TABLE,
    )
    assert out["late"] == "Paramètres"
    assert (out["before"], out["after"]) == ("Appareils", "Fermer")
    assert out["title"] == "Rechercher"
    assert (
        out["options"]["subtree"]
        and out["options"]["childList"]
        and out["options"]["characterData"]
    )
    assert sorted(out["options"]["attributeFilter"]) == [
        "alt",
        "aria-label",
        "placeholder",
        "title",
    ]


@needs_node
def test_our_own_writes_do_not_start_it_over() -> None:
    out = run_page(
        """
        const node = p("Devices");
        await start();
        const writes = [];
        let value = node.kids[0].nodeValue;
        Object.defineProperty(node.kids[0], "nodeValue", {
          get() { return value; },
          set(next) { writes.push(next); value = next; },
        });
        // The observer is told of the change our own write made: nothing more is written
        for (let i = 0; i < 3; i++) fire([{ type: "characterData", target: node.kids[0] }]);
        console.log(JSON.stringify({ writes, value }));
        """,
        TABLE,
    )
    assert out == {"writes": [], "value": "Appareils"}


@needs_node
def test_the_english_comes_back_exactly_and_the_french_again() -> None:
    out = run_page(
        """
        const a = p("  Devices\\n");
        const b = p("Not in the file");
        const c = p("Close", { title: "Settings" });
        await start();
        const french = [a.kids[0].nodeValue, c.kids[0].nodeValue, c.attrs.title];
        const toggled = sandbox.ledfxI18n.toggle();
        const english = [a.kids[0].nodeValue, b.kids[0].nodeValue, c.kids[0].nodeValue, c.attrs.title];
        const language = sandbox.ledfxI18n.language();
        const back = sandbox.ledfxI18n.toggle();
        console.log(JSON.stringify({ french, toggled, english, language, back, again: a.kids[0].nodeValue, stored: calls.storage["ledfx-lang"] }));
        """,
        TABLE,
    )
    assert out["french"] == ["  Appareils\n", "Fermer", "Paramètres"]
    assert out["toggled"] == "en"
    assert out["english"] == ["  Devices\n", "Not in the file", "Close", "Settings"]
    assert out["language"] == "en"
    assert out["back"] == "fr"
    assert out["again"] == "  Appareils\n"
    assert out["stored"] == "fr"


@needs_node
def test_a_text_the_page_changes_while_in_english_is_the_new_english_when_french_returns() -> (
    None
):
    out = run_page(
        """
        const node = p("Devices");
        await start();
        sandbox.ledfxI18n.setLanguage("en");
        node.kids[0].nodeValue = "Settings";
        fire([{ type: "characterData", target: node.kids[0] }]);
        const english = node.kids[0].nodeValue;
        sandbox.ledfxI18n.setLanguage("fr");
        console.log(JSON.stringify({ english, french: node.kids[0].nodeValue }));
        """,
        TABLE,
    )
    assert out == {"english": "Settings", "french": "Paramètres"}


@needs_node
def test_the_language_chosen_last_time_is_the_one_the_page_starts_in() -> None:
    out = run_page(
        """
        const node = p("Devices");
        await start();
        console.log(JSON.stringify({ text: node.kids[0].nodeValue, language: sandbox.ledfxI18n.language() }));
        """,
        TABLE,
        storage={"ledfx-lang": "en"},
    )
    assert out == {"text": "Devices", "language": "en"}


@needs_node
def test_the_button_says_the_language_and_is_not_translated_itself() -> None:
    out = run_page(
        """
        await start();
        const button = body.kids.find((k) => k.nodeName === "BUTTON");
        const first = button.textContent;
        button.listener();
        const second = button.textContent;
        console.log(JSON.stringify({ first, second, missing: sandbox.ledfxI18n.missing(), marked: button.hasAttribute("data-no-i18n") }));
        """,
        TABLE,
    )
    assert out == {"first": "FR", "second": "EN", "missing": [], "marked": True}


@needs_node
def test_without_the_file_or_with_a_wrong_one_the_page_is_left_as_it_is() -> None:
    page = """
        const node = p("Devices");
        await start();
        console.log(JSON.stringify({ text: node.kids[0].nodeValue, language: sandbox.ledfxI18n.language() }));
        """
    assert run_page(page, TABLE, offline=True) == {"text": "Devices", "language": "en"}
    for wrong in (
        {},
        {"language": "fr"},
        {"language": "fr", "exact": "no"},
        {"exact": {"Devices": "x"}},
    ):
        assert run_page(page, wrong) == {"text": "Devices", "language": "en"}


@needs_node
def test_the_file_is_read_from_where_the_server_serves_it() -> None:
    out = run_page(
        """
        await start();
        console.log(JSON.stringify(calls.fetched));
        """,
        TABLE,
    )
    assert out == ["/i18n.json"]


@needs_node
def test_the_script_is_valid_javascript() -> None:
    subprocess.run([str(node), "--check", str(SCRIPT)], check=True, capture_output=True)


# ---- the page and the server -------------------------------------------------------------


def test_the_page_loads_the_translator_before_the_bundle_and_the_worker_keeps_it() -> (
    None
):
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")
    sources = re.findall(r'<script defer="defer" src="([^"]+)"', page)
    assert "/static/js/i18n.v1.js" in sources
    bundle = next(
        source for source in sources if re.search(r"main\..*custom\d+\.js", source)
    )
    assert sources.index("/static/js/i18n.v1.js") < sources.index(bundle)
    worker = (FRONTEND / "service-worker.js").read_text(encoding="utf-8")
    assert "{'revision':null,'url':'/static/js/i18n.v1.js'}" in worker
    assert SCRIPT.is_file()


async def test_the_server_serves_the_texts_and_asks_to_have_them_read_again() -> None:
    from ledfx.http_manager import HttpServer

    response = await HttpServer.i18n(None, None)  # type: ignore[arg-type]
    assert response.status == 200
    assert Path(str(response._path)).resolve() == TEXTS.resolve()
    assert response.headers["Cache-Control"] == "no-cache"


# ---- the texts ---------------------------------------------------------------------------


def texts() -> dict:
    return json.loads(TEXTS.read_text(encoding="utf-8"))


def test_the_file_of_texts_is_what_the_translator_reads() -> None:
    data = texts()
    assert data["language"] == "fr"
    assert isinstance(data["exact"], dict)
    assert isinstance(data["patterns"], list)
    assert set(data) <= {"language", "name", "exact", "patterns"}


@needs_node
def test_the_translator_can_load_the_real_file() -> None:
    out = run_page(
        """
        const node = p("Devices");
        await start();
        console.log(JSON.stringify({ language: sandbox.ledfxI18n.language(), loaded: sandbox.ledfxI18n.load(table) }));
        """,
        texts(),
    )
    assert out == {"language": "fr", "loaded": True}


def test_every_text_has_a_translation_that_is_another_text() -> None:
    exact = texts()["exact"]
    for english, french in exact.items():
        assert isinstance(english, str) and isinstance(french, str)
        assert english == english.strip() and french == french.strip(), english
        assert english and french, english
        assert "  " not in english and "\n" not in english, english
    # (a few words are the same in both languages; they stay as they are on the page)


def test_a_translation_keeps_the_numbers_and_names_of_the_text_it_replaces() -> None:
    for english, french in texts()["exact"].items():
        for token in re.findall(r"\{\{?\w+\}?\}|%[sd]|\$\{\w+\}", english):
            assert token in french, f"{english!r} -> {french!r} loses {token}"


@needs_node
def test_the_patterns_are_all_regular_expressions_and_name_the_groups_they_use() -> (
    None
):
    patterns = texts()["patterns"]
    for pattern in patterns:
        assert set(pattern) == {"match", "replace"}
        assert re.compile(pattern["match"]) is not None
        groups = re.compile(pattern["match"]).groups
        used = {int(n) for n in re.findall(r"\$(\d)", pattern["replace"])}
        assert used <= set(range(1, groups + 1)), pattern


# Texts the page puts together from pieces or from the name of a setting, so that no source
# holds them whole
BUILT_BY_THE_PAGE = {
    "DDP Config",
    "Detailed Dashboard",
    "Disable Blender Automagic",
    "Hide Graph",
    "No Integrations yet",
    "No Scenes yet",
    "Show Audio Graph",
    "Show Copy To",
    "Show Effect Filter",
    "Show Effect Grid",
    "Show Frequencies",
    "Show Hex-Input in GradientPicker",
    "Show Transitions",
    "Start Setup Assistant ?",
    "UDP Config",
    "You can add your first Integration using the plus button",
    "You can add your first Scene using the plus button",
}


def escaped(text: str) -> str:
    """The text as a script writes the letters outside ASCII (backslash, u and four digits)."""
    backslash = chr(92)
    return "".join(c if ord(c) < 128 else f"{backslash}u{ord(c):04x}" for c in text)


def test_every_text_is_one_the_page_or_the_server_can_show() -> None:
    """A text that is nowhere any more (the bundle changed, a typo) would translate nothing.
    The label of a setting is the name of the setting with capitals ("Flash Length" for
    flash_length), so it counts when the name is in the code."""
    exact = texts()["exact"]
    if not exact:
        pytest.skip("no texts yet")
    page = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in sorted(FRONTEND.rglob("*.js"))
    )
    server = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in sorted(
            (Path(__file__).resolve().parent.parent / "ledfx").rglob("*.py")
        )
    )
    # (the server writes long descriptions over several lines of the file)
    squeezed = re.sub(r'"\s*\n\s*"', "", server)

    def known(text: str) -> bool:
        if text in BUILT_BY_THE_PAGE:
            return True
        if text in page or escaped(text) in page or text in server or text in squeezed:
            return True
        name = text.lower().replace(" ", "_").replace("-", "_")
        return name in server or name in page

    unknown = [text for text in exact if not known(text)]
    assert not unknown, f"{len(unknown)} texts are nowhere: {unknown[:8]}"


def test_the_texts_the_page_builds_itself_are_still_in_the_file() -> None:
    assert BUILT_BY_THE_PAGE <= set(texts()["exact"])
