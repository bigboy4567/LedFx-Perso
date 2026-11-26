import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import ROOM_HEIGHT
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white

# Balls bouncing at once, at most; the oldest makes room
MAX_BALLS = 10
# How long a ball lives, and how much speed a bounce on the desk and on the sides keeps
LIFE = 7.0
FLOOR = 0.03
FLOOR_BOUNCE = 0.8
SIDE_BOUNCE = 0.9
# How long a ball stays squashed after a bounce, and what it leaves behind
SQUASH = 0.12
TRAIL_FADE = 4.0
SPLASH_LIFE = 0.35


class RoomBounce(RoomEffect):
    """Every kick drops a glowing ball from the wall over the PC; it falls through the
    room, bounces on the desk, squashing and splashing a ring of light, and bounces off
    the sides, leaving a trail, until it settles."""

    NAME = "Room Bounce"

    class Config(RoomEffect.Config):
        gravity: CoercedFloat = Field(
            2.2,
            description="How hard the balls fall, in desk widths per second squared",
            ge=0.8,
            le=5.0,
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        # Each ball: x, y, vx, vy, age, time since its last bounce, its color
        self._balls: FloatArray = np.zeros((0, 7))
        # Each splash: x, age, color
        self._splashes: FloatArray = np.zeros((0, 3))
        self._hue = 0.0

    def _drop(self) -> None:
        self._hue = (self._hue + 0.12) % 1
        rng = self._rng
        ball = [
            rng.uniform(0.55, 1.0),
            ROOM_HEIGHT - 0.02,
            rng.uniform(-0.55, 0.15),
            0.0,
            0.0,
            1.0,
            self._hue,
        ]
        self._balls = np.concatenate((self._balls, [ball]))[-MAX_BALLS:]

    @override
    def draw(self, dt: float) -> FloatArray:
        if self.on_beat:
            self._drop()
        if self.on_hit and self._rng.random() < 0.35:
            self._drop()
        balls = self._balls
        balls[:, 3] -= self.config.gravity * dt
        balls[:, 0] += balls[:, 2] * dt
        balls[:, 1] += balls[:, 3] * dt
        balls[:, 4] += dt
        balls[:, 5] += dt
        # Bounce on the desk, throwing up a splash, and off the sides of the room
        floor = (balls[:, 1] < FLOOR) & (balls[:, 3] < 0)
        for x, _, _, vy, _, _, hue in balls[floor]:
            if abs(vy) > 0.25:
                self._splashes = np.concatenate((self._splashes, [[x, 0.0, hue]]))[-12:]
        balls[floor, 1] = FLOOR
        balls[floor, 3] *= -FLOOR_BOUNCE
        balls[floor, 5] = 0.0
        sides = (balls[:, 0] < 0) | (balls[:, 0] > 1)
        balls[sides, 2] *= -SIDE_BOUNCE
        balls[:, 0] = np.clip(balls[:, 0], 0.0, 1.0)
        self._balls = balls[balls[:, 4] < LIFE]
        self._splashes[:, 1] += dt
        self._splashes = self._splashes[self._splashes[:, 1] < SPLASH_LIFE]

        frame = np.zeros((self.size, 3))
        for x, y, _, _, age, since, hue in self._balls:
            squash = max(0.0, 1 - since / SQUASH)
            wide, tall = 0.05 + 0.05 * squash, 0.05 - 0.02 * squash
            glow = np.exp(-(((self.x - x) / wide) ** 2) - ((self.y - y) / tall) ** 2)
            fade = 1 - max(0.0, age - (LIFE - 1.5)) / 1.5
            frame = mix_white(
                frame + self.hue(hue) * (glow * fade)[:, None], 0.6 * glow * squash
            )
        for x, age, hue in self._splashes:
            fade = 1 - age / SPLASH_LIFE
            ring = bump(self.distance_to(x, FLOOR) - (1 - fade) * 0.3, 0.06) * fade
            frame += self.hue(hue) * ring[:, None]
        # What the balls leave behind fades slowly
        frame = self.afterglow(frame, dt, TRAIL_FADE)
        return frame + self.color(self.x) * (0.02 + 0.04 * self.energy)
