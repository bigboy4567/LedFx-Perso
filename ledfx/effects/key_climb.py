from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, keyboard_layout, keyboard_rows
from ledfx.effects.utils.custom import FloatArray, IntArray

WHITE = np.array((255.0, 255.0, 255.0))


class KeyClimb(CorsairEffect, GradientEffect):
    NAME = "Key Climb"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        fade: CoercedFloat = Field(
            1.5, description="How quickly the rows climbed fade", ge=0.3, le=6.0
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        rows, count = keyboard_rows(keyboard_layout(pixel_count))
        # How high each LED's row is, from the front row up to the light bar
        self._height: IntArray = count - 1 - rows
        self._rows = count
        self.lit: FloatArray = np.zeros(count)
        self.top = -1
        self._flash = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        self.lit *= float(np.exp(-dt * self.config.fade))
        self._flash *= float(np.exp(-dt * 5))
        # Each beat climbs a row; past the light bar, the board flashes and starts again
        if self.beat():
            self.top += 1
            if self.top >= self._rows:
                self.top = 0
                self._flash = 1.0
            self.lit[self.top] = 1.0
        level = self.lit[self._height] * (0.3 + 0.7 * self.loudness)
        colors = self.get_gradient_color_vectorized1d(
            self._height / max(self._rows - 1, 1) * 0.999
        )
        pixels = colors * level[:, None]
        self.pixels = pixels + (WHITE - pixels) * self._flash * 0.8
