import numpy as np
from typing_extensions import override

from ledfx.effects.utils.corsair import ROOM_HEIGHT
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white

# Meteors in the sky and impacts glowing on the desk at once, at most
MAX_METEORS = 6
MAX_IMPACTS = 8
# How long a meteor's tail is, and how wide, in desk widths
TAIL = 0.38
THICKNESS = 0.05
# A meteor that has dropped this low has hit the desk
FLOOR = 0.06
IMPACT_LIFE = 0.55
# Share of the LEDs that are stars of the night sky behind the meteors
STARS = 0.1


class RoomMeteors(RoomEffect):
    """Meteors streak down from the wall across the whole room on every percussive hit,
    white-hot heads trailing long tails, and crash on the desk in a burst of light, over a
    sky of twinkling stars."""

    NAME = "Room Meteors"

    def begin(self) -> None:
        # Each meteor: x, y, its direction (dx, dy), its speed, its color
        self._meteors: FloatArray = np.zeros((0, 6))
        # Each impact: x, age, color
        self._impacts: FloatArray = np.zeros((0, 3))
        self._hue = 0.0
        self._star = self._rng.random(self.size) < STARS
        self._star_phase = self._rng.uniform(0, 6.28, self.size)
        self._star_rate = self._rng.uniform(1.0, 4.0, self.size)

    def _launch(self) -> None:
        self._hue = (self._hue + 0.13) % 1
        angle = float(self._rng.uniform(-2.7, -0.45))
        speed = float(self._rng.uniform(1.2, 2.0))
        # From over the PC and the wall mostly, so they sweep across the whole desk
        x = float(self._rng.uniform(0.3, 1.2))
        meteor = np.array(
            [[x, ROOM_HEIGHT + 0.05, np.cos(angle), np.sin(angle), speed, self._hue]]
        )
        self._meteors = np.concatenate((self._meteors, meteor))[-MAX_METEORS:]

    @override
    def draw(self, dt: float) -> FloatArray:
        if self.on_hit:
            self._launch()
        if self.on_beat and self.energy > 0.6:
            self._launch()
        meteors = self._meteors
        meteors[:, 0] += meteors[:, 2] * meteors[:, 4] * dt
        meteors[:, 1] += meteors[:, 3] * meteors[:, 4] * dt
        landed = meteors[:, 1] < FLOOR
        for x, _, _, _, _, hue in meteors[landed]:
            impact = np.array([[x, 0.0, hue]])
            self._impacts = np.concatenate((self._impacts, impact))[-MAX_IMPACTS:]
        out = landed | (meteors[:, 0] < -0.3) | (meteors[:, 0] > 1.4)
        self._meteors = meteors[~out]
        self._impacts[:, 1] += dt
        self._impacts = self._impacts[self._impacts[:, 1] < IMPACT_LIFE]

        # A sky of stars, twinkling more with the treble
        twinkle = (
            0.5 + 0.5 * np.sin(self.clock * self._star_rate + self._star_phase)
        ) ** 4
        sky = self._star * twinkle * (0.18 + 0.5 * self.mood[2])
        pixels = np.outer(sky, np.array([210.0, 225.0, 255.0]))
        pixels += self.color(self.x) * (0.02 + 0.05 * self.energy)
        for x, y, dx, dy, _, hue in self._meteors:
            px, py = self.x - x, self.y - y
            behind = -(px * dx + py * dy)
            across = np.abs(px * dy - py * dx)
            body = (behind > -0.02) * np.exp(-np.maximum(behind, 0) / TAIL)
            streak = body * bump(across, THICKNESS * (1 + 2.0 * np.clip(behind, 0, 1)))
            head = bump(np.hypot(px, py), 0.055)
            colors = self.color((hue + 0.4 * np.clip(behind, 0, 1)) % 1)
            pixels = mix_white(pixels + colors * streak[:, None], head * 0.9)
        for x, age, hue in self._impacts:
            fade = 1 - age / IMPACT_LIFE
            distance = self.distance_to(x, 0.0)
            burst = bump(distance - age * 0.9, 0.07) + 0.8 * bump(distance, 0.1) * fade
            pixels = mix_white(
                pixels + self.hue(hue) * (burst * fade)[:, None],
                0.6 * bump(distance, 0.07) * fade**2,
            )
        return pixels
