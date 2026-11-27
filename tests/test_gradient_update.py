"""A gradient changed while an effect runs is the gradient it draws with, at once."""

from __future__ import annotations

import importlib
import pkgutil
from unittest.mock import MagicMock

import numpy as np
import pytest

import ledfx.effects
from ledfx.effects import Effect
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.room_autopilot import RoomAutopilot
from ledfx.effects.room_drop import RoomDrop
from ledfx.effects.room_sections import RoomSections
from tests.test_custom_effects import FPS, FakeAudio, frame
from tests.test_room_effects import COUNT, make

RED = "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(255, 0, 0) 100%)"
BLUE = "linear-gradient(90deg, rgb(0, 0, 255) 0%, rgb(0, 0, 255) 100%)"
# The families of effects that were never told of a new gradient: two levels or more under
# the gradient effect, so that the hook that forgets the old one was never called
PREFIXES = ("room_", "key_", "fan_", "mat_", "pump_")


def gradient_effects() -> dict[str, type[Effect]]:
    for module in pkgutil.iter_modules(ledfx.effects.__path__):
        if module.name.startswith(PREFIXES):
            importlib.import_module(f"ledfx.effects.{module.name}")
    return {
        name: cls
        for name, cls in sorted(Effect.registry().items())
        if name.startswith(PREFIXES) and issubclass(cls, GradientEffect)
    }


EFFECTS = gradient_effects()


def started(cls: type[GradientEffect], gradient: str) -> GradientEffect:
    effect = cls(MagicMock(), cls.config_model().model_validate({"gradient": gradient}))
    effect.pixels = np.zeros((50, 3))
    for base in (*cls.__bases__, cls):
        if hasattr(base, "on_activate"):
            base.on_activate(effect, 50)
    return effect


def test_there_are_many_effects_to_check() -> None:
    assert len(EFFECTS) > 100
    assert {"room_sections", "room_drop", "key_crossfire", "fan_gate"} <= set(EFFECTS)


@pytest.mark.parametrize("name", sorted(EFFECTS))
def test_every_effect_draws_with_the_gradient_it_is_given_while_it_runs(
    name: str,
) -> None:
    effect = started(EFFECTS[name], RED)
    red = np.array(effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 9)))
    assert np.allclose(red, (255, 0, 0))
    effect.update_config({"gradient": BLUE})
    blue = np.array(effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 9)))
    assert np.allclose(blue, (0, 0, 255))
    # ... and back, as often as it is asked
    effect.update_config({"gradient": RED})
    assert np.allclose(
        effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 9)), (255, 0, 0)
    )


def test_a_room_effect_shows_the_new_gradient_in_its_very_next_frame() -> None:
    effect = make(RoomDrop, COUNT, gradient=RED)
    for index in range(30):
        pixels = frame(effect, FakeAudio(beat=index % 15 == 0, lows=0.9))
    assert pixels[:, 0].max() > 50
    assert pixels[:, 2].max() == 0
    effect.update_config({"gradient": BLUE})
    pixels = frame(effect, FakeAudio(lows=0.9))
    assert pixels[:, 2].max() > 20
    assert pixels[:, 0].max() == 0


def test_the_same_goes_for_the_effects_that_are_cut_into_sections() -> None:
    effect = make(RoomSections, COUNT, gradient=RED)
    for index in range(60):
        pixels = frame(effect, FakeAudio(beat=index % 15 == 0, lows=0.9, mids=0.9))
    effect.update_config({"gradient": BLUE})
    seen = np.zeros(3)
    for index in range(2 * FPS):
        pixels = frame(effect, FakeAudio(beat=index % 15 == 0, lows=0.9, mids=0.9))
        seen = np.maximum(seen, pixels.max(axis=0))
    # (the flashes are brightened with white, which lifts red a little: it is blue that rules)
    assert seen[2] > 100
    assert seen[0] < 0.4 * seen[2]


def test_what_the_autopilot_plays_follows_a_new_gradient_at_once() -> None:
    effect = make(RoomAutopilot, COUNT, new_gradient=False, gradient=RED)
    for index in range(2 * FPS):
        frame(effect, FakeAudio(beat=index % 30 == 0, lows=0.9, mids=0.5, highs=0.7))
    effect.update_config({"gradient": BLUE})
    child = effect._child
    assert child is not None
    assert np.allclose(
        child.get_gradient_color_vectorized1d(np.linspace(0, 1, 5)), (0, 0, 255)
    )


def test_the_gradient_is_not_made_again_while_it_stays_the_same(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    effect = started(RoomSections, RED)
    effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 5))
    made = []
    original = GradientEffect._generate_gradient_curve

    def counting(self: GradientEffect, gradient: str, length: int) -> None:
        made.append(gradient)
        original(self, gradient, length)

    monkeypatch.setattr(GradientEffect, "_generate_gradient_curve", counting)
    for _ in range(100):
        effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 5))
    assert made == []
    # Another setting changes nothing about it; another gradient makes it once
    effect.update_config({"speed": 2.0})
    effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 5))
    assert made == []
    effect.update_config({"gradient": BLUE})
    for _ in range(100):
        effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 5))
    assert made == [BLUE]


def test_a_rolling_gradient_keeps_rolling_and_is_not_made_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gradient = "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(0, 0, 255) 100%)"
    effect = cls_with_roll = started(RoomSections, gradient)
    effect.update_config({"gradient_roll": 5.0})
    made = []
    original = GradientEffect._generate_gradient_curve

    def counting(self: GradientEffect, gradient: str, length: int) -> None:
        made.append(gradient)
        original(self, gradient, length)

    monkeypatch.setattr(GradientEffect, "_generate_gradient_curve", counting)
    first = effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 5)).copy()
    for _ in range(7):
        effect.roll_gradient()
    later = effect.get_gradient_color_vectorized1d(np.linspace(0, 1, 5))
    assert not np.allclose(first, later)
    assert len(made) <= 1
    assert cls_with_roll is effect
