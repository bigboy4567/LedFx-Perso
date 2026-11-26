from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, mix_white

# How the room is cut into sections, and which of them flash on each hit
Layout = Literal["Across", "Chain", "Devices"]
Pattern = Literal["Alternate", "Chase", "Random"]

# A hit is a band that rises this far over its own recent level (followed at this rate a
# second): from the first number when the sensitivity is 0 down to the second when it is 1
BASE_FOLLOW = 4.0
LEAST_SENSITIVE = 0.55
MOST_SENSITIVE = 0.08
# A quiet moment is not flashed at, up to this level of the music when the sensitivity is 0
QUIET = 0.35
# Seconds between two hits that set off flashes
MIN_GAP = 0.09
# The treble's own quick flashes last this share of a flash, and the treble must rise this
# much further than the rest to set one off
SPARK_LENGTH = 0.45
SPARK_HARDER = 1.1
# Seconds a flash takes to fade out when the fade is all the way up
FADE_TIME = 0.6
# What a section keeps of its last color while it is dark, so the cuts show against it
GHOST = 0.05
# Each bar of music the colors slide this far along the gradient
BAR_STEP = 0.19
# A flash opens white for this share of its length, this white
ONSET = 0.25
ONSET_WHITE = 0.35
# How fast the flowing phase comes and goes (a second)
FLUID_EASE = 4.0
# Bars of music in a bar
BAR = 4


class RoomSections(RoomEffect):
    """The room is cut into sections that flash with the music, vivid and dead sharp: on each
    hit some of the sections snap on in a color of the gradient, hold for a moment and cut
    out, leaving a short dark pause before they can flash again, the others taking their
    turn (every other one, one after another, or at random), while a treble hit sets off a
    quick flash of a contrasting color somewhere else. Between the flashes a smooth gradient
    can flow behind them, and every few bars the flashes make way for it for a bar."""

    NAME = "Room Sections"

    class Config(RoomEffect.Config):
        sections: CoercedInt = Field(
            4, description="How many sections the room is cut into", ge=2, le=12
        )
        layout: Layout = Field(
            "Across",
            description="How the room is cut: Across (slices from the keyboard to the PC, "
            "the wall above the PC cut with it), Chain (along the chain of devices, the "
            "wall last) or Devices (whole devices, never cut)",
        )
        pattern: Pattern = Field(
            "Alternate",
            description="Which sections flash on each hit: Alternate (every other one, then "
            "the others), Chase (one after another) or Random",
        )
        sensitivity: CoercedFloat = Field(
            0.6,
            description="How easily the music sets off a flash: low waits for a hard hit, "
            "high flashes on soft ones",
            ge=0.0,
            le=1.0,
        )
        flash_length: CoercedFloat = Field(
            0.15,
            description="How long each flash stays on, in seconds",
            ge=0.03,
            le=0.8,
        )
        fade: CoercedFloat = Field(
            0.0,
            description="0 cuts each flash dead, 1 lets it fade out smoothly",
            ge=0.0,
            le=1.0,
        )
        pause: CoercedFloat = Field(
            0.05,
            description="The dark pause a section keeps after a flash, in seconds",
            ge=0.0,
            le=0.4,
        )
        flow: CoercedFloat = Field(
            0.2,
            description="How much of a smooth flowing gradient shows behind the flashes",
            ge=0.0,
            le=1.0,
        )
        fluid_every: CoercedInt = Field(
            8,
            description="Every this many bars the flashes make way for a flowing gradient "
            "for a bar (0 for never)",
            ge=0,
            le=32,
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._cut_for: tuple[int, str] | None = None
        # How recent the music has been, to tell a hit from a loud passage
        self._base = np.zeros(3)
        self._since = 9.0
        self._turn = 0
        self._fluid = 0.0

    def _arrange(self) -> None:
        """Cut the room into sections, and start them dark; again when the cut is changed."""
        count, layout = self.config.sections, self.config.layout
        if self._cut_for == (count, layout):
            return
        self._cut_for = (count, layout)
        if layout == "Across":
            span = float(np.ptp(self.x)) or 1.0
            place = (self.x - self.x.min()) / span
        elif layout == "Chain":
            place = self.path
        else:
            place = self.stage / max(int(self.stage.max()), 1)
        self._section = np.minimum((place * count).astype(int), count - 1)
        # Per section: the seconds since its flash began, how long it lasts and how long
        # before the section may flash again, its color and how bright
        self._age = np.full(count, 99.0)
        self._length = np.full(count, 0.1)
        self._done = np.full(count, 0.1)
        self._color = np.zeros((count, 3))
        self._gain = np.zeros(count)

    def _choose(self) -> np.ndarray:
        """The sections this hit is for."""
        count = self.config.sections
        which = np.arange(count)
        if self.config.pattern == "Alternate":
            chosen = which % 2 == self._turn % 2
        elif self.config.pattern == "Chase":
            chosen = which == self._turn % count
        else:
            chosen = np.zeros(count, dtype=bool)
            chosen[self._rng.choice(count, max(count // 2, 1), replace=False)] = True
        self._turn += 1
        return chosen

    def _flash(self, sections: np.ndarray, length: float, shift: float) -> None:
        """Set the given sections flashing, those that have rested enough since the last."""
        config = self.config
        ready = self._age >= self._done + config.pause
        chosen = sections & ready
        if not chosen.any():
            return
        count = config.sections
        bar = self.beat_number // BAR
        place = (np.flatnonzero(chosen) + 0.5) / count + bar * BAR_STEP + shift
        self._color[chosen] = self.color(place % 1)
        self._gain[chosen] = 0.7 + 0.3 * float(self.levels.max())
        self._age[chosen] = 0.0
        self._length[chosen] = length
        self._done[chosen] = length + config.fade * FADE_TIME

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self._arrange()
        real = dt / self.pace
        sensitivity = config.sensitivity
        # The flowing phase: the last bar of every few
        bar = self.beat_number // BAR
        flowing = (
            config.fluid_every > 0
            and bar % config.fluid_every == config.fluid_every - 1
        )
        self._fluid += ((1.0 if flowing else 0.0) - self._fluid) * min(
            1.0, dt * FLUID_EASE
        )
        # What each band has risen over its recent level
        rise = self.levels - self._base
        self._base += (self.levels - self._base) * min(1.0, real * BASE_FOLLOW)
        threshold = LEAST_SENSITIVE - (LEAST_SENSITIVE - MOST_SENSITIVE) * sensitivity
        loud = float(self.levels.max()) >= QUIET * (1 - sensitivity)
        self._since += dt
        if loud and self._fluid < 0.5:
            hit = self.on_beat or max(rise[LOWS], rise[MIDS]) > threshold
            if hit and self._since >= MIN_GAP:
                self._since = 0.0
                self._flash(self._choose(), config.flash_length, 0.0)
            if rise[HIGHS] > threshold * SPARK_HARDER:
                spark = np.zeros(config.sections, dtype=bool)
                spark[int(self._rng.integers(config.sections))] = True
                # A contrasting color, on the other side of the gradient
                self._flash(spark, config.flash_length * SPARK_LENGTH, 0.5)
        self._age += dt
        # Each flash is on for its length, then cut dead or faded out
        over = self._age - self._length
        tail = FADE_TIME * config.fade
        fading = np.clip(1 - over / max(tail, 1e-9), 0.0, 1.0) ** 2 if tail > 0 else 0.0
        level = np.where(over < 0, 1.0, fading) * self._gain
        opening = np.clip(1 - self._age / (ONSET * self._length), 0.0, 1.0) * (over < 0)
        section = self._section
        flash = self._color[section] * level[section][:, None]
        ghost = self._color[section] * GHOST
        # The smooth gradient behind the flashes, all there is in the flowing phase
        strength = config.flow + (1 - config.flow) * 0.85 * self._fluid
        wash = self.color((self.path * 1.3 - self.clock * 0.06 + bar * 0.1) % 1) * (
            strength * (0.25 + 0.5 * self.energy)
        )
        lit = np.maximum(flash, ghost + wash)
        return mix_white(lit, ONSET_WHITE * opening[section])
