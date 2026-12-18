"""What a Room effect silenced can be put back."""

from __future__ import annotations

import json
from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest

from ledfx.api.room_restore import RoomRestoreEndpoint
from ledfx.configuration.fields import VirtualIdStr
from ledfx.errors import Conflict, SafeMode
from ledfx.virtuals import Virtual, Virtuals, _share_pixels
from tests.test_room_virtual import GEAR, build_core, running
from tests.test_utilities.virtuals_core import (
    add_virtual,
    enter_safe_mode,
    stop_virtuals,
)

# Two effects that are not Room effects, to tell apart on the devices
KEYS = {"type": "rainbow", "config": {"speed": 2.5}}
GEARS = {"type": "desk_sweep", "config": {}}


@pytest.fixture
def core(monkeypatch: pytest.MonkeyPatch) -> Iterator[MagicMock]:
    """The room, and a strip that is not part of it."""
    ledfx = build_core(monkeypatch, **GEAR, **{"sous-le-lit": 122})
    ledfx.virtuals.ensure_room()
    yield ledfx
    stop_virtuals(ledfx)


def device(core: MagicMock, name: str, effect: dict | None = KEYS) -> Virtual:
    """A virtual of one device, playing an effect."""
    return add_virtual(
        core, name, name.title(), [[name, 0, GEAR[name] - 1, False]], effect=effect
    )


def room_of(core: MagicMock) -> Virtual:
    room = core.virtuals.room_virtual()
    assert room is not None
    return room


def start_room_effect(core: MagicMock, effect: str = "room_mosaic") -> None:
    """A Room effect, and what it does to the virtuals it covers: they are paused (their
    effect and their stored 'playing' stay), as the devices do when it takes them."""
    core.virtuals.set_effect(VirtualIdStr(room_of(core).id), effect, None)
    for virtual in core.virtuals.values():
        if virtual is not room_of(core):
            virtual.active = False


def silenced(core: MagicMock) -> list[str]:
    return [virtual.id for virtual in core.virtuals.silenced_in_room()]


# ---- which virtuals were silenced --------------------------------------------------------


def test_the_virtuals_a_room_effect_paused_are_the_silenced_ones(
    core: MagicMock,
) -> None:
    device(core, "clavier")
    device(core, "ram", GEARS)
    assert silenced(core) == []
    start_room_effect(core)
    assert sorted(silenced(core)) == ["clavier", "ram"]


def test_a_virtual_that_plays_is_not_silenced(core: MagicMock) -> None:
    device(core, "clavier")
    device(core, "ram", GEARS)
    start_room_effect(core)
    core.virtuals.set_runtime_active(VirtualIdStr("clavier"), True)
    assert silenced(core) == ["ram"]


def test_a_virtual_whose_effect_was_cleared_is_not_silenced(core: MagicMock) -> None:
    device(core, "clavier")
    device(core, "ram", GEARS)
    start_room_effect(core)
    core.virtuals.clear_effect(VirtualIdStr("clavier"))
    assert silenced(core) == ["ram"]


def test_a_virtual_without_an_effect_is_not_silenced(core: MagicMock) -> None:
    device(core, "clavier")
    device(core, "ram", None)
    start_room_effect(core)
    assert silenced(core) == ["clavier"]


def test_a_virtual_the_user_stopped_is_not_silenced(core: MagicMock) -> None:
    device(core, "clavier")
    device(core, "ram", GEARS)
    core.virtuals.set_active(VirtualIdStr("ram"), False)
    start_room_effect(core)
    assert silenced(core) == ["clavier"]


def test_a_virtual_outside_the_room_is_not_silenced(core: MagicMock) -> None:
    device(core, "clavier")
    bed = add_virtual(
        core,
        "sous-le-lit",
        "Sous le lit",
        [["sous-le-lit", 0, 121, False]],
        effect=KEYS,
    )
    start_room_effect(core)
    assert bed.active is False
    assert silenced(core) == ["clavier"]


def test_a_virtual_on_some_room_devices_is_silenced_too(core: MagicMock) -> None:
    add_virtual(
        core,
        "mixed",
        "Mixed",
        [["clavier", 0, 133, False], ["sous-le-lit", 0, 121, False]],
        effect=GEARS,
    )
    start_room_effect(core)
    assert silenced(core) == ["mixed"]


def test_the_room_itself_is_never_silenced(core: MagicMock) -> None:
    device(core, "clavier")
    start_room_effect(core)
    core.virtuals.set_runtime_active(VirtualIdStr(room_of(core).id), False)
    assert room_of(core).id not in silenced(core)


def test_a_virtual_that_another_one_has_the_devices_of_is_not_silenced(
    core: MagicMock,
) -> None:
    """Two virtuals that overlap by design: the one that does not play is not 'silenced'."""
    device(core, "clavier")
    add_virtual(
        core,
        "clavier-et-ram",
        "Clavier et RAM",
        [["clavier", 0, 133, False], ["ram", 0, 39, False]],
        effect=GEARS,
    )
    core.virtuals.set_runtime_active(VirtualIdStr("clavier-et-ram"), False)
    assert silenced(core) == []
    # ... until the one that has them stops too: then the room is what silenced them
    core.virtuals.set_runtime_active(VirtualIdStr("clavier"), False)
    assert sorted(silenced(core)) == ["clavier", "clavier-et-ram"]


def test_a_virtual_on_other_pixels_of_a_device_is_not_blocked_by_one_that_plays(
    core: MagicMock,
) -> None:
    add_virtual(core, "ram-a", "A", [["ram", 0, 19, False]], effect=KEYS)
    add_virtual(core, "ram-b", "B", [["ram", 20, 39, False]], effect=GEARS)
    core.virtuals.set_runtime_active(VirtualIdStr("ram-b"), False)
    assert silenced(core) == ["ram-b"]


def test_virtuals_share_pixels_when_a_pixel_of_a_device_is_in_both() -> None:
    def virtual(*segments: tuple[str, int, int]) -> Virtual:
        made = MagicMock()
        made.segments = [(name, start, end, False) for name, start, end in segments]
        return made

    assert _share_pixels(virtual(("a", 0, 9)), virtual(("a", 9, 20)))
    assert _share_pixels(virtual(("a", 9, 20)), virtual(("a", 0, 9)))
    assert _share_pixels(virtual(("a", 0, 9)), virtual(("b", 0, 3), ("a", 3, 4)))
    assert not _share_pixels(virtual(("a", 0, 9)), virtual(("a", 10, 20)))
    assert not _share_pixels(virtual(("a", 10, 20)), virtual(("a", 0, 9)))
    assert not _share_pixels(virtual(("a", 0, 9)), virtual(("b", 0, 9)))
    # A segment given backwards is the same pixels
    assert _share_pixels(virtual(("a", 9, 0)), virtual(("a", 5, 6)))
    assert _share_pixels(virtual(("a", 5, 6)), virtual(("a", 9, 0)))
    assert not _share_pixels(virtual(("a", 9, 5)), virtual(("a", 0, 4)))
    assert not _share_pixels(virtual(), virtual(("a", 0, 9)))


# ---- putting back ------------------------------------------------------------------------


def test_the_silenced_play_again_with_their_effect_and_the_room_stops(
    core: MagicMock,
) -> None:
    keys = device(core, "clavier")
    ram = device(core, "ram", GEARS)
    start_room_effect(core)
    result = core.virtuals.restore_room_virtuals()
    assert sorted(result.restored) == ["clavier", "ram"]
    assert result.skipped == {}
    assert keys.active and ram.active
    assert running(keys) == "rainbow"
    assert keys.active_effect.config.speed == 2.5
    assert running(ram) == "desk_sweep"
    assert running(room_of(core)) is None


def test_playing_again_is_stored(core: MagicMock) -> None:
    keys = device(core, "clavier")
    start_room_effect(core)
    core.virtuals.restore_room_virtuals()
    assert keys.entry is not None and keys.entry.active
    assert keys.entry.effect is not None and keys.entry.effect.type == "rainbow"
    assert silenced(core) == []


def test_putting_back_twice_changes_nothing_the_second_time(core: MagicMock) -> None:
    device(core, "clavier")
    start_room_effect(core)
    core.virtuals.restore_room_virtuals()
    again = core.virtuals.restore_room_virtuals()
    assert again.restored == [] and again.skipped == {}


def test_nothing_silenced_nothing_changes_and_the_room_keeps_playing(
    core: MagicMock,
) -> None:
    start_room_effect(core)
    result = core.virtuals.restore_room_virtuals()
    assert result.restored == [] and result.skipped == {}
    assert running(room_of(core)) == "room_mosaic"


def test_a_virtual_that_plays_is_left_as_it_is(core: MagicMock) -> None:
    keys = device(core, "clavier")
    device(core, "ram", GEARS)
    start_room_effect(core)
    core.virtuals.set_runtime_active(VirtualIdStr("clavier"), True)
    effect = keys.active_effect
    result = core.virtuals.restore_room_virtuals()
    assert result.restored == ["ram"]
    assert keys.active_effect is effect


def test_the_room_effect_stops_even_when_something_else_has_the_devices_now(
    core: MagicMock,
) -> None:
    device(core, "clavier")
    device(core, "ram", GEARS)
    start_room_effect(core)
    # The room's effect is still there, paused, while the keyboard plays on its own
    core.virtuals.set_runtime_active(VirtualIdStr("clavier"), True)
    assert running(room_of(core)) == "room_mosaic"
    core.virtuals.restore_room_virtuals()
    assert running(room_of(core)) is None


def test_an_effect_of_the_room_that_is_not_a_room_effect_is_left_alone(
    core: MagicMock,
) -> None:
    device(core, "clavier")
    start_room_effect(core)
    core.virtuals.set_effect(VirtualIdStr(room_of(core).id), "desk_sweep", None)
    core.virtuals.restore_room_virtuals()
    assert running(room_of(core)) == "desk_sweep"


def test_a_virtual_that_cannot_play_is_skipped_and_the_others_come_back(
    core: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    device(core, "clavier")
    ram = device(core, "ram", GEARS)
    start_room_effect(core)
    real = Virtuals.set_active

    def refuse_ram(self: Virtuals, virtual_id: VirtualIdStr, active: bool) -> Virtual:
        if virtual_id == "ram":
            raise Conflict("the device is gone")
        return real(self, virtual_id, active)

    monkeypatch.setattr(Virtuals, "set_active", refuse_ram)
    result = core.virtuals.restore_room_virtuals()
    assert result.restored == ["clavier"]
    assert result.skipped == {"ram": "the device is gone"}
    assert not ram.active


def test_in_safe_mode_nothing_is_put_back(core: MagicMock) -> None:
    keys = device(core, "clavier")
    start_room_effect(core)
    enter_safe_mode(core)
    with pytest.raises(SafeMode):
        core.virtuals.restore_room_virtuals()
    assert not keys.active
    assert running(room_of(core)) == "room_mosaic"


def test_in_safe_mode_the_call_is_refused_even_with_nothing_silenced(
    core: MagicMock,
) -> None:
    enter_safe_mode(core)
    with pytest.raises(SafeMode):
        core.virtuals.restore_room_virtuals()


# ---- the endpoint ------------------------------------------------------------------------


def test_the_endpoint_lists_the_silenced_with_the_effect_they_would_play(
    core: MagicMock,
) -> None:
    device(core, "clavier")
    endpoint = RoomRestoreEndpoint(core)
    assert endpoint.describe() == {"paused": []}
    start_room_effect(core)
    assert endpoint.describe() == {
        "paused": [
            {
                "virtual_id": "clavier",
                "name": "Clavier",
                "effect": "rainbow",
                "effect_name": core.effects.get_class("rainbow").NAME,
            }
        ]
    }


async def test_asking_answers_with_that_list(core: MagicMock) -> None:
    device(core, "clavier")
    start_room_effect(core)
    endpoint = RoomRestoreEndpoint(core)
    response = await endpoint.get()
    assert json.loads(response.text) == endpoint.describe()


async def test_posting_puts_them_back_and_says_which(core: MagicMock) -> None:
    keys = device(core, "clavier")
    start_room_effect(core)
    response = await RoomRestoreEndpoint(core).post()
    assert json.loads(response.text) == {
        "restored": [{"virtual_id": "clavier", "name": "Clavier"}],
        "skipped": [],
    }
    assert keys.active
    assert running(room_of(core)) is None


async def test_posting_with_nothing_silenced_says_so(core: MagicMock) -> None:
    response = await RoomRestoreEndpoint(core).post()
    assert json.loads(response.text) == {"restored": [], "skipped": []}


async def test_posting_names_what_could_not_be_put_back(
    core: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    device(core, "clavier")
    start_room_effect(core)

    def refuse(self: Virtuals, virtual_id: VirtualIdStr, active: bool) -> Virtual:
        raise Conflict("no segments")

    monkeypatch.setattr(Virtuals, "set_active", refuse)
    response = await RoomRestoreEndpoint(core).post()
    assert json.loads(response.text) == {
        "restored": [],
        "skipped": [{"virtual_id": "clavier", "reason": "no segments"}],
    }


def test_the_endpoint_is_registered() -> None:
    from ledfx.api import RestEndpoint

    paths = {cls.ENDPOINT_PATH for cls in RestEndpoint.registry().values()}
    assert "/api/room/restore" in paths
