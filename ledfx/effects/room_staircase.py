from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    BAR,
    ONSET,
    ONSET_WHITE,
    MovingCutConfig,
    SectionsEffect,
)

Climb = Literal["Up", "Down", "Alternate"]


class RoomStaircase(SectionsEffect):
    """A staircase of light, a bar of music long: on the first beat of the bar the first
    steps of the room snap on, on each beat after it more sections join them, dead sharp
    with a white flash as they open, until the whole room is lit on the last beat, and then
    all of it cuts out and the staircase starts again."""

    NAME = "Room Staircase"

    class Config(MovingCutConfig):
        climb: Climb = Field(
            "Up",
            description="Which end the staircase climbs from: Up (the first section), "
            "Down (the last) or Alternate (one and the other, bar after bar)",
        )

    config = TypedConfig(Config)

    @override
    def draw(self, dt: float) -> FloatArray:
        self.cut()
        count = self._count
        beat = self.beat_number % BAR
        bar = self.beat_number // BAR
        lit_now = int(np.ceil((beat + 1) / BAR * count))
        lit_before = int(np.ceil(beat / BAR * count))
        which = np.arange(count)
        climb = self.config.climb
        down = climb == "Down" or (climb == "Alternate" and bar % 2 == 1)
        if down:
            lit = which >= count - lit_now
            fresh = lit & (which < count - lit_before)
        else:
            lit = which < lit_now
            fresh = lit & (which >= lit_before)
        colors = self.color((which + 0.5) / count)
        # The new steps open white, for the start of their beat
        opening = np.clip(1 - self.beat_phase / ONSET, 0.0, 1.0)
        out = (
            colors[self._section]
            * (lit[self._section] * (0.65 + 0.35 * self.kick))[:, None]
        )
        return mix_white(out, ONSET_WHITE * opening * fresh[self._section])
