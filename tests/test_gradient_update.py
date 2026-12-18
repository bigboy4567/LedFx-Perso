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
from ledfx.effects.room_mosaic import RoomMosaic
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
    assert len(EFFECTS) > 80
    assert {"room_sections", "room_mosaic", "key_crossfire", "fan_gate"} <= set(EFFECTS)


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
