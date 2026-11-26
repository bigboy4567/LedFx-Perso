from collections import deque

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect

# A beat repeat: when a band is hit the last frames of the picture are caught and looped for a
# while. How many frames each band catches (the bass a long stretch, the treble a stutter),
# how long it loops them (seconds), and the tint the loop takes
CATCH = {LOWS: 30, MIDS: 12, HIGHS: 3}
HOLD = {LOWS: 1.0, MIDS: 0.5, HIGHS: 0.25}
TINT = {LOWS: (70.0, 0.0, 0.0), MIDS: (0.0, 55.0, 0.0), HIGHS: (0.0, 0.0, 80.0)}
MEMORY = 40


class RoomBeatRepeat(RoomEffect):
    """A beat repeat on a flowing picture: it streams along the room, and every hit catches
    its last moments and loops them, stuttering, for a different time for each band: the bass
    loops half a second of it for a whole second in a red tint, the mids a quarter second for
    half a second in green, the treble just three frames for a blink in blue."""

    NAME = "Room Beat Repeat"

    class Config(RoomEffect.Config):
        flow: CoercedFloat = Field(
            1.0, description="How fast the picture flows", ge=0.3, le=3.0
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._memory: deque[FloatArray] = deque(maxlen=MEMORY)
        self._loop: list[FloatArray] = []
        self._tint = np.zeros(3)
        self._left = 0.0
        self._at = 0

    def _picture(self) -> FloatArray:
        flow = self.config.flow
        stripes = 0.3 + 0.7 * (
            0.5 + 0.5 * np.sin(self.path * 18 - self.clock * 5.0 * flow)
        )
        index = (self.path * 1.5 - self.clock * 0.3 * flow) % 1
        return self.color(index) * (stripes * (0.5 + 0.5 * self.energy))[:, None]

    @override
    def draw(self, dt: float) -> FloatArray:
        picture = self._picture()
        self._memory.append(picture)
        for band in (LOWS, MIDS, HIGHS):
            if self.hits[band] and len(self._memory) >= 2:
                caught = list(self._memory)[-CATCH[band] :]
                self._loop = [frame.copy() for frame in caught]
                self._tint = np.array(TINT[band])
                self._left = HOLD[band]
                self._at = 0
        if self._left > 0 and self._loop:
            self._left -= dt
            frame = self._loop[self._at % len(self._loop)]
            self._at += 1
            return frame + self._tint * 0.5
        return picture
