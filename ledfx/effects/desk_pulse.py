from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, desk_layout
from ledfx.effects.utils.custom import FloatArray

# Waves at once, at most; a wave's width, as a share of the desk
MAX_WAVES = 5
WIDTH = 0.08
PC_STARTS = 0.62


class DeskPulse(CorsairEffect, GradientEffect):
    NAME = "Desk Pulse"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            1.0, description="Desks a wave crosses a second", ge=0.3, le=4.0
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        self._x: FloatArray = desk_layout(pixel_count).x
        # Each wave: how far it has come out of the PC, and its color
        self._waves: FloatArray = np.zeros((0, 2))
        self._thump = 0.0
        self._hue = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        self._thump *= float(np.exp(-dt * 6))
        # Each bass beat thumps the PC and sends a wave out over the mouse to the keyboard
        if self.beat():
            self._hue = (self._hue + 0.13) % 1
            wave = np.array([[0.0, self._hue]])
            self._waves = np.concatenate((self._waves, wave))[-MAX_WAVES:]
            self._thump = 1.0
        if len(self._waves):
            self._waves[:, 0] += dt * self.config.speed
            self._waves = self._waves[self._waves[:, 0] < 1.2]
        x = self._x
        size = x.size
        thump = np.where(x >= PC_STARTS, self._thump, 0.0)
        pixels = (
            self.get_gradient_color_vectorized1d(np.full(size, self._hue))
            * thump[:, None]
        )
        for gone, hue in self._waves:
            front = 1 - gone
            level = np.exp(-(((x - front) / WIDTH) ** 2)) * (1 - gone / 1.2)
            color = self.get_gradient_color_vectorized1d(np.full(size, hue))
            np.maximum(pixels, color * level[:, None], out=pixels)
        self.pixels = np.maximum(pixels, 2.0)
