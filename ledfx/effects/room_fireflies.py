import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import TAU, RoomEffect

# How fast the fireflies of a patch blink on their own, as a share of the beat (some a bit
# slower, some a bit faster than the music), and how far they may be from it
RATE_SPREAD = 0.2
RATE_LIMITS = (0.6, 1.5)
# A beat heard brings the fireflies this much more in step; without beats they fall out of step
# at this rate (a second)
SYNC_STEP = 0.12
SYNC_LOSS = 0.1
# At full step the beat pulls a firefly's phase round this hard (turns per beat)
PULL = 8.0
# A flash fades at this rate (turns of its own cycle), and the music sets how bright it is
FADE = 7.0
FLOOR = 0.03
KICK_SHARE = 0.25


class RoomFireflies(RoomEffect):
    """Fireflies blink all over the room, each lighting a patch of it, every one at its own
    pace and at random, as if the music were not there. Every beat heard brings them a little
    more in step, until the whole room blinks together on the beat; when the beats stop they
    drift apart again. The harder the music, the brighter they flash."""

    NAME = "Room Fireflies"

    class Config(RoomEffect.Config):
        fireflies: CoercedInt = Field(
            48,
            description="How many fireflies there are (each lights a patch of the room)",
            ge=8,
            le=200,
        )
        pull: CoercedFloat = Field(
            1.0,
            description="How hard the beat pulls them into step (0 leaves them blinking at random)",
            ge=0.0,
            le=3.0,
        )

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        count = min(int(self.config.fireflies), self.size)
        seeds = self._rng.choice(self.size, size=count, replace=False)
        # Each LED belongs to the firefly nearest to it
        nearest = np.full(self.size, np.inf)
        self._owner = np.zeros(self.size, dtype=int)
        for index, led in enumerate(seeds):
            distance = np.hypot(self.x - self.x[led], self.y - self.y[led])
            closer = distance < nearest
            nearest[closer] = distance[closer]
            self._owner[closer] = index
        self._phase: FloatArray = self._rng.random(count)
        self._rate: FloatArray = np.clip(
            1 + RATE_SPREAD * self._rng.standard_normal(count), *RATE_LIMITS
        )
        spread = float(np.ptp(self.x)) or 1.0
        self._place: FloatArray = np.clip((self.x[seeds] - self.x.min()) / spread, 0, 1)
        # How much in step they are, 0 (random) to 1 (together), and the beat clock last seen
        self.order = 0.0
        self._seen = self.cycle

    @property
    def coherence(self) -> float:
        """How much the fireflies blink together: 0 when they are scattered round their cycle,
        1 when they are all at the same point of it."""
        return float(np.abs(np.exp(1j * TAU * self._phase).mean()))

    @override
    def draw(self, dt: float) -> FloatArray:
        real = self.step()
        advanced = max(0.0, self.cycle - self._seen)
        self._seen = self.cycle
        if self.on_beat:
            self.order = min(1.0, self.order + SYNC_STEP)
        self.order *= float(np.exp(-real * SYNC_LOSS))
        # Each firefly runs at its own pace and is pulled toward the beat's phase
        pull = self.config.pull * PULL * self.order
        gap = np.sin(TAU * (self.beat_phase - self._phase)) / TAU
        self._phase = (self._phase + (self._rate + pull * gap) * advanced) % 1.0
        flash = np.exp(-FADE * self._phase)
        loud = (
            0.3
            + 0.7 * min(1.0, self.energy * 1.5)
            + KICK_SHARE * self.kick * self.order
        )
        bright = np.clip(FLOOR + loud * flash, 0, 1)
        colors = self.color(self._place)
        return colors[self._owner] * bright[self._owner, None]
