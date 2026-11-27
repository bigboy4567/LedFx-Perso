"""Saving presets: a new one never takes the place of one that was saved before."""

from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from ledfx.api.virtual_presets import VirtualPresetsEndpoint, preset_id_for
from tests.test_utilities.virtuals_core import running_core
from tests.v1_golden.harness import build_app


def named(*names: str) -> dict[str, SimpleNamespace]:
    """The presets already saved, each under the id its name gives."""
    saved: dict[str, SimpleNamespace] = {}
    for name in names:
        saved[preset_id_for(name, saved)] = SimpleNamespace(name=name)
    return saved


# ---- the id of a preset ------------------------------------------------------------------


def test_a_name_makes_a_plain_id() -> None:
    assert preset_id_for("Rouge vif", {}) == "rouge-vif"
    assert preset_id_for("Normal 2", {}) == "normal-2"


@pytest.mark.parametrize(
    ("name", "wanted"),
    [
        ("Été", "ete"),
        ("été", "ete"),
        ("Noël", "noel"),
        ("Fête de la musique", "fete-de-la-musique"),
        ("Soirée", "soiree"),
        ("Ça va", "ca-va"),
        ("Crème brûlée", "creme-brulee"),
        ("ﬁn", "fin"),
    ],
)
def test_the_accents_are_taken_off_the_letters_and_not_the_letters_off_the_word(
    name: str, wanted: str
) -> None:
    assert preset_id_for(name, {}) == wanted


def test_names_that_come_to_the_same_id_are_kept_apart_by_a_number() -> None:
    saved = named("Été", "été", "Ete", "ÉTÉ")
    assert list(saved) == ["ete", "ete-2", "ete-3", "ete-4"]
    assert [preset.name for preset in saved.values()] == ["Été", "été", "Ete", "ÉTÉ"]


def test_a_name_of_nothing_but_symbols_does_not_wipe_the_one_before() -> None:
    saved = named("🔥", "🌈", "★★★", "---")
    assert list(saved) == ["default", "default-2", "default-3", "default-4"]


def test_punctuation_and_case_do_not_make_a_name_the_same_one() -> None:
    saved = named("Rouge!", "rouge", "ROUGE", "Rouge  ")
    assert len(saved) == 4
    assert len(set(saved)) == 4


def test_the_name_of_a_preset_is_not_the_id_of_another() -> None:
    # "normal-2" is the id of "Normal 2": a preset named "normal-2" is another one
    saved = named("Normal 2", "normal-2")
    assert list(saved) == ["normal-2", "normal-2-2"]


def test_a_name_saved_again_is_the_same_preset_and_is_updated() -> None:
    saved = named("Été", "Hiver")
    assert preset_id_for("Été", saved) == "ete"
    assert preset_id_for("Hiver", saved) == "hiver"
    assert preset_id_for("Printemps", saved) == "printemps"


def test_the_numbers_go_on_past_the_ones_that_are_taken() -> None:
    saved = named("Été", "été", "ete", "Ete")
    assert preset_id_for("ÉTÉ", saved) == "ete-5"
    # A number that a name has taken by itself is skipped too
    saved = named("Été", "ete-2")
    assert preset_id_for("été", saved) == "ete-3"


# ---- through the API ---------------------------------------------------------------------


@pytest.fixture
def ledfx(monkeypatch: pytest.MonkeyPatch) -> Iterator[MagicMock]:
    yield from running_core(monkeypatch)


def client(ledfx: MagicMock) -> TestClient[web.Request, web.Application]:
    return TestClient(TestServer(build_app(ledfx, (VirtualPresetsEndpoint,))))


async def save(http: TestClient, name: str) -> dict:
    response = await http.post("/api/virtuals/dj%20bird/presets", json={"name": name})
    body = await response.json()
    assert body["status"] == "success", body
    return body["preset"]


async def test_every_preset_that_is_added_is_kept_whatever_its_name(
    ledfx: MagicMock,
) -> None:
    ledfx.virtuals.set_effect("dj bird", "rainbow", None)
    names = [
        "Été",
        "été",
        "🔥",
        "🌈",
        "Rouge!",
        "rouge",
        "Noël",
        "Fête",
        "Normal",
        "Normal 2",
    ]
    async with client(ledfx) as http:
        ids = [(await save(http, name))["id"] for name in names]
    assert len(set(ids)) == len(names), ids
    kept = ledfx.config.user_presets["rainbow"]
    assert sorted(preset.name for preset in kept.values()) == sorted(names)
    assert {preset_id: kept[preset_id].name for preset_id in ids} == dict(
        zip(ids, names, strict=True)
    )


async def test_the_preset_before_is_still_there_and_still_the_same_after_another_is_added(
    ledfx: MagicMock,
) -> None:
    ledfx.virtuals.set_effect("dj bird", "rainbow", None)
    async with client(ledfx) as http:
        first = await save(http, "Été")
        before = ledfx.config.user_presets["rainbow"][first["id"]].model_copy(deep=True)
        # Another name that came to the same id as the first used to replace it
        second = await save(http, "été")
    assert second["id"] != first["id"]
    kept = ledfx.config.user_presets["rainbow"]
    assert kept[first["id"]] == before
    assert kept[first["id"]].name == "Été"
    assert kept[second["id"]].name == "été"


async def test_saving_a_name_again_updates_that_preset_and_adds_no_other(
    ledfx: MagicMock,
) -> None:
    ledfx.virtuals.set_effect("dj bird", "rainbow", None)
    async with client(ledfx) as http:
        await save(http, "Été")
        other = await save(http, "Hiver")
        first = await save(http, "Été")
        again = await save(http, "Été")
    assert first["id"] == again["id"] == "ete"
    assert sorted(ledfx.config.user_presets["rainbow"]) == ["ete", other["id"]]


async def test_the_presets_of_one_effect_are_not_those_of_another(
    ledfx: MagicMock,
) -> None:
    async with client(ledfx) as http:
        ledfx.virtuals.set_effect("dj bird", "rainbow", None)
        await save(http, "Été")
        ledfx.virtuals.set_effect("dj bird", "energy", None)
        energy = await save(http, "Été")
    assert energy["id"] == "ete"
    assert list(ledfx.config.user_presets["rainbow"]) == ["ete"]
    assert list(ledfx.config.user_presets["energy"]) == ["ete"]
