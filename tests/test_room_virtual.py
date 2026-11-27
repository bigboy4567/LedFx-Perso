"""Choosing a Room effect on a virtual of room devices runs it on the whole room."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest

from ledfx.api.virtual_effects import EffectsEndpoint
from ledfx.api.virtual_presets import VirtualPresetsEndpoint
from ledfx.configuration.fields import VirtualIdStr
from ledfx.configuration.models import VirtualEntry
from ledfx.effects import DummyEffect, Effect
from ledfx.room import RETIRED_ROOM_EFFECTS, ROOM_DEVICES, is_room_effect
from ledfx.virtuals import Virtual
from tests.test_api_validation_responses import _call
from tests.test_room_effects import ROOM_EFFECTS
from tests.test_utilities.fake_ledfx import fake_ledfx
from tests.test_utilities.virtuals_core import (
    FakeDevice,
    FakeDevices,
    add_virtual,
    cfg,
    enter_safe_mode,
    install_virtuals,
    no_render,
    stop_virtuals,
)

GEAR = {
    "clavier": 134,
    "tapis-souris": 16,
    "ventilos": 48,
    "aio": 24,
    "ram": 40,
    "led-du-mur": 150,
}
EVERYTHING = [
    ("clavier", 0, 133, False),
    ("tapis-souris", 0, 15, False),
    ("ventilos", 0, 47, False),
    ("aio", 0, 23, False),
    ("ram", 0, 39, False),
    ("led-du-mur", 0, 149, False),
]


def build_core(monkeypatch: pytest.MonkeyPatch, **devices: int) -> MagicMock:
    monkeypatch.setattr(Virtual, "thread_function", no_render)
    ledfx = install_virtuals(fake_ledfx())
    ledfx.devices = FakeDevices(
        *(FakeDevice(ledfx, device, count) for device, count in devices.items())
    )
    return ledfx


@pytest.fixture
def core(monkeypatch: pytest.MonkeyPatch) -> Iterator[MagicMock]:
    """The whole room's devices, plus another strip that is not part of it."""
    ledfx = build_core(monkeypatch, **GEAR, **{"sous-le-lit": 122})
    yield ledfx
    stop_virtuals(ledfx)


def running(virtual: Virtual) -> str | None:
    effect = virtual.active_effect
    return None if effect is None or isinstance(effect, DummyEffect) else effect.type


# The type of each Room effect, as the API names it
ROOM_TYPES = sorted(
    type_id for type_id, cls in Effect.registry().items() if cls in set(ROOM_EFFECTS)
)


def test_the_room_effect_types_are_all_there() -> None:
    assert len(ROOM_TYPES) == len(ROOM_EFFECTS) == 38
    assert {"room_drop", "room_glitch", "room_sequencer", "room_tunnel"} <= set(
        ROOM_TYPES
    )


@pytest.mark.parametrize("effect", ROOM_TYPES)
def test_every_room_effect_runs_on_the_whole_room(core: MagicMock, effect: str) -> None:
    room = core.virtuals.ensure_room()
    add_virtual(core, "ram", "ram", [["ram", 0, 39, False]])
    assert core.virtuals.set_effect(VirtualIdStr("ram"), effect, None) is room
    assert running(room) == effect


def test_the_room_devices_are_the_gear_then_the_wall() -> None:
    assert ROOM_DEVICES == tuple(GEAR)


def test_only_the_room_effects_are_for_the_whole_room(core: MagicMock) -> None:
    effects = core.effects
    for room in ("room_sequencer", "room_drop", "room_glitch"):
        assert is_room_effect(effects.get_class(room)), room
    for other in ("desk_sweep", "rig_wave", "rainbow", "fan_liquid"):
        assert not is_room_effect(effects.get_class(other)), other


def test_the_room_virtual_is_made_when_it_is_missing(core: MagicMock) -> None:
    room = core.virtuals.ensure_room()
    assert room is not None
    assert [tuple(segment) for segment in room.segments] == EVERYTHING
    assert room.id in [entry.id for entry in core.config.virtuals]
    # It is made once
    assert core.virtuals.ensure_room() is room
    assert core.virtuals.room_virtual() is room
    assert len([v for v in core.virtuals.values() if v.name == room.name]) == 1


def test_a_virtual_that_already_runs_every_device_is_the_room(core: MagicMock) -> None:
    mine = add_virtual(
        core, "bureau-mur", "Bureau + mur", [list(s) for s in EVERYTHING]
    )
    assert core.virtuals.ensure_room() is mine
    assert len(list(core.virtuals.values())) == 1


def test_there_is_no_room_while_a_device_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gear = {name: count for name, count in GEAR.items() if name != "led-du-mur"}
    ledfx = build_core(monkeypatch, **gear)
    assert ledfx.virtuals.ensure_room() is None
    assert ledfx.virtuals.room_virtual() is None
    stop_virtuals(ledfx)


def test_the_room_virtual_is_not_made_while_the_config_is_read_only(
    core: MagicMock,
) -> None:
    enter_safe_mode(core)
    assert core.virtuals.ensure_room() is None
    assert not list(core.virtuals.values())


@pytest.mark.parametrize("device", ["clavier", "led-du-mur", "ram"])
def test_a_room_effect_chosen_on_one_device_runs_on_the_whole_room(
    core: MagicMock, device: str
) -> None:
    room = core.virtuals.ensure_room()
    alone = add_virtual(core, device, device, [[device, 0, GEAR[device] - 1, False]])
    chosen = core.virtuals.set_effect(VirtualIdStr(device), "room_drop", None)
    assert chosen is room
    assert running(room) == "room_drop"
    assert room.active
    assert running(alone) is None
    assert room.entry is not None
    assert room.entry.effect is not None
    assert room.entry.effect.type == "room_drop"


def test_a_room_effect_chosen_on_a_group_of_room_devices_runs_on_the_room(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    add_virtual(
        core,
        "pc",
        "PC",
        [["ventilos", 0, 47, False], ["aio", 0, 23, False], ["ram", 0, 39, False]],
    )
    assert core.virtuals.set_effect(VirtualIdStr("pc"), "room_glitch", None) is room
    assert running(room) == "room_glitch"


def test_the_effect_settings_go_with_it(core: MagicMock) -> None:
    room = core.virtuals.ensure_room()
    add_virtual(core, "clavier", "clavier", [["clavier", 0, 133, False]])
    core.virtuals.set_effect(
        VirtualIdStr("clavier"), "room_drop", cfg({"build_seconds": 5.0})
    )
    assert room is not None
    assert room.active_effect.config.build_seconds == 5.0


def test_a_room_effect_chosen_on_the_room_stays_there(core: MagicMock) -> None:
    room = core.virtuals.ensure_room()
    assert room is not None
    assert (
        core.virtuals.set_effect(VirtualIdStr(room.id), "room_sequencer", None) is room
    )
    assert running(room) == "room_sequencer"


def test_the_other_effects_stay_on_the_virtual_they_are_chosen_on(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    alone = add_virtual(core, "clavier", "clavier", [["clavier", 0, 133, False]])
    for effect in ("desk_sweep", "rig_wave", "rainbow"):
        assert core.virtuals.set_effect(VirtualIdStr("clavier"), effect, None) is alone
        assert running(alone) == effect
    assert running(room) is None


def test_a_virtual_with_a_device_outside_the_room_keeps_its_room_effect(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    bed = add_virtual(
        core, "sous-le-lit", "Sous le lit", [["sous-le-lit", 0, 121, False]]
    )
    mixed = add_virtual(
        core,
        "mixed",
        "Mixed",
        [["clavier", 0, 133, False], ["sous-le-lit", 0, 121, False]],
    )
    assert (
        core.virtuals.set_effect(VirtualIdStr("sous-le-lit"), "room_drop", None) is bed
    )
    assert core.virtuals.set_effect(VirtualIdStr("mixed"), "room_drop", None) is mixed
    assert running(room) is None


def test_a_room_effect_stays_where_it_is_chosen_without_a_room(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gear = {name: count for name, count in GEAR.items() if name != "led-du-mur"}
    ledfx = build_core(monkeypatch, **gear)
    alone = add_virtual(ledfx, "clavier", "clavier", [["clavier", 0, 133, False]])
    assert (
        ledfx.virtuals.set_effect(VirtualIdStr("clavier"), "room_drop", None) is alone
    )
    assert running(alone) == "room_drop"
    stop_virtuals(ledfx)


# The Room effects that were removed

KEPT = {
    "room_drop", "room_mosaic", "room_chromatic", "room_shuffle", "room_fuse",
    "room_beat_repeat", "room_marquee", "room_loading", "room_lasers", "room_meteors",
    "room_sequencer", "room_tunnel", "room_disco", "room_bounce", "room_glitch",
    "room_sections",
    "room_strobe_zones",
    "room_panels",
    "room_cascade",
    "room_mirror_sections",
    "room_spectrum_blocks",
    "room_swatches",
    "room_duel",
    "room_accordion",
    "room_staircase",
    "room_shards",
    "room_cutouts",
    "room_level_blocks",
    "room_subdivide",
    "room_beacons",
    "room_pointer",
    "room_build_drop",
    "room_autopilot",
    "room_fireflies",
    "room_race",
    "room_packets",
    "room_solar_system",
    "room_ballad",
}  # fmt: skip


def stored(*types: str, active: str | None, last: str | None = None) -> VirtualEntry:
    """A virtual's entry as a config saved before the removal left it."""
    return VirtualEntry.model_validate(
        {
            "id": "clavier",
            "config": {"name": "clavier"},
            "segments": [["clavier", 0, 133, False]],
            "effect": {"type": active, "config": {}} if active else None,
            "effects": {name: {"type": name, "config": {}} for name in types},
            "last_effect": last,
        }
    )


def test_the_removed_effects_are_gone_and_the_others_are_all_there() -> None:
    assert len(RETIRED_ROOM_EFFECTS) == 49
    assert RETIRED_ROOM_EFFECTS.isdisjoint(Effect.registry())
    assert set(ROOM_TYPES) == KEPT
    assert RETIRED_ROOM_EFFECTS.isdisjoint(KEPT)


def test_a_config_loses_the_removed_effects_and_keeps_the_rest(core: MagicMock) -> None:
    entry = stored(
        "room_orchestra", "room_storm", "room_drop", "rig_wave", "rainbow",
        active="room_orchestra", last="room_orchestra",
    )  # fmt: skip
    other = stored("room_sequencer", active="room_sequencer", last="room_sequencer")
    clean = stored("room_wipes", active=None, last="room_wipes")
    assert core.virtuals.drop_retired_effects([entry, other, clean]) == 4 + 0 + 2
    # The effect it ran, its saved settings and its last effect are gone ...
    assert entry.effect is None
    assert set(entry.effects) == {"room_drop", "rig_wave", "rainbow"}
    assert entry.last_effect is None
    assert (clean.effect, clean.effects, clean.last_effect) == (None, {}, None)
    # ... and what is still there is left alone
    assert other.effect is not None
    assert other.effect.type == "room_sequencer"
    assert set(other.effects) == {"room_sequencer"}
    assert other.last_effect == "room_sequencer"
    assert core.config_store.request_save.called


def test_nothing_is_saved_when_there_is_nothing_to_forget(core: MagicMock) -> None:
    entry = stored("room_drop", "rig_wave", active="rig_wave", last="rig_wave")
    assert core.virtuals.drop_retired_effects([entry]) == 0
    assert not core.config_store.request_save.called


def test_nothing_is_forgotten_while_the_config_is_read_only(core: MagicMock) -> None:
    entry = stored("room_orchestra", active="room_orchestra", last="room_orchestra")
    enter_safe_mode(core)
    assert core.virtuals.drop_retired_effects([entry]) == 0
    assert entry.effect is not None
    assert set(entry.effects) == {"room_orchestra"}


def test_a_config_with_a_removed_effect_warns_until_it_is_forgotten(
    core: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    def warnings(entry: VirtualEntry) -> int:
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            core.virtuals.create_from_config([entry])
        core.virtuals.destroy(entry.id)
        return sum(
            "effect registry" in record.getMessage() for record in caplog.records
        )

    entry = stored("room_orchestra", active="room_orchestra", last="room_orchestra")
    assert warnings(entry) == 1
    core.virtuals.drop_retired_effects([entry])
    assert warnings(entry) == 0


# The pages of a virtual whose Room effect runs on the room


def alone(core: MagicMock, device: str = "clavier") -> Virtual:
    last = GEAR[device] - 1
    return add_virtual(core, device, device, [[device, 0, last, False]])


def test_the_room_hosts_the_room_effect_chosen_on_a_device(core: MagicMock) -> None:
    room = core.virtuals.ensure_room()
    keyboard = alone(core)
    # Nothing runs yet: each virtual is its own host
    assert core.virtuals.effect_host(keyboard) is keyboard
    assert core.virtuals.effect_host(keyboard, "room_drop") is room
    assert core.virtuals.effect_host(keyboard, "rig_wave") is keyboard
    core.virtuals.set_effect(VirtualIdStr("clavier"), "room_drop", None)
    assert core.virtuals.effect_host(keyboard) is room
    # The room is its own host, and a virtual with an effect of its own keeps it
    assert core.virtuals.effect_host(room) is room
    assert room is not None
    core.virtuals.set_effect(VirtualIdStr("clavier"), "rig_wave", None)
    assert core.virtuals.effect_host(keyboard) is keyboard


def test_a_virtual_outside_the_room_is_never_hosted_by_it(core: MagicMock) -> None:
    core.virtuals.ensure_room()
    core.virtuals.set_effect(
        VirtualIdStr(core.virtuals.room_virtual().id), "room_drop", None
    )
    bed = add_virtual(
        core, "sous-le-lit", "Sous le lit", [["sous-le-lit", 0, 121, False]]
    )
    mixed = add_virtual(
        core,
        "mixed",
        "Mixed",
        [["clavier", 0, 133, False], ["sous-le-lit", 0, 121, False]],
    )
    assert core.virtuals.effect_host(bed) is bed
    assert core.virtuals.effect_host(mixed) is mixed


def test_the_room_is_not_the_host_while_it_runs_no_room_effect(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    keyboard = alone(core)
    core.virtuals.set_effect(VirtualIdStr(room.id), "rig_wave", None)
    assert core.virtuals.effect_host(keyboard) is keyboard


def room_effect_config(core: MagicMock) -> dict[str, object]:
    room = core.virtuals.room_virtual()
    assert room is not None
    return room.active_effect.config.as_dict()


async def test_a_room_effect_chosen_on_a_device_answers_where_it_runs(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    alone(core)
    endpoint = EffectsEndpoint(core)
    status, body = await _call(
        endpoint, "POST", {"type": "room_drop"}, virtual_id="clavier"
    )
    assert (status, body["status"]) == (200, "success")
    assert body["virtual_id"] == room.id
    assert running(room) == "room_drop"
    # On the room itself, or for another effect, nothing is said: it runs where it was asked
    _, again = await _call(endpoint, "POST", {"type": "room_drop"}, virtual_id=room.id)
    assert "virtual_id" not in again
    _, wave = await _call(endpoint, "POST", {"type": "rig_wave"}, virtual_id="clavier")
    assert "virtual_id" not in wave
    assert running(core.virtuals.get_or_raise(VirtualIdStr("clavier"))) == "rig_wave"


async def test_the_settings_of_a_room_effect_chosen_on_a_device_are_the_rooms(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    alone(core)
    endpoint = EffectsEndpoint(core)
    core.virtuals.set_effect(
        VirtualIdStr(room.id), "room_drop", cfg({"build_seconds": 7.0})
    )
    core.virtuals.set_effect(VirtualIdStr(room.id), "room_glitch", None)
    # Coming back to it from a device finds the settings it was left with on the room
    await _call(endpoint, "POST", {"type": "room_drop"}, virtual_id="clavier")
    assert room_effect_config(core)["build_seconds"] == 7.0


async def test_the_page_of_a_device_changes_the_settings_of_the_room_effect(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    alone(core)
    endpoint = EffectsEndpoint(core)
    await _call(endpoint, "POST", {"type": "room_drop"}, virtual_id="clavier")
    # What a slider on that page sends used to answer "has no active effect"
    status, body = await _call(
        endpoint,
        "PUT",
        {"type": "room_drop", "config": {"build_seconds": 4.0}, "active": False},
        virtual_id="clavier",
    )
    assert (status, body["status"]) == (200, "success")
    assert room_effect_config(core)["build_seconds"] == 4.0
    assert running(room) == "room_drop"
    _, shown = await _call(endpoint, "GET", virtual_id="clavier")
    assert shown["effect"]["type"] == "room_drop"


async def test_the_presets_of_a_device_are_those_of_the_room_effect(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    alone(core)
    await _call(
        EffectsEndpoint(core), "POST", {"type": "room_drop"}, virtual_id="clavier"
    )
    status, body = await _call(
        VirtualPresetsEndpoint(core), "GET", virtual_id="clavier"
    )
    assert (status, body["status"]) == (200, "success")
    assert body["virtual"] == room.id
    assert body["effect"] == "room_drop"


async def test_stopping_the_effect_on_a_device_stops_the_room(
    core: MagicMock,
) -> None:
    room = core.virtuals.ensure_room()
    alone(core)
    endpoint = EffectsEndpoint(core)
    await _call(endpoint, "POST", {"type": "room_drop"}, virtual_id="clavier")
    assert running(room) == "room_drop"
    status, body = await _call(endpoint, "DELETE", {}, virtual_id="clavier")
    assert (status, body["status"]) == (200, "success"), body
    assert running(room) is None


async def test_a_device_with_no_effect_and_no_room_effect_still_says_so(
    core: MagicMock,
) -> None:
    core.virtuals.ensure_room()
    alone(core)
    _, body = await _call(
        EffectsEndpoint(core),
        "PUT",
        {"config": {"blur": 1.0}},
        virtual_id="clavier",
    )
    assert body["status"] == "failed"
    assert body["payload"]["reason"] == "Virtual clavier has no active effect"
