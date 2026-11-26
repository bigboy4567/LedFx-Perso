from dataclasses import dataclass

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS, ROOM_HEIGHT
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump

# Glitches alive at once, at most
MAX_GLITCHES = 14
# How long a glitch lasts, in seconds
LIFE = (0.08, 0.35)
# What each band breaks the room with: how long its glitches last (the bass breaks big and
# long, the treble in tiny blinks) and how many a hit makes
BAND_LIFE = {LOWS: (0.2, 0.45), MIDS: (0.12, 0.3), HIGHS: (0.04, 0.14)}
BAND_COUNT = {LOWS: 1, MIDS: 2, HIGHS: 6}
KINDS = ("freeze", "neon", "split", "noise")
# How far, in LEDs, the colors of a split glitch slide apart
SPLIT = 4
# How long a torn frame lasts, and how far, in LEDs, the room is torn sideways
TEAR_TIME = 0.06
TEAR = 17


@dataclass
class Glitch:
    first: int
    last: int
    kind: str
    left: float
    # What a frozen stretch keeps showing, and the color of a neon one
    frozen: FloatArray
    color: FloatArray


class RoomGlitch(RoomEffect):
    """The room is a dark cyber-grid with a scanline climbing it, and the music breaks it, a
    different way for each band: a hit of the bass freezes or floods a whole device and can
    tear the room sideways, a hit of the mids splits the colors of, or floods, medium stretches
    of LEDs, and a hit of the treble fizzes a few handfuls of single LEDs with noise; the drums
    break it at random on top of that."""

    NAME = "Room Glitch"

    class Config(RoomEffect.Config):
        violence: CoercedFloat = Field(
            1.0,
            description="How many glitches the drums break the room with",
            ge=0.2,
            le=3.0,
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._glitches: list[Glitch] = []
        self._tear = 0.0
        self._tear_by = 0
        # The devices of the room, as runs of LEDs to glitch together
        edges = np.flatnonzero(np.diff(self.stage)) + 1
        self._runs = list(zip(np.r_[0, edges], np.r_[edges, self.size], strict=True))

    def _break(self, base: FloatArray, band: int | None = None) -> None:
        rng = self._rng
        life = LIFE
        kind = str(rng.choice(KINDS))
        if band == LOWS:
            # A whole device, frozen or flooded
            first, end = self._runs[int(rng.integers(len(self._runs)))]
            kind = str(rng.choice(("freeze", "neon")))
            life = BAND_LIFE[LOWS]
        elif band == MIDS:
            # A medium stretch, its colors split or flooded
            length = int(rng.integers(max(self.size // 40, 3), max(self.size // 10, 4)))
            first = int(rng.integers(max(self.size - length, 1)))
            end = min(first + length, self.size)
            kind = str(rng.choice(("split", "neon")))
            life = BAND_LIFE[MIDS]
        elif band == HIGHS:
            # A few single LEDs, fizzing
            length = int(rng.integers(2, 9))
            first = int(rng.integers(max(self.size - length, 1)))
            end = min(first + length, self.size)
            kind = "noise"
            life = BAND_LIFE[HIGHS]
        elif rng.random() < 0.4:
            first, end = self._runs[int(rng.integers(len(self._runs)))]
        else:
            length = int(rng.integers(max(self.size // 40, 1), max(self.size // 6, 2)))
            first = int(rng.integers(max(self.size - length, 1)))
            end = min(first + length, self.size)
        glitch = Glitch(
            int(first),
            int(end),
            kind,
            float(rng.uniform(*life)),
            base[first:end].copy(),
            self.hue(float(rng.random())),
        )
        self._glitches = [*self._glitches, glitch][-MAX_GLITCHES:]

    @override
    def draw(self, dt: float) -> FloatArray:
        # The grid: dark and teal, a scanline climbing it every few seconds
        up = self.y / ROOM_HEIGHT
        scan = bump(up - (self.clock * 0.35 % 1.3 - 0.15), 0.07)
        grid = (np.floor(self.x * 24) + np.floor(up * 8)) % 2
        base = (
            self.color(0.5 + 0.1 * self.x)
            * (0.07 + 0.05 * grid + 0.35 * scan + 0.3 * self.mood[0])[:, None]
        )
        if self.on_hit:
            for _ in range(
                int(self._rng.integers(1, 3)) if self._rng.random() < 0.7 else 0
            ):
                self._break(base)
        if self._rng.random() < dt * 2.0 * self.config.violence * (0.3 + self.mood[2]):
            self._break(base)
        # Each band breaks the room in its own way
        for band in (LOWS, MIDS, HIGHS):
            if self.hits[band]:
                for _ in range(BAND_COUNT[band]):
                    self._break(base, band)
        if self.hits[LOWS] and self._rng.random() < 0.5 * self.config.violence:
            self._tear = TEAR_TIME
            self._tear_by = int(self._rng.integers(-TEAR, TEAR + 1))
        if (
            self.on_beat
            and self.mood[0] > 0.8
            and self._rng.random() < 0.5 * self.config.violence
        ):
            self._tear = TEAR_TIME
            self._tear_by = int(self._rng.integers(-TEAR, TEAR + 1))
        pixels = base.copy()
        for glitch in self._glitches:
            glitch.left -= dt
            run = slice(glitch.first, glitch.last)
            if glitch.kind == "freeze":
                pixels[run] = glitch.frozen
            elif glitch.kind == "neon":
                stripes = 0.4 + 0.6 * (np.arange(glitch.last - glitch.first) % 2)
                pixels[run] = glitch.color * stripes[:, None]
            elif glitch.kind == "split":
                part = pixels[run].copy()
                part[:, 0] = np.roll(part[:, 0], SPLIT)
                part[:, 2] = np.roll(part[:, 2], -SPLIT)
                pixels[run] = part * 1.6
            else:
                count = glitch.last - glitch.first
                pixels[run] = glitch.color * self._rng.random((count, 1))
        self._glitches = [glitch for glitch in self._glitches if glitch.left > 0]
        if self._tear > 0:
            self._tear -= dt
            pixels = np.roll(pixels, self._tear_by, axis=0)
        return pixels
