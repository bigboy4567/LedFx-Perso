from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, mat_layout

WHITE = np.array((255.0, 255.0, 255.0))


class MatAlternate(CorsairEffect, GradientEffect):
    NAME = "Mat Alternate"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        crossover: CoercedFloat = Field(
            8.0,
            description="How quickly the light crosses over on each hit",
            ge=2.0,
            le=20.0,
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        mat = mat_layout(pixel_count)
        self._mouse = mat.mouse
        # Every other LED round the U, in their order along it
        order = np.argsort(np.where(mat.mouse, 2.0, mat.along), kind="stable")
        self._odd = np.zeros(pixel_count, dtype=bool)
        self._odd[order[1::2]] = True
        self.side = 0.0
        self._mix = 0.0
        self._bump = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        beat = self.beat()
        hit = self.hit()
        # Each kick or hit swaps which half of the LEDs is lit, and flashes the mouse
        if beat or hit:
            self.side = 1 - self.side
            self._bump = 1.0
        self._mix += (self.side - self._mix) * min(1.0, dt * self.config.crossover)
        self._bump *= float(np.exp(-dt * 6))
        level = np.where(self._odd, self._mix, 1 - self._mix)
        level = level * (0.1 + 0.9 * self.loudness)
        size = self._odd.size
        colors = np.where(
            self._odd[:, None],
            self.get_gradient_color_vectorized1d(np.full(size, 0.25)),
            self.get_gradient_color_vectorized1d(np.full(size, 0.75)),
        )
        pixels = colors * level[:, None]
        mouse = WHITE * max(self._bump, 0.08 * self.loudness)
        self.pixels = np.where(self._mouse[:, None], mouse, pixels)
