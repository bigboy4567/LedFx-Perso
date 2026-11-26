"""The hand-modified web interface: its files agree, and a dragged slider stays steady.

The interface is a built bundle that this fork patches by hand (see docs/projet), so the
tests check the patches are all in place, and run the small script that sends the changes
of a slider to the server the way the page does.
"""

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
STATIC_JS = FRONTEND / "static" / "js"
SYNC = STATIC_JS / "effect-sync.v1.js"


def bundles() -> list[Path]:
    return sorted(STATIC_JS.glob("main.*-custom*.js"))


def test_there_is_one_bundle_and_every_file_of_the_page_names_it() -> None:
    (bundle,) = bundles()
    for name in ("index.html", "asset-manifest.json", "service-worker.js"):
        text = (FRONTEND / name).read_text(encoding="utf-8")
        assert bundle.name in text, f"{name} does not name {bundle.name}"
        others = set(re.findall(r"main\.[0-9a-f]+-custom\d+\.js", text)) - {bundle.name}
        assert not others, f"{name} still names {others}"
    assert (STATIC_JS / (bundle.name + ".LICENSE.txt")).is_file()


def test_the_page_loads_the_helper_scripts_before_the_bundle() -> None:
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")
    sources = re.findall(r'<script defer="defer" src="([^"]+)"', page)
    assert "/static/js/effect-sync.v1.js" in sources
    assert sources.index("/static/js/effect-sync.v1.js") < sources.index(
        f"/static/js/{bundles()[0].name}"
    )
    worker = (FRONTEND / "service-worker.js").read_text(encoding="utf-8")
    assert "'url':'/static/js/effect-sync.v1.js'" in worker


def test_the_service_worker_knows_the_current_index_page() -> None:
    page = (FRONTEND / "index.html").read_bytes()
    worker = (FRONTEND / "service-worker.js").read_text(encoding="utf-8")
    assert (
        f"{{'revision':'{hashlib.md5(page).hexdigest()}','url':'/index.html'}}"
        in worker
    )


def test_the_bundle_sends_every_slider_step_through_the_helper() -> None:
    text = bundles()[0].read_text(encoding="utf-8")
    # Each change of a setting goes out through the helper (one request at a time) ...
    assert "window.ledfxEffectSync.send(b,W,e,E)" in text
    # ... and the form does not take the server's settings back over its own while the
    # page's changes are still on their way
    assert "window.ledfxEffectSync.busy(b,M[b].effect.type)" in text
    assert text.index("ledfxEffectSync.busy(") < text.index("q(null===_")


def test_the_bundle_goes_to_the_virtual_a_room_effect_runs_on() -> None:
    text = bundles()[0].read_text(encoding="utf-8")
    # A Room effect chosen on a device runs on the room virtual, and the server's answer
    # says so: the effect is kept under that virtual, and the page goes there (it used to
    # stay on the device, whose settings then answered "has no active effect")
    assert "a.virtual_id&&a.virtual_id!==t?a.virtual_id:t" in text
    assert 'window.location.hash="#/device/".concat(h)' in text
    assert "e.virtuals[h]&&(e.virtuals[h].effect=" in text


node = shutil.which("node")


def run_helper(script: str) -> dict:
    """Run a script against the helper on a fake page, in Node; what it prints as JSON."""
    program = (
        textwrap.dedent(
            """
        const fs = require("fs");
        const vm = require("vm");
        let now = 1e12;
        const timers = [];
        const sandbox = {
          Date: { now: () => now },
          Promise, Object, JSON, console,
          setTimeout: (fn, wait) => { timers.push({ at: now + wait, fn }); return timers.length; },
        };
        sandbox.window = sandbox;
        vm.createContext(sandbox);
        vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), sandbox);
        const sync = sandbox.ledfxEffectSync;
        async function advance(ms) {
          const end = now + ms;
          for (;;) {
            await new Promise((resolve) => setImmediate(resolve));
            const due = timers.filter((timer) => timer.at <= end).sort((a, b) => a.at - b.at)[0];
            if (!due) break;
            timers.splice(timers.indexOf(due), 1);
            now = Math.max(now, due.at);
            due.fn();
          }
          now = end;
          await new Promise((resolve) => setImmediate(resolve));
        }
        // A server that answers each request after the given latency
        function server(latency) {
          const log = { sent: [], open: 0, most_open: 0, gaps: [], last: null };
          const update = (id, type, patch, active) => {
            log.sent.push({ id, type, patch, active, at: now });
            if (log.last !== null) log.gaps.push(now - log.last);
            log.last = now;
            log.open += 1;
            log.most_open = Math.max(log.most_open, log.open);
            return new Promise((resolve) => {
              timers.push({ at: now + latency, fn: () => { log.open -= 1; resolve(); } });
            });
          };
          return { log, update };
        }
        (async () => {
        """
        )
        + textwrap.indent(textwrap.dedent(script), "        ")
        + "\n        })();\n"
    )
    result = subprocess.run(
        [str(node), "-e", program, str(SYNC)],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return json.loads(result.stdout)


needs_node = pytest.mark.skipif(node is None, reason="node is not installed")


@needs_node
def test_a_drag_goes_out_one_request_at_a_time_with_the_newest_value() -> None:
    result = run_helper(
        """
        const { log, update } = server(200);
        // A drag: a new value every 16 ms for a second, over a server that takes 200 ms
        for (let i = 1; i <= 60; i++) {
          sync.send("room", "room_aurora", { speed: 1 + i / 20 }, update);
          await advance(16);
        }
        await advance(1000);
        console.log(JSON.stringify({
          requests: log.sent.length,
          most_open: log.most_open,
          last: log.sent[log.sent.length - 1].patch,
          values: log.sent.map((s) => s.patch.speed),
          active: log.sent.map((s) => s.active),
        }));
        """
    )
    # Never two at once, far fewer than the 60 steps, and the last one is the final value
    assert result["most_open"] == 1
    assert 3 <= result["requests"] <= 12
    assert result["last"] == {"speed": 4.0}
    assert result["values"] == sorted(result["values"])
    assert not any(result["active"])


@needs_node
def test_the_requests_of_a_fast_server_are_still_spaced_out() -> None:
    result = run_helper(
        """
        const { log, update } = server(1);
        for (let i = 1; i <= 100; i++) {
          sync.send("room", "room_aurora", { speed: i }, update);
          await advance(5);
        }
        await advance(500);
        console.log(JSON.stringify({ gaps: log.gaps, requests: log.sent.length }));
        """
    )
    assert min(result["gaps"]) >= 60
    assert result["requests"] <= 10


@needs_node
def test_settings_changed_together_are_sent_together_and_the_newest_of_each_wins() -> (
    None
):
    result = run_helper(
        """
        const { log, update } = server(100);
        sync.send("room", "room_aurora", { speed: 1 }, update);
        sync.send("room", "room_aurora", { blur: 2 }, update);
        sync.send("room", "room_aurora", { speed: 3 }, update);
        sync.send("room", "room_aurora", { speed: 4, brightness: 0.5 }, update);
        await advance(1000);
        console.log(JSON.stringify(log.sent.map((s) => s.patch)));
        """
    )
    # The first goes at once; what came meanwhile is merged into one request
    assert result[0] == {"speed": 1}
    assert result[1] == {"blur": 2, "speed": 4, "brightness": 0.5}
    assert len(result) == 2


@needs_node
def test_each_virtual_has_its_own_queue() -> None:
    result = run_helper(
        """
        const { log, update } = server(300);
        sync.send("one", "room_aurora", { speed: 1 }, update);
        sync.send("two", "room_plasma", { speed: 2 }, update);
        await advance(10);
        console.log(JSON.stringify({ ids: log.sent.map((s) => s.id), open: log.most_open }));
        """
    )
    assert result == {"ids": ["one", "two"], "open": 2}


@needs_node
def test_the_page_keeps_its_own_values_until_the_changes_have_settled() -> None:
    result = run_helper(
        """
        const { log, update } = server(300);
        const busy = [];
        busy.push(sync.busy("room", "room_aurora"));          // nothing sent yet
        sync.send("room", "room_aurora", { speed: 2 }, update);
        busy.push(sync.busy("room", "room_aurora"));          // on its way
        busy.push(sync.busy("room", "room_plasma"));          // another effect: the server's
        busy.push(sync.busy("elsewhere", "room_aurora"));     // another virtual: the server's
        await advance(310);
        busy.push(sync.busy("room", "room_aurora"));          // answered, but just now
        await advance(2000);
        busy.push(sync.busy("room", "room_aurora"));          // long settled
        console.log(JSON.stringify(busy));
        """
    )
    assert result == [False, True, False, False, True, False]


@needs_node
def test_a_failing_request_does_not_stop_the_ones_after_it() -> None:
    result = run_helper(
        """
        const sent = [];
        let first = true;
        const update = (id, type, patch) => {
          sent.push(patch);
          if (first) { first = false; return Promise.reject(new Error("down")); }
          return Promise.resolve();
        };
        sync.send("room", "room_aurora", { speed: 1 }, update);
        sync.send("room", "room_aurora", { speed: 2 }, update);
        await advance(500);
        const throwing = (id, type, patch) => { sent.push(patch); throw new Error("boom"); };
        sync.send("room", "room_aurora", { speed: 3 }, throwing);
        await advance(500);
        sync.send("room", "room_aurora", { speed: 4 }, update);
        await advance(500);
        console.log(JSON.stringify(sent));
        """
    )
    assert result == [{"speed": 1}, {"speed": 2}, {"speed": 3}, {"speed": 4}]
