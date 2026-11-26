from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import (
    KEY,
    KEYBOARD_DEPTH,
    CorsairEffect,
    keyboard_layout,
)
from ledfx.effects.utils.custom import FloatArray, IntArray

# Bursts at once, at most; rays round a burst; how far a burst flies, in board widths
MAX_BURSTS = 4
RAYS = 8
REACH = 1.1
FRONT = 0.035
WHITE = np.array((255.0, 255.0, 255.0))


class KeyStarburst(CorsairEffect, GradientEffect):
    NAME = "Key Starburst"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            0.8,
            description="Board widths a burst's rays shoot out a second",
            ge=0.2,
            le=3.0,
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        board = keyboard_layout(pixel_count)
        self._x: FloatArray = board.x
        self._y: FloatArray = board.y * KEYBOARD_DEPTH
        keys = np.flatnonzero(board.zone == KEY)
        self._keys: IntArray = keys if keys.size else np.arange(pixel_count)
        # Each burst: where it went off, how far its rays have come, and its color
        self.bursts: FloatArray = np.zeros((0, 4))

    @override
    def render(self) -> None:
        dt = self.step()
        # Each percussive hit sets off a burst of rays from a key
        if self.hit():
            key = int(self._rng.choice(self._keys))
            burst = np.array([[self._x[key], self._y[key], 0.0, self._rng.random()]])
            self.bursts = np.concatenate((self.bursts, burst))[-MAX_BURSTS:]
        if len(self.bursts):
            self.bursts[:, 2] += dt * self.config.speed * (0.6 + self.loudness)
            self.bursts = self.bursts[self.bursts[:, 2] < REACH]
        size = self._x.size
        pixels = np.zeros((size, 3))
        for x, y, reach, hue in self.bursts:
            dx, dy = self._x - x, self._y - y
            distance = np.hypot(dx, dy)
            # How near each key is to one of the rays
            around = np.arctan2(dy, dx) / (2 * np.pi) * RAYS
            ray = np.exp(-(((around - np.round(around)) / 0.18) ** 2))
            front = np.exp(-(((distance - reach) / FRONT) ** 2))
            trail = np.where(distance < reach, (distance / max(reach, 1e-6)) ** 3, 0.0)
            level = (front + 0.4 * trail) * ray * (1 - reach / REACH)
            # The key it went off from flashes white
            spark = np.exp(-((distance / 0.03) ** 2)) * max(0.0, 1 - reach * 3)
            color = self.get_gradient_color_vectorized1d(np.full(size, hue))
            color = color + (WHITE - color) * spark[:, None]
            np.maximum(
                pixels, color * np.clip(level + spark, 0, 1)[:, None], out=pixels
            )
        self.pixels = np.clip(pixels, 0, 255)
