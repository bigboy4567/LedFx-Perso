"""A gradient for the effects that have none of their own."""

from __future__ import annotations

import importlib
import pkgutil
import types

import numpy as np
import pytest

import ledfx.effects
from ledfx.effects import Effect
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.recolor import (
    LUT_SIZE,
    NOT_RECOLORED,
    gradient_lut,
    recolor_pixels,
)
from tests.test_corsair_effects import make, song
from tests.test_custom_effects import FPS, frame

RED = "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(255, 0, 0) 100%)"
BLUE = "linear-gradient(90deg, rgb(0, 0, 255) 0%, rgb(0, 0, 255) 100%)"
RED_TO_BLUE = "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(0, 0, 255) 100%)"
GRADIENTS = [
    RED_TO_BLUE,
    "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(255, 120, 0) 14%, rgb(255, 200, 0) 28%, rgb(0, 255, 0) 42%, rgb(0, 199, 140) 56%, rgb(0, 0, 255) 70%, rgb(128, 0, 128) 84%, rgb(255, 0, 178) 98%)",
    "linear-gradient(90deg, rgb(10, 20, 30) 20%, rgb(200, 100, 50) 55%, rgb(255, 255, 255) 80%)",
    "rgb(12, 200, 99)",
    "#ff8800",
]


@pytest.fixture(scope="module", autouse=True)
def registry() -> dict[str, type[Effect]]:
    """Reading the registry, once every effect is imported, is what gives them their
    settings."""
    for module in pkgutil.iter_modules(ledfx.effects.__path__):
        importlib.import_module(f"ledfx.effects.{module.name}")
    return Effect.registry()


@pytest.mark.parametrize("gradient", GRADIENTS)
def test_the_gradient_is_sampled_as_the_gradient_effects_do(gradient: str) -> None:
    holder = types.SimpleNamespace(
        _ease=lambda length, start, end, slope=1.5: GradientEffect._ease(
            None, length, start, end, slope
        ),
        _gradient_curve=None,
    )
    GradientEffect._generate_gradient_curve(holder, gradient, LUT_SIZE)
    assert np.allclose(gradient_lut(gradient), holder._gradient_curve.T)


def test_the_effects_with_no_gradient_get_the_settings_and_the_others_do_not(
    registry: dict[str, type[Effect]],
) -> None:
    fields = {
        name: set(cls.config_model().model_fields) for name, cls in registry.items()
    }
    recolorable = {"recolor", "gradient", "recolor_by"}
    # A fire has no gradient of its own: it gets the settings, off
    assert recolorable <= fields["key_fire"]
    config = registry["key_fire"].config_model().model_validate({})
    assert config.recolor is False  # type: ignore[attr-defined]
    assert config.recolor_by == "Brightness"  # type: ignore[attr-defined]
    # One that has a gradient keeps it, and has no second one to recolor with
    assert "gradient" in fields["room_mosaic"]
    assert "recolor" not in fields["room_mosaic"]
    # Every effect has a gradient now, but the ones for looking at the hardware
    for name, cls in registry.items():
        if getattr(cls, "CATEGORY", None) in NOT_RECOLORED:
            continue
        assert "gradient" in fields[name], name


def test_the_settings_are_added_once(registry: dict[str, type[Effect]]) -> None:
    before = registry["key_fire"].config_model()
    assert Effect.registry()["key_fire"].config_model() is before


def test_an_effect_looks_the_same_until_it_is_asked_to_use_a_gradient() -> None:
    cls = Effect.registry()["key_fire"]
    plain = make(cls, 134)
    asked_not_to = make(cls, 134, gradient=BLUE, recolor_by="Hue")
    for index in range(2 * FPS):
        frame(plain, song(index))
        frame(asked_not_to, song(index))
        assert np.array_equal(plain.get_pixels(), asked_not_to.get_pixels())


@pytest.mark.parametrize(("gradient", "channel"), [(RED, 0), (BLUE, 2)])
@pytest.mark.parametrize("by", ["Brightness", "Hue"])
def test_a_flat_gradient_makes_every_light_that_color_and_keeps_its_brightness(
    gradient: str, channel: int, by: str
) -> None:
    rng = np.random.default_rng(1)
    pixels = rng.uniform(0, 255, (300, 3))
    pixels[:20] = 0
    out = recolor_pixels(pixels, gradient, by)
    others = [c for c in range(3) if c != channel]
    assert np.allclose(out[:, others], 0)
    assert np.allclose(out[:, channel], pixels.max(axis=1))
    assert (out[:20] == 0).all()


def test_the_brightness_picks_the_color_from_the_gradient() -> None:
    dim, bright = np.array([[40.0, 20.0, 10.0]]), np.array([[255.0, 200.0, 100.0]])
    start = recolor_pixels(dim, RED_TO_BLUE, "Brightness")[0]
    end = recolor_pixels(bright, RED_TO_BLUE, "Brightness")[0]
    # Dark parts take the start of the gradient (red), bright ones its end (blue)
    assert start[0] > start[2]
    assert end[2] > end[0]


def test_the_hue_swaps_each_color_for_the_gradients_at_the_same_place_on_the_wheel() -> (
    None
):
    wheel = np.array([[255.0, 0, 0], [0, 255.0, 0], [0, 0, 255.0]])
    red, green, blue = recolor_pixels(wheel, RED_TO_BLUE, "Hue")
    # Red is the start of the wheel, so the start of the gradient; green a third of the
    # way and blue two thirds: they stay different from each other
    assert red[0] > 240
    assert 0 < green[2] < blue[2] < 255
    assert green[0] > blue[0]
    # The same wheel by brightness is one color, as each is as bright as the others
    flat = recolor_pixels(wheel, RED_TO_BLUE, "Brightness")
    assert np.allclose(flat[0], flat[1]) and np.allclose(flat[1], flat[2])


def test_a_grey_has_no_hue_and_is_matched_by_its_brightness() -> None:
    greys = np.array([[255.0, 255.0, 255.0], [128.0, 128.0, 128.0]])
    white, grey = recolor_pixels(greys, RED_TO_BLUE, "Hue")
    assert white[2] > 240 and white[0] < 15
    # Half-way along the gradient, at half the brightness
    assert grey[0] == pytest.approx(grey[2], abs=8)


def test_a_frame_with_nothing_lit_stays_dark() -> None:
    dark = np.zeros((50, 3))
    for by in ("Brightness", "Hue"):
        assert (recolor_pixels(dark, RED_TO_BLUE, by) == 0).all()


def recolorable_effects() -> list[tuple[str, type[Effect]]]:
    return sorted(
        (name, cls)
        for name, cls in Effect.registry().items()
        if getattr(cls, "CATEGORY", None) in ("Corsair", "Custom")
        and "recolor" in cls.config_model().model_fields
    )


def test_there_are_effects_to_recolor() -> None:
    assert len(recolorable_effects()) > 70


@pytest.mark.parametrize(
    ("name", "cls"), recolorable_effects(), ids=[n for n, _ in recolorable_effects()]
)
@pytest.mark.parametrize("by", ["Brightness", "Hue"])
def test_every_recolorable_effect_takes_the_color_of_its_gradient(
    name: str, cls: type[Effect], by: str
) -> None:
    effect = make(cls, 150, recolor=True, gradient=RED, recolor_by=by)
    # The brush that a phone paints with hears no music, and shows nothing until painted
    listens = hasattr(effect, "audio_data_updated")
    lit = False
    for index in range(40):
        frame(effect, song(index) if listens else None)
        out = effect.get_pixels()
        assert out is not None
        assert np.isfinite(out).all()
        # Green and blue are never lit: the gradient is all red (the background color
        # and the blur only ever add to what is there)
        assert np.abs(out[:, 1:]).max() < 1e-6, f"{name} shows colors off its gradient"
        lit = lit or out[:, 0].max() > 0
    assert lit or not listens, f"{name} never lit up"


async def test_a_global_gradient_recolors_the_effects_that_have_none_of_their_own() -> (
    None
):
    from unittest.mock import MagicMock

    from ledfx.configuration.fields import VirtualIdStr
    from ledfx.configuration.models import GlobalEffectUpdate
    from tests.test_utilities.fake_ledfx import fake_ledfx
    from tests.test_utilities.virtuals_core import (
        add_virtual,
        cfg,
        install_virtuals,
        stop_virtuals,
    )

    ledfx: MagicMock = install_virtuals(fake_ledfx())
    try:
        fire = add_virtual(ledfx, "fire", "fire", [["strip", 0, 49, False]])
        wave = add_virtual(ledfx, "wave", "wave", [["matrix", 0, 63, False]])
        ledfx.virtuals.set_effect(VirtualIdStr("fire"), "key_fire", cfg({}))
        ledfx.virtuals.set_effect(VirtualIdStr("wave"), "gradient", cfg({}))
        result = ledfx.virtuals.apply_global_config(
            GlobalEffectUpdate(gradient="Dancefloor")
        )
        assert result.updated == 2
        assert fire.active_effect is not None
        # A fire has no gradient of its own: it shows the global one by recoloring itself
        assert fire.active_effect.config.recolor is True  # type: ignore[attr-defined]
        assert fire.active_effect.config.gradient != RED  # type: ignore[attr-defined]
        assert wave.active_effect is not None
        # One that has a gradient is told nothing more than the gradient
        assert not hasattr(wave.active_effect.config, "recolor")
    finally:
        stop_virtuals(ledfx)
