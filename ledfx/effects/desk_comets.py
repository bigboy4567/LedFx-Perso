from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, desk_layout
from ledfx.effects.utils.custom import FloatArray

# Comets at once, at most; a comet's tail, as a share of the desk
MAX_COMETS = 6
TAIL = 0.2
# The PC lights up as a comet lands in it, then fades this fast
LANDING = 4.0
PC_STARTS = 0.62
WHITE = np.array((255.0, 255.0, 255.0))


class DeskComets(CorsairEffect, GradientEffect):
    NAME = "Desk Comets"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            1.2, description="Desks a comet crosses a second", ge=0.3, le=4.0
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        self._x: FloatArray = desk_layout(pixel_count).x
        # Each comet: how far across the desk it is, and its color
        self._comets: FloatArray = np.zeros((0, 2))
        self._landed = 0.0
        self._landed_hue = 0.0

    @override
    def render(self) -> None:
        dt = self.step()
        self._landed *= float(np.exp(-dt * LANDING))
        # Each percussive hit shoots a comet from the keyboard, over the mouse, into the PC
        if self.hit():
            comet = np.array([[-0.02, self._rng.random()]])
            self._comets = np.concatenate((self._comets, comet))[-MAX_COMETS:]
        if len(self._comets):
            before = self._comets[:, 0].copy()
            self._comets[:, 0] += dt * self.config.speed
            landing = (before < PC_STARTS) & (self._comets[:, 0] >= PC_STARTS)
            if landing.any():
                self._landed = 1.0
                self._landed_hue = float(self._comets[landing, 1][-1])
            self._comets = self._comets[self._comets[:, 0] < 1 + TAIL]
        size = self._x.size
        # The PC glows with the last comet to land in it
        landed = np.where(self._x >= PC_STARTS, self._landed * 0.6, 0.0)
        pixels = (
            self.get_gradient_color_vectorized1d(np.full(size, self._landed_hue))
            * landed[:, None]
        )
        for head, hue in self._comets:
            behind = head - self._x
            level = np.where(
                (behind > -0.02) & (behind < TAIL),
                1 - np.clip(behind, 0, TAIL) / TAIL,
                0.0,
            )
            color = self.get_gradient_color_vectorized1d(np.full(size, hue))
            color = color + (WHITE - color) * (level**6)[:, None]
            np.maximum(pixels, color * level[:, None], out=pixels)
        self.pixels = np.clip(np.maximum(pixels, 2.0), 0, 255)
