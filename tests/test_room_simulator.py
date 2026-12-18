"""The room simulator: the server's side of it (/api/room) and the page's script."""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
import textwrap
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
from aiohttp import WSMsgType, web
from aiohttp.test_utils import TestClient, TestServer

from ledfx.api.room import DEVICE_NAMES, FRAMES_PER_SECOND, RoomEndpoint
from ledfx.effects.utils.corsair import ROOM_HEIGHT, room_layout
from ledfx.events import Event, VirtualUpdateEvent
from ledfx.virtuals import Virtual
from tests.test_room_virtual import GEAR, build_core
from tests.test_utilities.virtuals_core import stop_virtuals

FRONTEND = Path(__file__).resolve().parent.parent / "ledfx_frontend"
SCRIPT = FRONTEND / "static" / "js" / "room-sim.v1.js"
COUNT = sum(GEAR.values())


# ---- the layout --------------------------------------------------------------------------


@pytest.fixture
def room_core(monkeypatch: pytest.MonkeyPatch) -> Iterator[MagicMock]:
    core = build_core(monkeypatch, **GEAR)
    yield core
    stop_virtuals(core)


def test_the_layout_gives_every_led_its_place_its_device_and_whether_it_is_the_wall(
    room_core: MagicMock,
) -> None:
    room = room_core.virtuals.ensure_room()
    assert room is not None
    described = RoomEndpoint(room_core).describe()
    assert described["virtual_id"] == room.id
    assert described["name"] == room.name
    assert described["pixels"] == COUNT
    layout = room_layout(COUNT)
    assert described["x"] == np.round(layout.x, 4).tolist()
    assert described["y"] == np.round(layout.height * ROOM_HEIGHT, 4).tolist()
    assert described["wall"] == layout.wall.astype(int).tolist()
    assert len(described["x"]) == len(described["y"]) == len(described["wall"]) == COUNT
    # The wall is the last device, along the top of the room, above the rest
    assert sum(described["wall"]) == GEAR["led-du-mur"]
    top = max(described["y"])
    assert all(
        y == top
        for y, wall in zip(described["y"], described["wall"], strict=True)
        if wall
    )


def test_the_devices_run_one_after_the_other_in_the_order_of_the_room(
    room_core: MagicMock,
) -> None:
    room_core.virtuals.ensure_room()
    devices = RoomEndpoint(room_core).describe()["devices"]
    assert [device["kind"] for device in devices] == [
        "keyboard", "mat", "fans", "aio", "ram", "wall",
    ]  # fmt: skip
    assert [device["count"] for device in devices] == list(GEAR.values())
    firsts = [device["first"] for device in devices]
    assert firsts == [0, 134, 150, 198, 222, 262]
    assert [device["name"] for device in devices] == [
        DEVICE_NAMES[kind] for kind in ("keyboard", "mat", "fans", "aio", "ram", "wall")
    ]


def test_the_layout_says_what_the_room_plays(room_core: MagicMock) -> None:
    room = room_core.virtuals.ensure_room()
    assert room is not None
    assert RoomEndpoint(room_core).describe()["effect"] is None
    from ledfx.configuration.fields import VirtualIdStr

    room_core.virtuals.set_effect(VirtualIdStr(room.id), "room_mosaic", None)
    assert RoomEndpoint(room_core).describe()["effect"] == "room_mosaic"


def test_without_a_room_there_is_nothing_to_show(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    core = build_core(monkeypatch, clavier=134)
    try:
        assert RoomEndpoint(core).describe() == {"virtual_id": None}
    finally:
        stop_virtuals(core)


def test_a_room_of_any_other_size_is_one_strip() -> None:
    odd = types.SimpleNamespace(
        id="odd", name="Odd", pixel_count=100, active_effect=None
    )
    core = types.SimpleNamespace(
        virtuals=types.SimpleNamespace(room_virtual=lambda: odd)
    )
    described = RoomEndpoint(core).describe()
    assert described["devices"] == [
        {"kind": "strip", "name": "Bande", "first": 0, "count": 100}
    ]
    assert len(described["x"]) == 100


# ---- the stream --------------------------------------------------------------------------


class FakeEvents:
    """What the stream needs of the events: listeners it can add and take away."""

    def __init__(self) -> None:
        self.listeners: list[tuple[Callable[[Event], None], str, dict | None]] = []
        self.removed = 0

    def add_listener(
        self,
        callback: Callable[[Event], None],
        event_type: str,
        event_filter: dict | None = None,
    ) -> Callable[[], None]:
        entry = (callback, event_type, event_filter)
        self.listeners.append(entry)

        def remove() -> None:
            self.removed += 1
            self.listeners.remove(entry)

        return remove


async def served(room: object | None) -> tuple[TestClient, FakeEvents, RoomEndpoint]:
    events = FakeEvents()
    core = types.SimpleNamespace(
        events=events, virtuals=types.SimpleNamespace(room_virtual=lambda: room)
    )
    endpoint = RoomEndpoint(core)
    app = web.Application()

    async def handler(request: web.Request) -> web.StreamResponse:
        return await endpoint.get(request)

    app.router.add_get("/api/room", handler)
    client = TestClient(TestServer(app))
    await client.start_server()
    return client, events, endpoint


def a_room(pixels: int = COUNT) -> types.SimpleNamespace:
    return types.SimpleNamespace(
        id="room",
        name="Room",
        pixel_count=pixels,
        active_effect=types.SimpleNamespace(type="x"),
    )


async def until(check: Callable[[], bool], seconds: float = 3.0) -> None:
    async with asyncio.timeout(seconds):
        while not check():
            await asyncio.sleep(0.01)


def push(events: FakeEvents, pixels: np.ndarray) -> None:
    ((callback, _, _),) = events.listeners
    callback(VirtualUpdateEvent("room", pixels))


async def test_asked_plainly_the_endpoint_answers_with_the_layout() -> None:
    client, _, _ = await served(a_room())
    try:
        answer = await client.get("/api/room")
        assert answer.status == 200
        body = await answer.json()
        assert body["virtual_id"] == "room"
        assert body["pixels"] == COUNT
    finally:
        await client.close()


async def test_a_page_that_opens_the_socket_is_sent_each_frame_of_the_room() -> None:
    client, events, _ = await served(a_room())
    try:
        async with client.ws_connect("/api/room") as socket:
            await until(lambda: bool(events.listeners))
            # It listens to the room's own virtual, nothing else
            ((_, kind, wanted),) = events.listeners
            assert kind == Event.VIRTUAL_UPDATE
            assert wanted == {"virtual_id": "room"}
            pixels = np.zeros((COUNT, 3))
            pixels[5] = (255, 128, 0)
            pixels[6] = (300, -20, 7.9)  # not a valid color: kept in range
            push(events, pixels)
            message = await asyncio.wait_for(socket.receive(), 2)
            assert message.type == WSMsgType.BINARY
            frame = np.frombuffer(message.data, dtype=np.uint8).reshape(COUNT, 3)
            assert frame[5].tolist() == [255, 128, 0]
            assert frame[6].tolist() == [255, 0, 7]
            assert frame[0].tolist() == [0, 0, 0]
    finally:
        await client.close()


async def test_only_the_newest_frame_is_sent_and_a_frame_is_never_sent_twice() -> None:
    client, events, _ = await served(a_room(10))
    try:
        async with client.ws_connect("/api/room") as socket:
            await until(lambda: bool(events.listeners))
            old, new = np.full((10, 3), 10.0), np.full((10, 3), 200.0)
            push(events, old)
            push(events, new)
            message = await asyncio.wait_for(socket.receive(), 2)
            assert set(message.data) == {200}
            # Nothing is sent until the room draws something new
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(socket.receive(), 4 / FRAMES_PER_SECOND)
            push(events, np.full((10, 3), 50.0))
            assert set((await asyncio.wait_for(socket.receive(), 2)).data) == {50}
    finally:
        await client.close()


async def test_the_listener_goes_when_the_page_does() -> None:
    client, events, _ = await served(a_room(10))
    try:
        async with client.ws_connect("/api/room") as socket:
            await until(lambda: bool(events.listeners))
            await socket.close()
        await until(lambda: events.removed == 1)
        assert events.listeners == []
    finally:
        await client.close()


async def test_each_page_has_its_own_listener() -> None:
    client, events, _ = await served(a_room(10))
    try:
        async with (
            client.ws_connect("/api/room") as first,
            client.ws_connect("/api/room") as second,
        ):
            await until(lambda: len(events.listeners) == 2)
            for callback, _, _ in list(events.listeners):
                callback(VirtualUpdateEvent("room", np.full((10, 3), 90.0)))
            for socket in (first, second):
                assert set((await asyncio.wait_for(socket.receive(), 2)).data) == {90}
    finally:
        await client.close()


async def test_with_no_room_the_socket_is_closed_at_once() -> None:
    client, events, _ = await served(None)
    try:
        async with client.ws_connect("/api/room") as socket:
            message = await asyncio.wait_for(socket.receive(), 2)
            assert message.type in (
                WSMsgType.CLOSE,
                WSMsgType.CLOSING,
                WSMsgType.CLOSED,
            )
        assert events.listeners == []
    finally:
        await client.close()


def test_the_endpoint_is_found_where_the_page_looks() -> None:
    assert RoomEndpoint.ENDPOINT_PATH == "/api/room"
    assert Virtual  # (the page asks the real virtuals for the room: see ensure_room)


# ---- the page's script -------------------------------------------------------------------

node = shutil.which("node")
needs_node = pytest.mark.skipif(node is None, reason="node is not installed")

DRIVER = r"""
const fs = require("fs");
const vm = require("vm");
const calls = { fetched: [], requests: [], sockets: [], arcs: [], texts: [], storage: {}, raf: [], timers: [], answer: null };
const layout = JSON.parse(process.argv[2]);
function context() {
  const ctx = {
    fillStyle: "", strokeStyle: "", lineWidth: 1, font: "", textAlign: "", textBaseline: "",
    globalCompositeOperation: "source-over",
    setTransform() {}, fillRect() {}, strokeRect() {}, beginPath() {}, fill() {},
    fillText(text) { calls.texts.push(text); },
    arc(x, y, r) { calls.arcs.push({ x, y, r, fill: ctx.fillStyle, mode: ctx.globalCompositeOperation }); },
  };
  return ctx;
}
function element(tag) {
  const el = {
    tag, style: {}, children: [], attrs: {}, listeners: {}, textContent: "", innerHTML: "",
    clientWidth: 600, clientHeight: 400, width: 0, height: 0, title: "",
    appendChild(child) { el.children.push(child); },
    setAttribute(key, value) { el.attrs[key] = value; },
    addEventListener(type, fn) { el.listeners[type] = fn; },
    click() { el.listeners.click(); },
  };
  if (tag === "canvas") {
    const ctx = context();
    el.getContext = () => ctx;
    el.getBoundingClientRect = () => ({ left: 0, top: 0, width: el.clientWidth, height: el.clientHeight });
  }
  return el;
}
class FakeSocket {
  constructor(url) { this.url = url; this.closed = false; calls.sockets.push(this); }
  close() { this.closed = true; if (this.onclose) this.onclose(); }
}
const body = element("body");
const sandbox = {
  console, Math, JSON, Object, Infinity, Uint8Array, Promise, Array, String, Date,
  document: { readyState: "complete", createElement: element, body, addEventListener() {} },
  fetch: (url, options) => {
    calls.fetched.push(url);
    calls.requests.push({ url, method: (options && options.method) || "GET", body: options && options.body });
    const answer = calls.answer ? calls.answer(url, options) : layout;
    if (answer instanceof Error) return Promise.reject(answer);
    return Promise.resolve({ json: () => Promise.resolve(answer) });
  },
  WebSocket: FakeSocket,
  requestAnimationFrame: (fn) => { calls.raf.push(fn); return calls.raf.length; },
  setInterval: (fn, wait) => { calls.timers.push({ fn, wait }); return calls.timers.length; },
  clearInterval() {}, setTimeout: (fn) => { calls.timers.push({ fn }); return 1; }, clearTimeout() {},
  addEventListener() {}, devicePixelRatio: 1,
  location: { origin: "http://localhost:8888", protocol: "http:" },
  localStorage: {
    getItem: (key) => (key in calls.storage ? calls.storage[key] : null),
    setItem: (key, value) => { calls.storage[key] = String(value); },
  },
};
Object.assign(calls.storage, JSON.parse(process.argv[3] || "{}"));
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), sandbox);
const button = body.children.find((c) => c.tag === "button");
const panel = body.children.find((c) => c.tag === "div");
const canvas = panel.children.find((c) => c.tag === "canvas");
const head = panel.children[0];
const status = head.children.find((c) => c.tag === "span");
const controls = head.children.filter((c) => c.tag === "button");
const settle = () => new Promise((resolve) => setImmediate(resolve));
async function frames() {
  // Run what the page has asked for at the next frame, until it asks for none
  for (let i = 0; i < 5; i++) {
    await settle();
    const queue = calls.raf.splice(0);
    queue.forEach((fn) => fn());
  }
}
function send(bytes) {
  const socket = calls.sockets[calls.sockets.length - 1];
  socket.onmessage({ data: new Uint8Array(bytes).buffer });
}
(async () => {
"""


def run_page(script: str, layout: dict, storage: dict | None = None) -> dict:
    program = DRIVER + textwrap.indent(textwrap.dedent(script), "  ") + "\n})();\n"
    result = subprocess.run(
        [
            str(node),
            "-e",
            program,
            str(SCRIPT),
            json.dumps(layout),
            json.dumps(storage or {}),
        ],
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    return json.loads(result.stdout)


# Four LEDs on two devices: a keyboard of two at the bottom left, a wall of two along the top
LAYOUT = {
    "virtual_id": "room",
    "pixels": 4,
    "effect": "room_sections",
    "devices": [
        {"kind": "keyboard", "name": "Clavier", "first": 0, "count": 2},
        {"kind": "wall", "name": "Mur", "first": 2, "count": 2},
    ],
    "x": [0.0, 0.2, 0.64, 1.0],
    "y": [0.0, 0.0, 0.6, 0.6],
    "wall": [0, 0, 1, 1],
    "offsets": {"keyboard": [0, 0], "wall": [0, 0]},
    "limits": [1.0, 0.6],
}


@needs_node
def test_the_button_opens_the_panel_reads_the_layout_and_opens_the_socket() -> None:
    out = run_page(
        """
        const before = panel.style.cssText.includes("display:none") ? "none" : panel.style.display;
        button.click();
        await frames();
        console.log(JSON.stringify({
          before, after: panel.style.display, fetched: calls.fetched,
          sockets: calls.sockets.map((s) => s.url), status: status.textContent,
          saved: calls.storage["ledfx-room-sim"],
        }));
        """,
        LAYOUT,
    )
    assert out["before"] == "none"
    assert out["after"] == "block"
    assert out["fetched"][0] == "http://localhost:8888/api/room"
    assert out["sockets"] == ["ws://localhost:8888/api/room"]
    assert out["status"] == "4 LED · room sections"
    assert json.loads(out["saved"])["open"] is True


@needs_node
def test_it_follows_the_hosts_the_page_is_set_to() -> None:
    out = run_page(
        """
        button.click();
        await frames();
        console.log(JSON.stringify({ fetched: calls.fetched, sockets: calls.sockets.map((s) => s.url) }));
        """,
        LAYOUT,
        {"ledfx-host": "https://ledfx.local:8889/"},
    )
    assert out["fetched"][0] == "https://ledfx.local:8889/api/room"
    assert out["sockets"] == ["wss://ledfx.local:8889/api/room"]


@needs_node
def test_a_lit_led_is_drawn_in_its_color_at_its_place_and_a_dark_one_is_not_lit() -> (
    None
):
    out = run_page(
        """
        button.click();
        await frames();
        calls.arcs.length = 0;
        send([255, 0, 0,  0, 0, 0,  0, 255, 0,  0, 0, 255]);
        await frames();
        console.log(JSON.stringify({ arcs: calls.arcs }));
        """,
        LAYOUT,
    )
    cores = {
        arc["fill"]: arc
        for arc in out["arcs"]
        if arc["mode"] == "lighter" and arc["fill"].startswith("rgb(")
    }
    assert set(cores) == {"rgb(255,0,0)", "rgb(0,255,0)", "rgb(0,0,255)"}
    red, green, blue = (
        cores["rgb(255,0,0)"],
        cores["rgb(0,255,0)"],
        cores["rgb(0,0,255)"],
    )
    # Left to right as the room is, and the wall, at the top of the room, above the keyboard
    assert red["x"] < green["x"] < blue["x"]
    assert green["y"] < red["y"]
    assert blue["y"] == green["y"]
    # The dark LED is only drawn as a dim dot
    assert not [
        a for a in out["arcs"] if a["mode"] == "lighter" and a["fill"] == "rgb(0,0,0)"
    ]


@needs_node
def test_a_frame_of_the_wrong_size_is_ignored() -> None:
    out = run_page(
        """
        button.click();
        await frames();
        calls.arcs.length = 0;
        send([255, 0, 0,  255, 0, 0]);
        await frames();
        console.log(JSON.stringify({ lit: calls.arcs.filter((a) => a.mode === "lighter").length }));
        """,
        LAYOUT,
    )
    assert out["lit"] == 0


@needs_node
def test_the_devices_are_named_on_the_picture() -> None:
    out = run_page(
        """
        button.click();
        await frames();
        console.log(JSON.stringify({ texts: calls.texts }));
        """,
        LAYOUT,
    )
    assert {"Clavier", "Mur"} <= set(out["texts"])


@needs_node
def test_closing_the_panel_closes_the_socket_and_it_stays_closed_until_reopened() -> (
    None
):
    out = run_page(
        """
        button.click();
        await frames();
        const first = calls.sockets[0];
        controls[controls.length - 1].click();
        await frames();
        const closed = first.closed;
        const count = calls.sockets.length;
        const display = panel.style.display;
        button.click();
        await frames();
        console.log(JSON.stringify({ closed, count, display, reopened: calls.sockets.length }));
        """,
        LAYOUT,
    )
    assert out["closed"] is True
    assert out["count"] == 1
    assert out["display"] == "none"
    assert out["reopened"] == 2


@needs_node
def test_a_panel_left_open_opens_again_with_the_page() -> None:
    out = run_page(
        """
        await frames();
        console.log(JSON.stringify({ display: panel.style.display, sockets: calls.sockets.length }));
        """,
        LAYOUT,
        {"ledfx-room-sim": json.dumps({"open": True, "big": True})},
    )
    assert out["display"] == "block"
    assert out["sockets"] == 1


@needs_node
def test_with_no_room_it_says_so_and_opens_no_socket() -> None:
    out = run_page(
        """
        button.click();
        await frames();
        console.log(JSON.stringify({ status: status.textContent, sockets: calls.sockets.length }));
        """,
        {"virtual_id": None},
    )
    assert out["status"] == "Pas de pièce configurée"
    assert out["sockets"] == 0


@needs_node
def test_the_script_is_valid_javascript() -> None:
    subprocess.run([str(node), "--check", str(SCRIPT)], check=True, capture_output=True)


# ---- the page loads it -------------------------------------------------------------------


def test_the_page_and_its_service_worker_know_the_simulator() -> None:
    page = (FRONTEND / "index.html").read_text(encoding="utf-8")
    sources = re.findall(r'<script defer="defer" src="([^"]+)"', page)
    assert "/static/js/room-sim.v1.js" in sources
    bundle = next(
        source for source in sources if re.search(r"main\..*custom\d+\.js", source)
    )
    assert sources.index("/static/js/room-sim.v1.js") < sources.index(bundle)
    worker = (FRONTEND / "service-worker.js").read_text(encoding="utf-8")
    assert "{'revision':null,'url':'/static/js/room-sim.v1.js'}" in worker
    assert SCRIPT.is_file()


# ---- arranging the devices ---------------------------------------------------------------

EDITING = r"""
  const label = (name) => head.children.find((c) => c.attrs && c.attrs["aria-label"] === name);
  const edit = label("Arranger les appareils");
  const reset = label("Remettre les appareils à leur place");
  const close = label("Fermer");
  const hint = panel.children[1];
  const cores = () => calls.arcs.filter((a) => a.mode === "lighter" && a.fill.startsWith("rgb("));
  const puts = () => calls.requests.filter((r) => r.method === "PUT");
  const lit = (count) => send(Array.from({ length: count * 3 }, (_, i) => (i % 3 === 0 ? 255 : 0)));
  async function opened() {
    button.click();
    await frames();
    edit.click();
    await frames();
    calls.arcs.length = 0;
    lit(4);
    await frames();
    return cores();
  }
  const mouse = (x, y) => ({ clientX: x, clientY: y, pointerId: 1, preventDefault() {} });
"""


def arrange(script: str, layout: dict = LAYOUT, storage: dict | None = None) -> dict:
    return run_page(EDITING + textwrap.dedent(script), layout, storage)


@needs_node
def test_the_pencil_offers_the_arranging_and_the_reset_and_a_hint() -> None:
    out = arrange(
        """
        button.click();
        await frames();
        // (the hint starts hidden by its style; the reset by a property of its own)
        const before = [hint.style.cssText.includes("display:none") ? "none" : hint.style.display, reset.style.display];
        edit.click();
        await frames();
        const during = [hint.style.display, reset.style.display, edit.attrs["aria-pressed"]];
        edit.click();
        await frames();
        console.log(JSON.stringify({ before, during, after: [hint.style.display, reset.style.display] }));
        """
    )
    assert out["before"] == ["none", "none"]
    assert out["during"] == ["block", "inline-block", "true"]
    assert out["after"] == ["none", "none"]


@needs_node
def test_a_device_dragged_moves_where_it_is_drawn_and_what_is_let_go_of_is_sent() -> (
    None
):
    out = arrange(
        """
        const first = await opened();
        const key = first[0];
        canvas.listeners.pointerdown(mouse(key.x, key.y));
        canvas.listeners.pointermove(mouse(key.x + 60, key.y - 30));
        calls.arcs.length = 0;
        await frames();
        const during = cores();
        const sentTooSoon = puts().length;
        canvas.listeners.pointerup(mouse(key.x + 60, key.y - 30));
        await frames();
        console.log(JSON.stringify({ first, during, sentTooSoon, puts: puts().map((p) => ({ url: p.url, body: JSON.parse(p.body) })) }));
        """
    )
    first, during = out["first"], out["during"]
    # Both LEDs of the keyboard went along, the wall stayed
    assert during[0]["x"] == pytest.approx(first[0]["x"] + 60)
    assert during[0]["y"] == pytest.approx(first[0]["y"] - 30)
    assert during[1]["x"] == pytest.approx(first[1]["x"] + 60)
    assert during[2]["x"] == pytest.approx(first[2]["x"])
    assert during[3]["y"] == pytest.approx(first[3]["y"])
    # Nothing is sent while it is still being dragged
    assert out["sentTooSoon"] == 0
    (put,) = out["puts"]
    assert put["url"] == "http://localhost:8888/api/room"
    assert list(put["body"]["offsets"]) == ["keyboard"]
    right, up = put["body"]["offsets"]["keyboard"]
    # Right and up, in the same proportion as the drag on the screen (60 across, 30 up)
    assert right > 0 and up > 0
    assert right / up == pytest.approx(2.0, rel=0.01)


@needs_node
def test_nothing_moves_unless_the_arranging_is_on() -> None:
    out = arrange(
        """
        button.click();
        await frames();
        calls.arcs.length = 0;
        lit(4);
        await frames();
        const first = cores();
        canvas.listeners.pointerdown(mouse(first[0].x, first[0].y));
        canvas.listeners.pointermove(mouse(first[0].x + 80, first[0].y));
        canvas.listeners.pointerup(mouse(first[0].x + 80, first[0].y));
        calls.arcs.length = 0;
        await frames();
        console.log(JSON.stringify({ puts: puts().length, x: [first[0].x, cores()[0] ? cores()[0].x : null] }));
        """
    )
    assert out["puts"] == 0
    assert out["x"][1] in (None, out["x"][0])


@needs_node
def test_a_press_where_there_is_no_device_moves_nothing() -> None:
    out = arrange(
        """
        await opened();
        canvas.listeners.pointerdown(mouse(2, 2));
        canvas.listeners.pointermove(mouse(100, 100));
        canvas.listeners.pointerup(mouse(100, 100));
        await frames();
        console.log(JSON.stringify({ puts: puts().length }));
        """
    )
    assert out["puts"] == 0


@needs_node
def test_a_device_cannot_be_dragged_out_of_the_limits() -> None:
    out = arrange(
        """
        const first = await opened();
        const key = first[0];
        canvas.listeners.pointerdown(mouse(key.x, key.y));
        canvas.listeners.pointermove(mouse(key.x + 1e6, key.y - 1e6));
        canvas.listeners.pointerup(mouse(key.x + 1e6, key.y - 1e6));
        await frames();
        console.log(JSON.stringify({ offsets: JSON.parse(puts()[0].body).offsets }));
        """
    )
    assert out["offsets"] == {"keyboard": [1.0, 0.6]}


@needs_node
def test_a_device_put_back_where_it_began_is_not_sent() -> None:
    out = arrange(
        """
        const first = await opened();
        const key = first[0];
        canvas.listeners.pointerdown(mouse(key.x, key.y));
        canvas.listeners.pointermove(mouse(key.x + 40, key.y + 10));
        canvas.listeners.pointermove(mouse(key.x, key.y));
        canvas.listeners.pointerup(mouse(key.x, key.y));
        await frames();
        console.log(JSON.stringify({ puts: puts().length }));
        """
    )
    assert out["puts"] == 0


# A big device (a strip along the bottom) with a small one lying inside its frame, listed in
# either order
INSIDE = {
    "virtual_id": "room",
    "pixels": 5,
    "effect": None,
    "devices": [
        {"kind": "mat", "name": "Tapis + souris", "first": 0, "count": 4},
        {"kind": "aio", "name": "AIO", "first": 4, "count": 1},
    ],
    "x": [0.0, 0.3, 0.6, 0.9, 0.45],
    "y": [0.0, 0.0, 0.0, 0.0, 0.0],
    "wall": [0, 0, 0, 0, 0],
    "offsets": {"mat": [0, 0], "aio": [0, 0]},
    "limits": [1.0, 0.6],
}
# (the small one first: its LED is the first of the five, the mat's the other four)
INSIDE_FIRST = {
    **INSIDE,
    "devices": [
        {"kind": "aio", "name": "AIO", "first": 0, "count": 1},
        {"kind": "mat", "name": "Tapis + souris", "first": 1, "count": 4},
    ],
    "x": [0.45, 0.0, 0.3, 0.6, 0.9],
}


@needs_node
@pytest.mark.parametrize(
    ("room", "lone"),
    [(INSIDE, 4), (INSIDE_FIRST, 0)],
    ids=["small last", "small first"],
)
def test_where_frames_overlap_the_smaller_device_is_the_one_meant(
    room: dict, lone: int
) -> None:
    out = arrange(
        f"""
        button.click();
        await frames();
        edit.click();
        await frames();
        calls.arcs.length = 0;
        send(new Array(15).fill(255));
        await frames();
        const first = cores();
        // The point is in the frame of the long mat and in that of the lone LED in the middle of it
        canvas.listeners.pointerdown(mouse(first[{lone}].x, first[{lone}].y));
        canvas.listeners.pointermove(mouse(first[{lone}].x, first[{lone}].y - 50));
        canvas.listeners.pointerup(mouse(first[{lone}].x, first[{lone}].y - 50));
        await frames();
        console.log(JSON.stringify({{ moved: Object.keys(JSON.parse(puts()[0].body).offsets) }}));
        """,
        room,
    )
    assert out["moved"] == ["aio"]


@needs_node
def test_the_server_is_read_again_without_undoing_a_drag_in_progress() -> None:
    out = arrange(
        """
        const first = await opened();
        const key = first[0];
        canvas.listeners.pointerdown(mouse(key.x, key.y));
        canvas.listeners.pointermove(mouse(key.x + 50, key.y));
        // The page reads the layout again, as it does every few seconds: the server has not heard yet
        calls.timers.find((t) => t.wait === 4000).fn();
        await frames();
        // Drawn again with nothing more done by the mouse: the device is still where it was dragged to
        calls.arcs.length = 0;
        lit(4);
        await frames();
        console.log(JSON.stringify({ x: [key.x, cores()[0].x] }));
        """
    )
    assert out["x"][1] == pytest.approx(out["x"][0] + 50)


@needs_node
def test_the_answer_to_a_save_does_not_undo_the_next_drag_already_begun() -> None:
    out = arrange(
        """
        const first = await opened();
        const key = first[0];
        const wall = first[2];
        // One device let go of (the save is on its way), and at once another one taken
        canvas.listeners.pointerdown(mouse(key.x, key.y));
        canvas.listeners.pointermove(mouse(key.x + 60, key.y));
        canvas.listeners.pointerup(mouse(key.x + 60, key.y));
        canvas.listeners.pointerdown(mouse(wall.x, wall.y));
        canvas.listeners.pointermove(mouse(wall.x, wall.y + 40));
        // Now the server's answer to the first one arrives
        await frames();
        calls.arcs.length = 0;
        lit(4);
        await frames();
        console.log(JSON.stringify({ wall: [wall.y, cores()[2].y] }));
        """
    )
    assert out["wall"][1] == pytest.approx(out["wall"][0] + 40)


@needs_node
def test_the_layout_the_server_answers_with_is_taken_as_it_is_and_said() -> None:
    out = arrange(
        """
        calls.answer = (url, options) => {
          if (!options || options.method !== "PUT") return layout;
          const moved = JSON.parse(options.body).offsets;
          const next = JSON.parse(JSON.stringify(layout));
          next.offsets.keyboard = moved.keyboard;
          next.x = next.x.map((x, i) => (i < 2 ? x + moved.keyboard[0] : x));
          return next;
        };
        const first = await opened();
        const key = first[0];
        canvas.listeners.pointerdown(mouse(key.x, key.y));
        canvas.listeners.pointermove(mouse(key.x + 60, key.y));
        canvas.listeners.pointerup(mouse(key.x + 60, key.y));
        await frames();
        await frames();
        calls.arcs.length = 0;
        lit(4);
        await frames();
        console.log(JSON.stringify({ status: status.textContent, x: [first[0].x, cores()[0].x] }));
        """
    )
    assert out["status"] == "Disposition enregistrée"
    # Drawn by the server's layout now, which has the keyboard where it was dragged to
    # (the room may be zoomed to fit, so only its being further right counts)
    assert out["x"][1] > out["x"][0]


@needs_node
def test_a_layout_that_cannot_be_saved_is_said_and_a_refusal_too() -> None:
    out = arrange(
        """
        const first = await opened();
        const key = first[0];
        calls.answer = (url, options) => (options && options.method === "PUT" ? new Error("down") : layout);
        canvas.listeners.pointerdown(mouse(key.x, key.y));
        canvas.listeners.pointermove(mouse(key.x + 60, key.y));
        canvas.listeners.pointerup(mouse(key.x + 60, key.y));
        await frames();
        const failed = status.textContent;
        calls.answer = (url, options) => (options && options.method === "PUT" ? { status: "failed" } : layout);
        canvas.listeners.pointerdown(mouse(key.x + 60, key.y));
        canvas.listeners.pointermove(mouse(key.x + 90, key.y));
        canvas.listeners.pointerup(mouse(key.x + 90, key.y));
        await frames();
        console.log(JSON.stringify({ failed, refused: status.textContent }));
        """
    )
    assert out["failed"] == "Impossible d'enregistrer la disposition"
    assert out["refused"] == "Disposition refusée"


@needs_node
def test_the_reset_puts_every_device_back_in_its_place() -> None:
    out = arrange(
        """
        await opened();
        reset.click();
        await frames();
        console.log(JSON.stringify({ puts: puts().map((p) => JSON.parse(p.body)) }));
        """
    )
    assert out["puts"] == [{"offsets": {}}]


@needs_node
def test_closing_the_panel_ends_the_arranging() -> None:
    out = arrange(
        """
        await opened();
        close.click();
        await frames();
        button.click();
        await frames();
        console.log(JSON.stringify({ hint: hint.style.display, pressed: edit.attrs["aria-pressed"] }));
        """
    )
    assert out == {"hint": "none", "pressed": "false"}
