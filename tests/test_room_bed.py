"""The strip under the bed ("Sous le lit", the ruban device) is part of the room."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import MagicMock

import numpy as np
import pytest

from ledfx.api.room import DEVICE_NAMES, RoomEndpoint
from ledfx.configuration.fields import VirtualIdStr
from ledfx.effects.utils.corsair import (
    BED_HEIGHT,
    BED_LEDS,
    DESK_SPANS,
    MOVABLE,
    ROOM_HEIGHT,
    WALL_LEDS,
    room_layout,
    set_device_offsets,
)
from ledfx.room import ROOM_DEVICES, ROOM_EXTRA_DEVICES, ROOM_MEMBERS
from tests.test_custom_effects import FPS, frame
from tests.test_room_effects import COUNT as WITHOUT_BED
from tests.test_room_effects import ROOM_EFFECTS, make, song
from tests.test_room_virtual import EVERYTHING, GEAR, build_core, running
from tests.test_utilities.virtuals_core import add_virtual, stop_virtuals

COUNT = WITHOUT_BED + BED_LEDS
ROOM = room_layout(COUNT)
BED = ROOM.bed
BED_SEGMENT = ("ruban", 0, BED_LEDS - 1, False)


@pytest.fixture(autouse=True)
def devices_in_place() -> Iterator[None]:
    set_device_offsets({})
    yield
    set_device_offsets({})


@pytest.fixture
def core(monkeypatch: pytest.MonkeyPatch) -> Iterator[MagicMock]:
    """The whole room with the strip under the bed."""
    ledfx = build_core(monkeypatch, **GEAR, ruban=BED_LEDS)
    yield ledfx
    stop_virtuals(ledfx)


# ---- the layout --------------------------------------------------------------------------


def test_the_bed_comes_after_the_wall_in_the_room_of_every_device() -> None:
    assert ROOM_EXTRA_DEVICES == ("ruban",)
    assert ROOM_MEMBERS == ROOM_DEVICES + ("ruban",)
    assert BED_LEDS == 122
    assert COUNT == 534
    assert np.bincount(ROOM.rig.stage).tolist() == [134, 16, 48, 24, 40, 150, 122]
    assert BED.sum() == BED_LEDS
    assert BED[WITHOUT_BED:].all()
    assert not BED[:WITHOUT_BED].any()
    assert "bed" in MOVABLE


def test_the_room_without_the_bed_is_what_it_was() -> None:
    before = room_layout(WITHOUT_BED)
    assert not before.bed.any()
    assert before.wall.sum() == WALL_LEDS
    assert np.array_equal(ROOM.x[:WITHOUT_BED], before.x)
    assert np.array_equal(ROOM.height[:WITHOUT_BED], before.height)
    assert np.array_equal(ROOM.wall[:WITHOUT_BED], before.wall)


def test_the_wall_is_still_only_the_wall() -> None:
    assert ROOM.wall.sum() == WALL_LEDS
    assert not ROOM.wall[BED].any()
    assert ROOM.wall[262:WITHOUT_BED].all()
    # Only the wall has a place along itself
    assert (ROOM.across[BED] == 0).all()


def test_the_bed_is_low_in_the_room_under_everything_else() -> None:
    assert (ROOM.height[BED] == BED_HEIGHT).all()
    assert ROOM.height[BED].max() < ROOM.height[~BED].min()
    left, right = DESK_SPANS["bed"]
    assert ROOM.x[BED].min() == pytest.approx(left)
    assert ROOM.x[BED].max() == pytest.approx(right)
    # Along it from one end to the other
    assert (np.diff(ROOM.x[BED]) > 0).all()


def test_the_bed_is_to_the_left_of_the_pc_and_lower_than_it() -> None:
    pc = ROOM.pc
    assert ROOM.x[BED].max() < ROOM.x[pc].min()
    assert ROOM.height[BED].max() < ROOM.height[pc].min()


def test_the_bed_follows_the_bass_like_the_wall() -> None:
    assert (ROOM.rig.band[BED] == ROOM.rig.band[ROOM.wall][0]).all()


def test_the_chain_goes_on_from_the_wall_to_the_bed() -> None:
    wall = np.flatnonzero(ROOM.wall)
    assert (np.diff(ROOM.path[BED]) > 0).all()
    assert ROOM.path[BED].max() == 1
    # The bed's end of the chain is after the wall's
    assert ROOM.path[BED].min() > ROOM.path[wall].max()
    assert (np.diff(ROOM.path[~ROOM.wall & ~BED]) > 0).all()


def test_the_pc_is_neither_the_wall_nor_the_bed() -> None:
    assert not (ROOM.pc & BED).any()
    assert not (ROOM.pc & ROOM.wall).any()
    # What the bass makes starts from the same place with or without the bed
    before = room_layout(WITHOUT_BED)
    assert np.array_equal(ROOM.pc[:WITHOUT_BED], before.pc)
    assert ROOM.pc.sum() == before.pc.sum() == 112


def test_the_bed_can_be_moved_like_the_other_devices() -> None:
    assert set_device_offsets({"bed": (0.2, 0.1)})
    moved = room_layout(COUNT)
    assert np.allclose((moved.x - ROOM.x)[BED], 0.2)
    assert np.allclose((moved.height - ROOM.height)[BED], 0.1 / ROOM_HEIGHT)
    assert np.array_equal(moved.x[~BED], ROOM.x[~BED])
    assert np.array_equal(moved.height[~BED], ROOM.height[~BED])


# ---- the effects -------------------------------------------------------------------------


@pytest.mark.parametrize("effect", ROOM_EFFECTS, ids=lambda cls: cls.__name__)
def test_every_room_effect_lights_the_bed_with_the_rest_of_the_room(
    effect: type,
) -> None:
    instance = make(effect, COUNT)
    played = np.array([frame(instance, song(i)).copy() for i in range(4 * FPS)])
    assert played.shape == (4 * FPS, COUNT, 3)
    assert np.isfinite(played).all()
    assert played[:, :WITHOUT_BED].max() > 100
    assert played[:, BED].max() > 40, f"{effect.__name__} never lights the bed"


# ---- the room virtual --------------------------------------------------------------------


def test_the_room_virtual_runs_the_bed_after_the_wall(core: MagicMock) -> None:
    room = core.virtuals.ensure_room()
    assert room is not None
    assert [tuple(segment) for segment in room.segments] == [*EVERYTHING, BED_SEGMENT]
    assert room.pixel_count == COUNT
    assert core.virtuals.ensure_room() is room


def test_the_room_stays_without_the_bed_while_the_device_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledfx = build_core(monkeypatch, **GEAR)
    try:
        room = ledfx.virtuals.ensure_room()
        assert room is not None
        assert [tuple(segment) for segment in room.segments] == EVERYTHING
    finally:
        stop_virtuals(ledfx)


def test_the_room_made_before_the_bed_took_it_in_keeps_its_effect(
    core: MagicMock,
) -> None:
    older = add_virtual(
        core,
        "bureau-mur",
        "Bureau + led du mur",
        [list(s) for s in EVERYTHING],
        effect={"type": "room_mosaic", "config": {"speed": 3.0}},
    )
    assert older.pixel_count == WITHOUT_BED
    room = core.virtuals.ensure_room()
    assert room is older
    assert [tuple(segment) for segment in room.segments] == [*EVERYTHING, BED_SEGMENT]
    assert room.pixel_count == COUNT
    assert running(room) == "room_mosaic"
    assert room.active_effect.config.speed == 3.0
    assert room.entry is not None
    assert [tuple(segment) for segment in room.entry.segments] == [
        *EVERYTHING,
        BED_SEGMENT,
    ]
    assert len([v for v in core.virtuals.values() if v.name == room.name]) == 1


def test_a_room_effect_chosen_on_the_bed_runs_on_the_whole_room(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    bed = add_virtual(core, "ruban", "Sous le lit", [list(BED_SEGMENT)])
    assert core.virtuals.set_effect(VirtualIdStr("ruban"), "room_mosaic", None) is room
    assert running(room) == "room_mosaic"
    assert running(bed) is None


def test_the_other_effects_stay_on_the_bed(core: MagicMock) -> None:
    room = core.virtuals.ensure_room()
    bed = add_virtual(core, "ruban", "Sous le lit", [list(BED_SEGMENT)])
    assert core.virtuals.set_effect(VirtualIdStr("ruban"), "rainbow", None) is bed
    assert running(bed) == "rainbow"
    assert running(room) is None


def test_a_room_effect_pauses_the_bed_and_the_bed_can_be_put_back(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    bed = add_virtual(
        core,
        "ruban",
        "Sous le lit",
        [list(BED_SEGMENT)],
        effect={"type": "rainbow", "config": {}},
    )
    core.virtuals.set_effect(VirtualIdStr(room.id), "room_mosaic", None)
    bed.active = False
    assert [virtual.id for virtual in core.virtuals.silenced_in_room()] == ["ruban"]
    restored = core.virtuals.restore_room_virtuals()
    assert restored.restored == ["ruban"]
    assert bed.active
    assert running(bed) == "rainbow"


# ---- the simulator -----------------------------------------------------------------------


def test_the_simulator_is_told_about_the_bed(core: MagicMock) -> None:
    core.virtuals.ensure_room()
    described = RoomEndpoint(core).describe()
    assert described["pixels"] == COUNT
    devices = described["devices"]
    assert [device["kind"] for device in devices][-2:] == ["wall", "bed"]
    assert devices[-1] == {
        "kind": "bed",
        "name": DEVICE_NAMES["bed"],
        "first": WITHOUT_BED,
        "count": BED_LEDS,
    }
    assert DEVICE_NAMES["bed"] == "Sous le lit"
    assert "bed" in described["offsets"]
    assert sum(described["wall"]) == WALL_LEDS
    assert min(described["y"]) == pytest.approx(round(BED_HEIGHT * ROOM_HEIGHT, 4))
