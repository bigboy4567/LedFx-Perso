"""Moving the devices of the room: the layout, the effects that follow it, and what is kept."""

from __future__ import annotations

import json
import logging
import types
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from ledfx.api.room import RoomEndpoint
from ledfx.effects.room_autopilot import RoomAutopilot
from ledfx.effects.room_build_drop import RoomBuildDrop
from ledfx.effects.room_drop import RoomDrop
from ledfx.effects.room_sections import RoomSections
from ledfx.effects.room_tunnel import RoomTunnel
from ledfx.effects.utils.corsair import (
    KEYBOARD_LEDS,
    MOVABLE,
    OFFSET_LIMITS,
    ROOM_HEIGHT,
    desk_layout,
    device_offsets,
    layout_version,
    room_layout,
    set_device_offsets,
)
from ledfx.effects.utils.structure import Structure
from ledfx.room import ROOM_LAYOUT_FILE, load_room_layout, save_room_layout
from tests.test_custom_effects import FPS, frame
from tests.test_room_effects import COUNT, ROOM_EFFECTS, STAGE, WALL, make, song

# Where each device's LEDs are, in the room of the tests
SLICES = {
    "keyboard": STAGE == 0,
    "mat": STAGE == 1,
    "fans": STAGE == 2,
    "aio": STAGE == 3,
    "ram": STAGE == 4,
    "wall": STAGE == 5,
}


@pytest.fixture(autouse=True)
def devices_in_place() -> Iterator[None]:
    set_device_offsets({})
    yield
    set_device_offsets({})


# ---- the layout --------------------------------------------------------------------------


def test_nothing_is_moved_to_begin_with() -> None:
    assert device_offsets() == {}
    assert set(MOVABLE) == set(SLICES)


@pytest.mark.parametrize("kind", MOVABLE)
def test_a_moved_device_goes_along_with_its_leds_and_nothing_else_does(
    kind: str,
) -> None:
    before = room_layout(COUNT)
    assert set_device_offsets({kind: (0.12, -0.06)})
    after = room_layout(COUNT)
    mine = SLICES[kind]
    assert np.allclose((after.x - before.x)[mine], 0.12)
    assert np.allclose((after.height - before.height)[mine], -0.06 / ROOM_HEIGHT)
    assert np.array_equal(after.x[~mine], before.x[~mine])
    assert np.array_equal(after.height[~mine], before.height[~mine])
    # The order of the LEDs along the chain, and how far along the wall each is, are not places
    assert np.array_equal(after.path, before.path)
    assert np.array_equal(after.across, before.across)
    assert np.array_equal(after.wall, before.wall)


def test_the_desk_effects_follow_the_same_places() -> None:
    before = desk_layout(262)
    set_device_offsets({"keyboard": (0.1, 0.0), "fans": (-0.05, 0.0)})
    after = desk_layout(262)
    assert np.allclose((after.x - before.x)[STAGE[:262] == 0], 0.1)
    assert np.allclose((after.x - before.x)[STAGE[:262] == 2], -0.05)
    assert np.array_equal(after.x[STAGE[:262] == 4], before.x[STAGE[:262] == 4])


def test_the_keyboard_is_moved_up_too_though_its_heights_are_its_own() -> None:
    before = room_layout(COUNT).height[:KEYBOARD_LEDS]
    set_device_offsets({"keyboard": (0.0, 0.3)})
    after = room_layout(COUNT).height[:KEYBOARD_LEDS]
    assert np.allclose(after - before, 0.3 / ROOM_HEIGHT)
    # The rows are still where they were from each other
    assert np.allclose(np.diff(np.sort(after)), np.diff(np.sort(before)))


def test_a_device_is_kept_inside_the_limits_and_what_is_no_device_is_ignored() -> None:
    set_device_offsets(
        {
            "ram": (50, -50),
            "mat": (float("nan"), 0.1),
            "toaster": (0.3, 0.3),
            "wall": (0.0, 0.0),
        }
    )
    assert device_offsets() == {
        "ram": (OFFSET_LIMITS[0], -OFFSET_LIMITS[1]),
        "mat": (0.0, 0.1),
    }


def test_the_layout_version_changes_when_a_device_moves_and_only_then() -> None:
    start = layout_version()
    assert set_device_offsets({"keyboard": (0.1, 0.1)})
    moved = layout_version()
    assert moved != start
    # The same places again: nothing was moved, nothing to work out again
    assert not set_device_offsets({"keyboard": (0.1, 0.1)})
    assert layout_version() == moved
    # A device left out is put back
    assert set_device_offsets({})
    assert layout_version() != moved
    assert device_offsets() == {}


def test_the_offsets_that_are_read_cannot_be_changed_by_changing_the_copy() -> None:
    set_device_offsets({"keyboard": (0.1, 0.1)})
    copy = device_offsets()
    copy["keyboard"] = (9, 9)
    assert device_offsets() == {"keyboard": (0.1, 0.1)}


def test_a_strip_that_is_no_part_of_the_gear_has_nothing_to_move() -> None:
    before = room_layout(100)
    set_device_offsets({"keyboard": (0.5, 0.5), "wall": (0.5, 0.5)})
    assert np.array_equal(room_layout(100).x, before.x)


# ---- the effects follow ------------------------------------------------------------------


@pytest.mark.parametrize("cls", ROOM_EFFECTS, ids=lambda cls: cls.__name__)
def test_every_room_effect_draws_valid_frames_with_the_devices_moved_anywhere(
    cls: type,
) -> None:
    set_device_offsets(
        {kind: (OFFSET_LIMITS[0], -OFFSET_LIMITS[1]) for kind in MOVABLE}
    )
    effect = make(cls, COUNT)
    for index in range(60):
        pixels = frame(effect, song(index))
        assert np.isfinite(pixels).all()
        assert 0 <= pixels.min() and pixels.max() <= 255
    set_device_offsets(
        {kind: (-OFFSET_LIMITS[0], OFFSET_LIMITS[1]) for kind in MOVABLE}
    )
    for index in range(60):
        pixels = frame(effect, song(index))
        assert np.isfinite(pixels).all()


@pytest.mark.parametrize("cls", [RoomTunnel, RoomSections, RoomDrop, RoomBuildDrop])
def test_a_running_effect_works_its_places_out_again_when_a_device_is_moved(
    cls: type,
) -> None:
    effect = make(cls, COUNT)
    for index in range(2 * FPS):
        frame(effect, song(index))
    before = effect.x.copy() if cls is not RoomDrop else effect._room.x.copy()
    set_device_offsets({"keyboard": (0.2, 0.0)})
    frame(effect, song(2 * FPS))
    after = effect.x if cls is not RoomDrop else effect._room.x
    assert np.allclose((after - before)[STAGE == 0], 0.2)
    assert np.array_equal(after[STAGE != 0], before[STAGE != 0])


def test_it_goes_on_with_the_music_it_was_playing_and_not_from_the_start() -> None:
    effect = make(RoomTunnel, COUNT)
    for index in range(4 * FPS):
        frame(effect, song(index))
    cycle, mood, alive = effect.cycle, effect.mood.copy(), effect.alive
    set_device_offsets({"ram": (0.1, 0.1)})
    frame(effect, song(4 * FPS))
    # (a frame later, on the same beat clock and the same levels, give or take that frame)
    assert effect.cycle == pytest.approx(cycle, abs=0.2)
    assert effect.alive == pytest.approx(alive, abs=0.05)
    assert np.allclose(effect.mood, mood, atol=0.3)
    assert effect.song.beats > 0


def test_an_effect_is_not_started_over_while_the_devices_stay_where_they_are(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    effect = make(RoomSections, COUNT)
    frame(effect, song(0))
    started = []
    original = RoomSections.begin
    monkeypatch.setattr(
        RoomSections, "begin", lambda self: (started.append(1), original(self))[1]
    )
    for index in range(1, 60):
        frame(effect, song(index))
    assert started == []
    set_device_offsets({"aio": (0.1, 0.0)})
    frame(effect, song(60))
    # (starting an effect works the places out for each of its parent classes: more than once)
    once = len(started)
    assert once >= 1
    for index in range(61, 120):
        frame(effect, song(index))
    assert len(started) == once


def test_an_effect_started_after_the_move_has_the_new_places_from_its_first_frame() -> (
    None
):
    set_device_offsets({"wall": (-0.3, 0.1)})
    effect = make(RoomTunnel, COUNT)
    base = room_layout(COUNT)
    assert np.allclose((effect.x - base.x)[WALL], 0.0)
    set_device_offsets({})
    assert np.allclose(room_layout(COUNT).x[WALL] - effect.x[WALL], 0.3)
    frame(effect, song(0))
    assert np.allclose(effect.x[WALL], room_layout(COUNT).x[WALL])


def test_what_the_autopilot_plays_follows_the_move_too() -> None:
    effect = make(
        RoomAutopilot, COUNT, calm_effect="Room Tunnel", groove_effect="Room Tunnel"
    )
    for index in range(2 * FPS):
        frame(effect, song(index))
    first = effect._child
    assert first is not None
    set_device_offsets({"keyboard": (0.25, 0.0)})
    for index in range(10):
        frame(effect, song(2 * FPS + index))
    child = effect._child
    assert child is not None
    assert np.allclose(child.x[STAGE == 0] - room_layout(COUNT).x[STAGE == 0], 0.0)


def test_a_structure_lent_to_an_effect_is_still_lent_after_the_move() -> None:
    effect = make(RoomBuildDrop, COUNT)
    lent = Structure()
    effect.borrow(lent)
    frame(effect, song(0))
    set_device_offsets({"fans": (0.1, 0.1)})
    frame(effect, song(1))
    assert effect.structure is lent
    assert effect._borrowed


# ---- what is kept ------------------------------------------------------------------------


def test_the_places_are_kept_and_found_again(tmp_path: Path) -> None:
    save_room_layout(str(tmp_path), {"keyboard": (0.1, -0.2), "wall": (0.3, 0.05)})
    assert json.loads((tmp_path / ROOM_LAYOUT_FILE).read_text("utf-8")) == {
        "offsets": {"keyboard": [0.1, -0.2], "wall": [0.3, 0.05]}
    }
    assert not list(tmp_path.glob("*.tmp"))
    load_room_layout(str(tmp_path))
    assert device_offsets() == {"keyboard": (0.1, -0.2), "wall": (0.3, 0.05)}


def test_with_every_device_in_its_place_there_is_nothing_to_keep(
    tmp_path: Path,
) -> None:
    save_room_layout(str(tmp_path), {"keyboard": (0.1, 0.0)})
    assert (tmp_path / ROOM_LAYOUT_FILE).exists()
    save_room_layout(str(tmp_path), {})
    assert not (tmp_path / ROOM_LAYOUT_FILE).exists()
    save_room_layout(str(tmp_path), {})  # (nothing to remove: no complaint)


def test_without_a_saved_layout_the_devices_stay_where_they_are(tmp_path: Path) -> None:
    load_room_layout(str(tmp_path))
    assert device_offsets() == {}


@pytest.mark.parametrize(
    "content",
    [
        "not json at all",
        "[]",
        '{"offsets": 3}',
        '{"offsets": {"keyboard": "left"}}',
        '{"nothing": 1}',
        "",
    ],
)
def test_a_saved_layout_that_cannot_be_read_is_reported_and_changes_nothing(
    tmp_path: Path, content: str, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / ROOM_LAYOUT_FILE).write_text(content, encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        load_room_layout(str(tmp_path))
    assert device_offsets() == {}
    assert "room layout" in caplog.text


def test_the_core_loads_the_places_before_the_effects_start() -> None:
    source = (Path(__file__).resolve().parent.parent / "ledfx" / "core.py").read_text(
        "utf-8"
    )
    assert source.index("load_room_layout(self.config_dir)") < source.index(
        "self.virtuals.create_from_config("
    )


# ---- the endpoint ------------------------------------------------------------------------


async def served(config_dir: str) -> TestClient:
    room = types.SimpleNamespace(
        id="room", name="Room", pixel_count=COUNT, active_effect=None
    )
    core = types.SimpleNamespace(
        config_dir=config_dir,
        events=types.SimpleNamespace(),
        virtuals=types.SimpleNamespace(room_virtual=lambda: room),
    )
    endpoint = RoomEndpoint(core)
    app = web.Application()
    app.router.add_route("*", "/api/room", endpoint.handler)
    client = TestClient(TestServer(app))
    await client.start_server()
    return client


async def test_the_devices_are_moved_through_the_endpoint_and_kept(
    tmp_path: Path,
) -> None:
    client = await served(str(tmp_path))
    try:
        answer = await client.put(
            "/api/room", json={"offsets": {"keyboard": [0.1, 0.2], "ram": [-0.3, 0.0]}}
        )
        assert answer.status == 200
        room = await answer.json()
        assert room["offsets"]["keyboard"] == [0.1, 0.2]
        assert room["offsets"]["ram"] == [-0.3, 0.0]
        assert room["offsets"]["wall"] == [0.0, 0.0]
        assert room["limits"] == list(OFFSET_LIMITS)
        assert device_offsets() == {"keyboard": (0.1, 0.2), "ram": (-0.3, 0.0)}
        assert json.loads((tmp_path / ROOM_LAYOUT_FILE).read_text("utf-8"))["offsets"][
            "ram"
        ] == [-0.3, 0.0]
        # The layout it describes is the moved one
        moved = np.array(room["x"])
        assert np.allclose(
            moved[STAGE == 0], room_layout(COUNT).x[STAGE == 0], atol=1e-4
        )
        # Asked again, it says the same; and with none moved, everything is back
        again = await (await client.get("/api/room")).json()
        assert again["offsets"] == room["offsets"]
        reset = await (await client.put("/api/room", json={"offsets": {}})).json()
        assert all(offset == [0.0, 0.0] for offset in reset["offsets"].values())
        assert device_offsets() == {}
        assert not (tmp_path / ROOM_LAYOUT_FILE).exists()
    finally:
        await client.close()


@pytest.mark.parametrize(
    "body",
    [
        {"offsets": {"toaster": [0, 0]}},
        {"offsets": {"keyboard": [0.1]}},
        {"offsets": {"keyboard": "left"}},
        {"offsets": [1, 2]},
        {"moved": {}},
        {"offsets": {}, "extra": 1},
        [],
        "keyboard",
    ],
)
async def test_a_request_that_does_not_say_where_devices_go_is_refused(
    tmp_path: Path, body: object
) -> None:
    client = await served(str(tmp_path))
    try:
        answer = await client.put("/api/room", json=body)
        # (a body that is no object is refused by the base, with a 200 for the page's snackbar)
        assert answer.status in (200, 400)
        assert (await answer.json())["status"] == "failed"
        assert device_offsets() == {}
        assert not (tmp_path / ROOM_LAYOUT_FILE).exists()
    finally:
        await client.close()


async def test_the_devices_are_moved_even_when_this_cannot_be_kept(
    tmp_path: Path,
) -> None:
    client = await served(str(tmp_path / "no" / "such" / "folder"))
    try:
        answer = await client.put(
            "/api/room", json={"offsets": {"keyboard": [0.1, 0.1]}}
        )
        assert answer.status == 500
        assert "could not be saved" in (await answer.json())["payload"]["reason"]
        assert device_offsets() == {"keyboard": (0.1, 0.1)}
    finally:
        await client.close()


async def test_the_offsets_asked_for_are_kept_inside_the_limits(tmp_path: Path) -> None:
    client = await served(str(tmp_path))
    try:
        room = await (
            await client.put("/api/room", json={"offsets": {"mat": [99, -99]}})
        ).json()
        assert room["offsets"]["mat"] == [OFFSET_LIMITS[0], -OFFSET_LIMITS[1]]
    finally:
        await client.close()
