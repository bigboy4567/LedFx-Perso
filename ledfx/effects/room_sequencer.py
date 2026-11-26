import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white

# Beats in a bar, and how fast a pattern change flashes away
BEATS = 4
CHANGE_FADE = 6.0
# How fast the flecks of the sparkle pattern fade
SPARKLE_FADE = 9.0
# On top of the pattern each band has an accent of its own: the bass a ring out of the PC, the mids
# a bar sweeping across the room, the treble a spray of flecks; how fast the ring and the bar
# travel (desk widths a second), how long they last, and the color of each
RING_SPEED = 2.2
SWEEP_TIME = 0.3
SPRAY = 0.3
ACCENT_HUE = {LOWS: 0.02, MIDS: 0.38, HIGHS: 0.75}
STRIPES = 10.0
PATTERNS = (
    "flash",
    "sweep",
    "up and down",
    "checker",
    "center out",
    "edges in",
    "device chase",
    "sparkle",
)


class RoomSequencer(RoomEffect):
    """A VJ in a box: the room plays one pattern after another, one per bar, always locked
    to the beat: it flashes, sweeps, alternates the wall and the desk, checkers, spreads
    from the PC, closes in, chases from device to device and sparkles. On top of the pattern
    each band has its own accent: every hit of the bass sends a ring out of the PC, every hit
    of the mids a bar sweeping across the room, every hit of the treble a spray of flecks."""

    NAME = "Room Sequencer"

    class Config(RoomEffect.Config):
        bars_per_pattern: CoercedInt = Field(
            1, description="Bars of music before the next pattern", ge=1, le=8
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._pattern = 0
        self._ring = 9.0
        self._sweep = 9.0
        self._flecks: FloatArray = np.zeros(self.size)
        self._hub_distance = self.distance_to(*self.hub)
        self._change = 0.0
        hub_x, hub_y = self.hub
        self._radius = np.hypot(self.x - hub_x, (self.y - hub_y) * 1.2)
        self._reach = float(self._radius.max()) or 1.0

    def _level(self, pattern: int, phase: float, beat: int, dt: float) -> FloatArray:
        """How bright each LED is in a pattern, a beat's phase (0 to 1) into it."""
        fade = (1 - phase) ** 1.5
        if pattern == 0:
            return np.full(self.size, fade)
        if pattern == 1:
            position = phase if beat % 2 == 0 else 1 - phase
            return bump(self.x - position, 0.1) + 0.2 * fade * (self.x < position)
        if pattern == 2:
            high = self.y > 0.3
            return np.where(high == (beat % 2 == 0), fade, 0.06)
        if pattern == 3:
            stripes = (np.floor(self.x * STRIPES) + np.floor(self.y * STRIPES)) % 2
            return np.where(stripes == beat % 2, fade, 0.06)
        if pattern in (4, 5):
            reach = phase if pattern == 4 else 1 - phase
            return bump(self._radius / self._reach - reach, 0.12) + 0.1 * fade
        if pattern == 6:
            device = beat % max(int(self.stage.max()) + 1, 1)
            previous = (device - 1) % max(int(self.stage.max()) + 1, 1)
            return np.where(
                self.stage == device,
                fade,
                np.where(self.stage == previous, 0.25 * fade, 0.05),
            )
        # Sparkle: flecks that come and fade, not noise redrawn every frame
        chance = (2.0 + 8.0 * self.mood[2]) * self.alive * dt
        flecks = np.where(
            self._rng.random(self.size) < chance, self._rng.random(self.size), 0.0
        )
        return 0.03 + self.afterglow(flecks, dt, SPARKLE_FADE)

    @override
    def draw(self, dt: float) -> FloatArray:
        # The beat and the bar come from the clock locked to the music, which keeps going
        # while the music plays even when no beat is heard (counting the beats heard would
        # freeze the pattern then) and stands still when the music stops
        beat = self.beat_number
        bar = beat // BEATS
        pattern = (bar // self.config.bars_per_pattern) % len(PATTERNS)
        if pattern != self._pattern:
            self._pattern = pattern
            self._change = 1.0
        self._change *= float(np.exp(-dt * CHANGE_FADE))
        phase = self.beat_phase
        level = np.clip(self._level(pattern, phase, beat, dt), 0, 1)
        index = (bar * 0.137 + 0.5 * self.x + 0.2 * self.y + 0.1 * phase) % 1
        lit = self.color(index) * (0.04 + 0.96 * level)[:, None]
        # The accents of the bands
        if self.hits[LOWS]:
            self._ring = 0.0
        if self.hits[MIDS]:
            self._sweep = 0.0
        if self.hits[HIGHS]:
            self._flecks = np.maximum(
                self._flecks,
                (self._rng.random(self.size) < SPRAY)
                * self._rng.uniform(0.6, 1.0, self.size),
            )
        self._ring += dt
        self._sweep += dt
        self._flecks *= float(np.exp(-dt * 12))
        ring = bump(self._hub_distance - self._ring * RING_SPEED, 0.15) * float(
            np.exp(-self._ring * 3)
        )
        bar = bump(self.x - min(self._sweep / SWEEP_TIME, 1.2), 0.07) * (
            self._sweep < SWEEP_TIME * 1.3
        )
        lit = (
            lit
            + self.hue(ACCENT_HUE[LOWS]) * ring[:, None]
            + self.hue(ACCENT_HUE[MIDS]) * bar[:, None]
        )
        lit = lit + self.hue(ACCENT_HUE[HIGHS]) * self._flecks[:, None]
        accent = np.clip(ring + bar + self._flecks, 0, 1)
        return mix_white(
            lit, 0.6 * self._change + 0.25 * self.kick * level + 0.4 * accent
        )
