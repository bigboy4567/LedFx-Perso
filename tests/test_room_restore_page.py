"""The page's button that puts back what the devices played before a Room effect."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parent.parent / "ledfx_frontend"
SCRIPT = FRONTEND / "static" / "js" / "room-restore.v2.js"
node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="node is not installed")

# A fake page: a body that takes the button, a fetch that answers from calls.answers, timers
# that run when the test says so
DRIVER = r"""
const fs = require("fs");
const vm = require("vm");
const calls = { requests: [], timers: [], listeners: [], storage: {}, now: 1000000000000 };
function element(tag) {
  const el = {
    tag, style: {}, children: [], attrs: {}, listeners: {}, textContent: "", title: "", disabled: false,
    appendChild(child) { el.children.push(child); },
    setAttribute(key, value) { el.attrs[key] = value; },
    addEventListener(type, fn) { el.listeners[type] = fn; },
    click() { if (!el.disabled) el.listeners.click(); },
  };
  return el;
}
const body = element("body");
const document = {
  readyState: process.argv[3] || "complete", hidden: false, body, createElement: element,
  addEventListener(type, fn) { calls.listeners.push({ type, fn }); },
};
const answers = JSON.parse(process.argv[2]);
const sandbox = {
  console, Math, JSON, Object, Promise, Array, String, Date: { now: () => calls.now },
  document,
  fetch: (url, options) => {
    const method = (options && options.method) || "GET";
    calls.requests.push({ url, method, cache: options && options.cache });
    const answer = answers[method];
    if (answer === "fail") return Promise.reject(new Error("offline"));
    return Promise.resolve({ json: () => Promise.resolve(answer) });
  },
  setInterval: (fn, wait) => { calls.timers.push({ fn, wait, every: true }); return calls.timers.length; },
  setTimeout: (fn, wait) => { calls.timers.push({ fn, wait }); return calls.timers.length; },
  location: { origin: "http://localhost:8888" },
  localStorage: { getItem: (key) => (key in calls.storage ? calls.storage[key] : null) },
};
Object.assign(calls.storage, JSON.parse(process.argv[4] || "{}"));
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), sandbox);
const settle = () => new Promise((resolve) => setImmediate(resolve));
const button = body.children[0];
(async () => {
"""

PAUSED = {
    "paused": [
        {
            "virtual_id": "clavier",
            "name": "Clavier",
            "effect": "rainbow",
            "effect_name": "Rainbow",
        },
        {
            "virtual_id": "ram",
            "name": "RAM",
            "effect": "desk_sweep",
            "effect_name": "Desk Sweep",
        },
    ]
}


def run_page(
    script: str,
    answers: dict,
    ready: str = "complete",
    storage: dict | None = None,
) -> dict:
    program = DRIVER + textwrap.indent(textwrap.dedent(script), "  ") + "\n})();\n"
    result = subprocess.run(
        [
            str(node),
            "-e",
            program,
            str(SCRIPT),
            json.dumps(answers),
            ready,
            json.dumps(storage or {}),
        ],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    return json.loads(result.stdout)


def shown(answers: dict) -> dict:
    """What the button looks like once the page has asked what is kept."""
    return run_page(
        """
        await settle();
        console.log(JSON.stringify({
          display: button.style.display, text: button.textContent, title: button.title,
          label: button.attrs["aria-label"], requests: calls.requests,
        }));
        """,
        answers,
    )


@needs_node
def test_the_button_is_offered_while_some_virtuals_are_paused() -> None:
    out = shown({"GET": PAUSED})
    assert out["display"] == "block"
    assert out["text"] == "↩ Remettre mes effets (2)"
    assert out["requests"] == [
        {
            "url": "http://localhost:8888/api/room/restore",
            "method": "GET",
            "cache": "no-store",
        }
    ]


@needs_node
def test_its_title_says_what_would_come_back() -> None:
    out = shown({"GET": PAUSED})
    assert out["title"] == "Remettre Clavier : Rainbow ; RAM : Desk Sweep"
    assert out["label"] == out["title"]


@needs_node
def test_one_paused_virtual_is_enough() -> None:
    one = {"paused": PAUSED["paused"][:1]}
    out = shown({"GET": one})
    assert out["display"] == "block"
    assert out["text"] == "↩ Remettre mes effets (1)"


@needs_node
def test_nothing_is_offered_when_nothing_is_paused() -> None:
    assert shown({"GET": {"paused": []}})["display"] == "none"
    assert shown({"GET": {}})["display"] == "none"


@needs_node
def test_nothing_is_offered_when_the_server_does_not_answer() -> None:
    assert shown({"GET": "fail"})["display"] == "none"


@needs_node
def test_it_looks_again_every_few_seconds_and_follows_what_the_server_says() -> None:
    out = run_page(
        """
        await settle();
        const every = calls.timers.filter((t) => t.every);
        const first = button.style.display;
        answers.GET = { paused: [] };
        every[0].fn();
        await settle();
        console.log(JSON.stringify({ first, then: button.style.display, every: every.map((t) => t.wait), gets: calls.requests.length }));
        """,
        {"GET": PAUSED},
    )
    assert out == {"first": "block", "then": "none", "every": [4000], "gets": 2}


@needs_node
def test_a_hidden_page_does_not_ask() -> None:
    out = run_page(
        """
        await settle();
        document.hidden = true;
        calls.timers.filter((t) => t.every)[0].fn();
        await settle();
        console.log(JSON.stringify({ gets: calls.requests.length }));
        """,
        {"GET": PAUSED},
    )
    assert out == {"gets": 1}


@needs_node
def test_a_click_puts_the_effects_back_and_says_how_many() -> None:
    out = run_page(
        """
        await settle();
        button.click();
        const during = { text: button.textContent, disabled: button.disabled };
        await settle();
        console.log(JSON.stringify({
          during, after: { text: button.textContent, disabled: button.disabled },
          methods: calls.requests.map((r) => r.method),
        }));
        """,
        {
            "GET": PAUSED,
            "POST": {
                "restored": [
                    {"virtual_id": "clavier", "name": "Clavier"},
                    {"virtual_id": "ram", "name": "RAM"},
                ],
                "skipped": [],
            },
        },
    )
    assert out["during"] == {"text": "…", "disabled": True}
    assert out["after"] == {"text": "✓ 2 remis", "disabled": True}
    assert out["methods"] == ["GET", "POST"]


@needs_node
def test_the_answer_goes_after_a_few_seconds_and_the_page_looks_again() -> None:
    out = run_page(
        """
        await settle();
        button.click();
        await settle();
        const answer = calls.timers.filter((t) => !t.every)[0];
        answers.GET = { paused: [] };
        answer.fn();
        await settle();
        console.log(JSON.stringify({
          wait: answer.wait, disabled: button.disabled, display: button.style.display,
          methods: calls.requests.map((r) => r.method),
        }));
        """,
        {
            "GET": PAUSED,
            "POST": {
                "restored": [{"virtual_id": "clavier", "name": "Clavier"}],
                "skipped": [],
            },
        },
    )
    assert out == {
        "wait": 3000,
        "disabled": False,
        "display": "none",
        "methods": ["GET", "POST", "GET"],
    }


@needs_node
@pytest.mark.parametrize(
    ("posted", "words"),
    [
        ({"restored": [], "skipped": []}, "Rien à remettre"),
        (
            {"restored": [], "skipped": [{"virtual_id": "ram", "reason": "x"}]},
            "Rien n'a pu être remis",
        ),
        (
            {
                "restored": [{"virtual_id": "a", "name": "A"}],
                "skipped": [{"virtual_id": "b", "reason": "x"}],
            },
            "✓ 1 remis · 1 ignoré",
        ),
        (
            {
                "restored": [{"virtual_id": "a", "name": "A"}],
                "skipped": [
                    {"virtual_id": "b", "reason": "x"},
                    {"virtual_id": "c", "reason": "x"},
                ],
            },
            "✓ 1 remis · 2 ignorés",
        ),
        (
            {
                "status": "failed",
                "payload": {"type": "error", "reason": "config is read-only"},
            },
            "config is read-only",
        ),
        ({"status": "failed"}, "Échec"),
        ("fail", "Échec"),
    ],
)
def test_what_the_button_says_after_the_click(posted: object, words: str) -> None:
    out = run_page(
        """
        await settle();
        button.click();
        await settle();
        console.log(JSON.stringify({ text: button.textContent }));
        """,
        {"GET": PAUSED, "POST": posted},
    )
    assert out == {"text": words}


@needs_node
def test_a_second_click_while_it_works_does_nothing() -> None:
    out = run_page(
        """
        await settle();
        button.listeners.click();
        button.listeners.click();
        await settle();
        console.log(JSON.stringify({ posts: calls.requests.filter((r) => r.method === "POST").length }));
        """,
        {"GET": PAUSED, "POST": {"restored": [], "skipped": []}},
    )
    assert out == {"posts": 1}


@needs_node
def test_the_button_is_left_alone_by_the_translator_and_sits_beside_the_others() -> (
    None
):
    out = run_page(
        """
        await settle();
        console.log(JSON.stringify({ translated: button.attrs["data-no-i18n"], style: button.style.cssText }));
        """,
        {"GET": PAUSED},
    )
    assert out["translated"] == ""
    # Left of the simulator's button (right 16, 44 wide) and of the language button (right 68)
    assert "right:120px" in out["style"]
    assert "position:fixed" in out["style"]


@needs_node
def test_the_server_is_where_the_page_was_pointed_to() -> None:
    out = run_page(
        """
        await settle();
        console.log(JSON.stringify({ url: calls.requests[0].url }));
        """,
        {"GET": PAUSED},
        storage={"ledfx-host": "http://192.168.1.10:8899/"},
    )
    assert out == {"url": "http://192.168.1.10:8899/api/room/restore"}


@needs_node
def test_a_page_still_loading_gets_the_button_once_it_is_ready() -> None:
    out = run_page(
        """
        const before = body.children.length;
        calls.listeners.filter((l) => l.type === "DOMContentLoaded")[0].fn();
        await settle();
        console.log(JSON.stringify({ before, after: body.children.length, display: body.children[0].style.display }));
        """,
        {"GET": PAUSED},
        ready="loading",
    )
    assert out == {"before": 0, "after": 1, "display": "block"}


@needs_node
def test_the_script_is_valid_javascript() -> None:
    subprocess.run([str(node), "--check", str(SCRIPT)], check=True, capture_output=True)


def test_the_page_and_its_service_worker_know_the_button() -> None:
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")
    sources = re.findall(r'<script defer="defer" src="([^"]+)"', page)
    assert "/static/js/room-restore.v2.js" in sources
    bundle = next(
        source for source in sources if re.search(r"main\..*custom\d+\.js", source)
    )
    assert sources.index("/static/js/room-restore.v2.js") < sources.index(bundle)
    worker = (FRONTEND / "service-worker.js").read_text(encoding="utf-8")
    assert "{'revision':null,'url':'/static/js/room-restore.v2.js'}" in worker
    digest = hashlib.md5(page.encode("utf-8")).hexdigest()
    assert f"{{'revision':'{digest}','url':'/index.html'}}" in worker
    assert SCRIPT.is_file()
