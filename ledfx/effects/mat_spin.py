from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, mat_layout
from ledfx.effects.utils.custom import FloatArray


class MatSpin(CorsairEffect, GradientEffect):
    NAME = "Mat Spin"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            0.6,
            description="Turns of the colors round the pad a second at full volume",
            ge=0.1,
            le=3.0,
        )
        repeats: CoercedFloat = Field(
            1.0, description="Times the gradient wraps round the pad", ge=0.5, le=3.0
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        mat = mat_layout(pixel_count)
        self._along: FloatArray = mat.along
        self._mouse = mat.mouse
        self.phase = 0.0
        self.towards = 1.0
        self._bump = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        # The colors turn round the U with the volume, and each kick turns them back
        self.phase += self.towards * dt * self.config.speed * (0.1 + self.loudness)
        if self.beat():
            self.towards = -self.towards
            self._bump = 1.0
        self._bump *= float(np.exp(-dt * 6))
        colors = self.get_gradient_color_vectorized1d(
            (self._along * self.config.repeats + self.phase) % 1
        )
        pixels = colors * (0.15 + 0.85 * self.loudness)
        # The mouse flashes the color at the bottom of the U on each kick
        mouse = self.get_gradient_color_vectorized1d(
            np.full(1, (0.5 * self.config.repeats + self.phase) % 1)
        )[0]
        mouse = mouse * max(self._bump, 0.15 * self.loudness)
        self.pixels = np.where(self._mouse[:, None], mouse, pixels)
