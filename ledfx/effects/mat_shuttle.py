from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, mat_layout
from ledfx.effects.utils.custom import FloatArray

# The shuttle's width, as a share of the pad's edge
WIDTH = 0.06


class MatShuttle(CorsairEffect, GradientEffect):
    NAME = "Mat Shuttle"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            1.0,
            description="Lengths of the pad the light runs a second at full volume",
            ge=0.2,
            le=4.0,
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        mat = mat_layout(pixel_count)
        self._along: FloatArray = mat.along
        self._mouse = mat.mouse
        self.place = 0.0
        self._towards = 1.0
        self._trail: FloatArray = np.zeros(pixel_count)
        self._bump = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        # The louder the music, the faster it runs round the U, and each kick throws it on
        self.place += (
            self._towards * dt * self.config.speed * (0.15 + 1.6 * self.loudness)
        )
        if self.beat():
            self.place += self._towards * 0.15
        # At a tip it turns back, and the mouse flashes
        if self.place >= 1 or self.place <= 0:
            self.place = float(
                np.clip(-self.place if self.place <= 0 else 2 - self.place, 0, 1)
            )
            self._towards = -self._towards
            self._bump = 1.0
        self._bump *= float(np.exp(-dt * 6))
        self._trail *= float(np.exp(-dt * 5))
        head = np.exp(-(((self._along - self.place) / WIDTH) ** 2))
        np.maximum(self._trail, np.where(self._mouse, 0.0, head), out=self._trail)
        colors = self.get_gradient_color_vectorized1d(self._along * 0.999)
        pixels = colors * self._trail[:, None]
        mouse = self.get_gradient_color_vectorized1d(np.full(1, self.place * 0.999))[0]
        mouse = mouse * max(self._bump, 0.1 * self.loudness)
        self.pixels = np.where(self._mouse[:, None], mouse, pixels)
