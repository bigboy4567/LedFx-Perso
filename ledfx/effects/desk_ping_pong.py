from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import CorsairEffect, desk_layout
from ledfx.effects.utils.custom import FloatArray

# The ball, as a share of the desk; the end it bounces off flashes, fading this fast
BALL = 0.04
FLASH = 5.0
# The bats are the keyboard's left part and the PC's far part
BAT = 0.12
WHITE = np.array((255.0, 255.0, 255.0))


class DeskPingPong(CorsairEffect, GradientEffect):
    NAME = "Desk Ping Pong"
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    class Config(GradientEffect.Config):
        beats_per_shot: CoercedFloat = Field(
            1.0,
            description="Beats of the song for the ball to cross the desk",
            ge=0.5,
            le=4.0,
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        self._x: FloatArray = desk_layout(pixel_count).x
        self.shots = 0.0
        self._flash = np.zeros(2)

    @override
    def render(self) -> None:
        dt = self.step()
        before = self.shots
        self.shots += self.song_moved() / self.config.beats_per_shot + dt * 0.05
        self._flash *= float(np.exp(-dt * FLASH))
        # The ball crosses the desk in time with the song; each end flashes as it hits it:
        # an odd shot starts off the PC's end, an even one off the keyboard's
        if int(self.shots) != int(before):
            self._flash[int(self.shots) % 2] = 1.0
        going_right = int(self.shots) % 2 == 0
        within = self.shots % 1
        # It flies in an easy arc of speed, quickest in the middle
        eased = 0.5 - 0.5 * np.cos(np.pi * within)
        ball = BAT + (1 - 2 * BAT) * (eased if going_right else 1 - eased)
        x = self._x
        level = np.clip(1 - np.abs(x - ball) / BALL, 0, 1)
        colors = self.get_gradient_color_vectorized1d(np.full(x.size, ball * 0.999))
        pixels = colors * np.maximum(level, 0.02)[:, None]
        # The bats glow, and flash as the ball comes back off them
        bats = np.where(
            x < BAT,
            0.15 + 0.85 * self._flash[0],
            np.where(x > 1 - BAT, 0.15 + 0.85 * self._flash[1], 0.0),
        )
        self.pixels = np.maximum(pixels, WHITE * bats[:, None])
