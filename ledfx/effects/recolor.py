"""A gradient for the effects that have none of their own.

Most effects colour themselves from a gradient the user picks. Those that do not (the fire,
the ocean, the drums... of the Corsair and Custom effects, and some of LedFx's own) get three
more settings, off until asked for:

- recolor: recolour the effect with the gradient;
- gradient: the gradient to recolour it with (the picker every other effect has);
- recolor_by: how the effect's own colours are matched to the gradient, either by their
  brightness (the dark parts take the start of the gradient, the bright parts its end, which
  turns a fire or an ocean into any palette) or by their hue (every colour of the effect is
  swapped for the gradient's colour at the same place on the colour wheel, which keeps a
  rainbow or a set of drums varied).

The settings are added to each effect's config when the registry is read (see
Effect.registry), and the effect's finished frame is recoloured in Effect.get_pixels, so no
effect needs to know about them. Black stays black and every LED keeps its brightness.
"""

import functools
import itertools
from collections.abc import Mapping
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import Field, create_model

from ledfx.color import RGB, parse_gradient
from ledfx.configuration.fields import Gradient
from ledfx.configuration.plugin import TypedConfig

# How finely a gradient is sampled
LUT_SIZE = 256
RECOLOR_BY = ("Brightness", "Hue")
# What a colour is called grey (white, flashes) below this share of its brightness: it has no
# hue to speak of and is matched by its brightness whatever the mode
GREY = 0.15
# Effects for looking at the hardware, not for looking pretty
NOT_RECOLORED = ("Diagnostic",)

RecolorBy = Literal["Brightness", "Hue"]


def _ease(length: int, start: float, end: float, slope: float = 1.5) -> NDArray:
    x = np.linspace(0, 1, length)
    diff = end - start
    power = np.power(x, slope)
    return diff * power / (power + np.power(1 - x, slope)) + start


@functools.lru_cache(maxsize=64)
def gradient_lut(gradient: str) -> NDArray:
    """The gradient as LUT_SIZE colours (LUT_SIZE, 3), sampled as GradientEffect does."""
    try:
        parsed = parse_gradient(gradient)
    except ValueError:
        parsed = RGB(0, 0, 0)
    if isinstance(parsed, RGB):
        return np.tile(np.array(parsed, dtype=float), (LUT_SIZE, 1))
    stops = list(parsed.colors)
    # fill in start and end colors if not explicitly given
    if stops[0][1] != 0.0:
        stops.insert(0, (stops[0][0], 0.0))
    if stops[-1][1] != 1.0:
        stops.insert(-1, (stops[-1][0], 1.0))
    colors, splits = zip(*stops, strict=True)
    # turn splits into real indexes to split the array
    cuts = [int(LUT_SIZE * position) for position in splits if 0 < position < 1]
    lut = np.zeros((LUT_SIZE, 3), dtype=float)
    segments = np.split(lut, cuts, axis=0)
    for (first, second), segment in zip(
        itertools.pairwise(colors), segments, strict=False
    ):
        for channel in range(3):
            segment[:, channel] = _ease(len(segment), first[channel], second[channel])
    return lut


def _hue(pixels: NDArray, top: NDArray, spread: NDArray) -> NDArray:
    """Each colour's place on the colour wheel, 0 to 1 (0 for a grey)."""
    red, green, blue = pixels[:, 0], pixels[:, 1], pixels[:, 2]
    safe = np.where(spread > 0, spread, 1.0)
    sector = np.where(
        top == red,
        ((green - blue) / safe) % 6,
        np.where(top == green, (blue - red) / safe + 2, (red - green) / safe + 4),
    )
    return np.where(spread > 0, sector / 6, 0.0)


def recolor_pixels(pixels: NDArray, gradient: str, by: str) -> NDArray:
    """The frame (n, 3) with its colours taken from the gradient, its brightness kept."""
    lut = gradient_lut(gradient)
    top = pixels.max(axis=1)
    position = np.clip(top / 255, 0.0, 1.0)
    if by == "Hue":
        spread = top - pixels.min(axis=1)
        chromatic = spread > GREY * np.maximum(top, 1.0)
        position = np.where(chromatic, _hue(pixels, top, spread), position)
    index = np.clip((position * (LUT_SIZE - 1)).astype(int), 0, LUT_SIZE - 1)
    return lut[index] * (top / 255)[:, None]


# How many effects the registry had when the settings were last added
_seen = -1


def install(registry: Mapping[str, type]) -> int:
    """Add the settings to every registered effect that has no gradient; how many it did.

    Done again for effects registered since, and never twice for one."""
    global _seen
    if len(registry) == _seen:
        return 0
    from ledfx.effects.gradient import GradientEffect

    default = GradientEffect.Config.model_fields["gradient"].default
    added = 0
    for effect in registry.values():
        model = effect.config_model()
        if "gradient" in model.model_fields or "recolor" in model.model_fields:
            continue
        if getattr(effect, "CATEGORY", None) in NOT_RECOLORED:
            continue
        recolorable = create_model(
            model.__name__,
            __base__=model,
            __module__=model.__module__,
            recolor=(
                bool,
                Field(False, description="Recolor the effect with the gradient below"),
            ),
            gradient=(
                Gradient,
                Field(default, description="Color gradient to recolor the effect with"),
            ),
            recolor_by=(
                RecolorBy,
                Field(
                    "Brightness",
                    description=(
                        "Brightness: the dark parts take the start of the gradient, the "
                        "bright parts its end. Hue: each color of the effect is swapped "
                        "for the gradient's color at the same place on the color wheel"
                    ),
                ),
            ),
        )
        effect.Config = recolorable
        effect.config = TypedConfig(recolorable)
        added += 1
    _seen = len(registry)
    return added
