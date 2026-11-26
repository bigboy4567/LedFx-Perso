from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, desk_layout
from ledfx.effects.utils.custom import FloatArray

UNLIT = 0.03
# The peak marker falls back this fast, in desks a second
PEAK_FALL = 0.3
WHITE = np.array((255.0, 255.0, 255.0))


class DeskMeter(CorsairEffect, GradientEffect):
    NAME = "Desk Meter"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        sensitivity: CoercedFloat = Field(
            1.0,
            description="How far across the desk the volume reaches",
            ge=0.3,
            le=3.0,
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        self._x: FloatArray = desk_layout(pixel_count).x
        self.level = 0.0
        self.peak = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        target = min(1.0, self.loudness * self.config.sensitivity)
        self.level += (target - self.level) * min(1.0, dt * 12)
        self.peak = max(self.level, self.peak - PEAK_FALL * dt)
        # The volume fills the desk from the keyboard to the PC; a loud song reaches the PC
        x = self._x
        lit = x <= self.level + 1e-9
        colors = self.get_gradient_color_vectorized1d(x * 0.999)
        pixels = colors * np.where(lit, 1.0, UNLIT)[:, None]
        peak = (np.abs(x - self.peak) < 0.02) & (self.peak > 0.03)
        self.pixels = np.where(peak[:, None], WHITE, pixels)
