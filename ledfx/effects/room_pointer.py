import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    ONSET_WHITE,
    MovingCutConfig,
    SectionsEffect,
    SensitivityConfig,
)

# How fast the white a pointer opens with dies away (a second)
OPENING_FADE = 6.0
# How fast the range of the balance it has seen shrinks back toward the balance now, and the
# least range it uses, so that the whole room is used however the music leans
RANGE_FOLLOW = 0.3
LEAST_RANGE = 0.15


class RoomPointer(SectionsEffect):
    """A pointer on the music's balance: the section where the weight of the music sits, the
    bass at one end of the room and the treble at the other, snaps on dead sharp in its color
    of the gradient and jumps from one section to another as the balance moves, in a dark
    room."""

    NAME = "Room Pointer"

    class Config(MovingCutConfig, SensitivityConfig):
        sections: CoercedInt = Field(
            8, description="How many sections the room is cut into", ge=2, le=12
        )
        spread: CoercedInt = Field(
            1,
            description="How many neighbouring sections the pointer lights",
            ge=1,
            le=4,
        )
        hold: CoercedFloat = Field(
            0.1,
            description="Seconds the pointer stays on a section before it may jump again",
            ge=0.0,
            le=0.5,
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._at = 0
        self._wait = 0.0
        self._opening = 0.0
        self._lowest = 0.5
        self._highest = 0.5

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        count = self._count
        total = float(self.mood.sum())
        self._wait -= dt
        self._opening = max(self._opening - dt * OPENING_FADE, 0.0)
        if not heard.loud or total <= 0:
            return np.zeros((self.size, 3))
        # Where the weight of the music sits: 0 for all bass, 1 for all treble
        balance = float(self.mood[MIDS] * 0.5 + self.mood[HIGHS]) / total
        # Where it is among the balances heard lately, the lowest at one end of the room and
        # the highest at the other
        follow = min(1.0, dt * RANGE_FOLLOW)
        self._lowest = (
            balance
            if balance < self._lowest
            else self._lowest + (balance - self._lowest) * follow
        )
        self._highest = (
            balance
            if balance > self._highest
            else self._highest + (balance - self._highest) * follow
        )
        scaled = (balance - self._lowest) / max(
            self._highest - self._lowest, LEAST_RANGE
        )
        goal = min(int(np.clip(scaled, 0.0, 0.999) * count), count - 1)
        if goal != self._at and self._wait <= 0:
            self._at = goal
            self._wait = config.hold
            self._opening = 1.0
        at = min(self._at, count - 1)
        which = np.arange(count)
        # As many sections as asked for, kept inside the room at its ends
        low = int(
            np.clip(at - (config.spread - 1) // 2, 0, max(count - config.spread, 0))
        )
        high = low + config.spread - 1
        lit = ((which >= low) & (which <= high))[self._section]
        color = self.color(np.array([(at + 0.5) / count]))[0]
        out = color * (lit * (0.7 + 0.3 * heard.level))[:, None]
        return mix_white(out, ONSET_WHITE * self._opening * lit)
