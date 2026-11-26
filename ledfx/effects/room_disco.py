import numpy as np
from typing_extensions import override

from ledfx.effects.utils.corsair import ROOM_HEIGHT
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import TAU, RoomEffect, bump, mix_white

# Where the spotlights hang (x, y) and where each one points at first (radians, 0 to the
# right, up positive): the keyboard's corner, the mat, the foot of the PC and the wall
SPOTS = (
    (0.02, 0.0, 0.55),
    (0.5, 0.0, 1.57),
    (0.8, 0.0, 2.2),
    (0.82, ROOM_HEIGHT, -1.57),
)
# How far each swings, and how fast (radians, and radians a second)
SWING = (0.9, 1.1, 0.8, 1.3)
RATE = (0.7, 1.0, 0.55, 1.3)
# How wide a beam is, the most a kick widens it, and how far its light carries
WIDTH = 0.13
KICK_WIDTH = 0.12
REACH = 1.6


class RoomDisco(RoomEffect):
    """Four spotlights sweep the room from the keyboard, the mat, the PC and the wall,
    crossing in colored beams that snap to a new aim and flash on every kick, over the
    glitter of a mirror ball that follows the treble."""

    NAME = "Room Disco"

    def begin(self) -> None:
        self._time = 0.0
        self._hue = 0.0
        self._jump = np.zeros(len(SPOTS))
        # What each spotlight sees of each LED: how far, and at what angle
        self._distance = []
        self._angle = []
        for x, y, _ in SPOTS:
            dx, dy = self.x - x, self.y - y
            self._distance.append(np.hypot(dx, dy))
            self._angle.append(np.arctan2(dy, dx))

    @override
    def draw(self, dt: float) -> FloatArray:
        self._time += dt * (0.7 + 0.5 * self.energy)
        if self.on_beat:
            # Every kick snaps the beams to a new aim and shifts their colors
            self._jump = self._jump + self._rng.uniform(-0.5, 0.5, len(SPOTS))
            self._hue = (self._hue + 0.09) % 1
        pixels = np.zeros((self.size, 3))
        width = WIDTH + KICK_WIDTH * self.kick
        for spot, (_, _, aim) in enumerate(SPOTS):
            angle = (
                aim
                + SWING[spot] * np.sin(self._time * RATE[spot] + spot * 1.7)
                + self._jump[spot]
            )
            away = (self._angle[spot] - angle + np.pi) % TAU - np.pi
            beam = bump(away, width) * np.exp(-self._distance[spot] / REACH)
            pixels += (
                self.hue((spot / len(SPOTS) + self._hue) % 1) * beam[:, None] * 1.5
            )
        # A mirror ball: flecks of light that come and go, thicker with the treble
        flecks = self._rng.random(self.size) < 0.015 + 0.14 * self.mood[2]
        glitter = (
            self.color(self._rng.random(self.size))
            * (flecks * self._rng.uniform(0.5, 1.0, self.size))[:, None]
        )
        pixels += glitter + self.color(self.x) * 0.03
        return mix_white(
            pixels, 0.35 * self.kick * np.clip(pixels.max(axis=1) / 255, 0, 1)
        )
