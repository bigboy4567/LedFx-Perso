import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white

# Beats the fuse burns for along the whole room, and beats the explosion lasts
BURN_BEATS = 8
BANG_BEATS = 2
# How far the embers glow behind the spark (LEDs), the spark's size, and how far from it a
# hit of the treble throws sparks (LEDs)
EMBERS = 24
SPARK = 2.5
THROW = 28
FLY_FADE = 9.0


class RoomFuse(RoomEffect):
    """A bomb's fuse burns along the whole room, from the keyboard to the end of the wall in
    eight beats, then it explodes. The spark at its head answers the three bands in its own
    way: the bass thumps it, a ring of light bursting round the head at every hit, the mids
    make the embers behind it crackle, and the treble throws sparks flying off it."""

    NAME = "Room Fuse"

    class Config(RoomEffect.Config):
        heat: CoercedFloat = Field(
            1.0, description="How bright the embers burn", ge=0.4, le=2.0
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._rank = np.round(self.path * max(self.size - 1, 1)).astype(int)
        self._by_rank = np.argsort(self._rank)
        self._thump = 9.0
        self._flying: FloatArray = np.zeros(self.size)

    @override
    def draw(self, dt: float) -> FloatArray:
        turn = self.cycle % (BURN_BEATS + BANG_BEATS)
        last = max(self.size - 1, 1)
        if turn >= BURN_BEATS:
            # The bomb goes off at the end of the fuse: a white-out and a shock ring from there
            since = (turn - BURN_BEATS) / BANG_BEATS
            end = self._by_rank[-1]
            ring = bump(
                self.distance_to(float(self.x[end]), float(self.y[end])) - since * 1.6,
                0.14,
            )
            lit = (
                self.color((self.path + self.clock * 0.5) % 1)
                * (ring * 0.9 + 0.2)[:, None]
            )
            return mix_white(lit, (1 - since) ** 2)
        head = turn / BURN_BEATS * last
        behind = head - self._rank
        # The fuse ahead of the spark is dim thread, what it has burnt dark ash with embers
        thread = (self._rank % 2 == 0) * 0.08 * (behind < 0)
        embers = (
            np.exp(-np.maximum(behind, 0) / EMBERS) * (behind >= 0) * self.config.heat
        )
        # The mids make the embers crackle
        crackle = 1 + 3.5 * self.pulse[MIDS] * self._rng.random(self.size)
        glow = embers * 0.6 * crackle
        spark = bump(behind, SPARK) * (0.8 + 0.2 * self._rng.random(self.size))
        # The bass: a thump from the spark, a ring of light bursting round the head
        if self.hits[LOWS]:
            self._thump = 0.0
        self._thump += dt
        led = int(self._by_rank[int(np.clip(round(head), 0, last))])
        burst = bump(
            self.distance_to(float(self.x[led]), float(self.y[led]))
            - self._thump * 1.6,
            0.1,
        ) * float(np.exp(-self._thump * 4))
        # The treble: sparks thrown off the head, flying and dying
        if self.hits[HIGHS]:
            near = np.abs(behind) < THROW
            self._flying = np.maximum(
                self._flying, (self._rng.random(self.size) < 0.55) * near
            )
        self._flying *= float(np.exp(-dt * FLY_FADE))
        ember_colors = self.hue(0.07) * (glow + thread)[:, None]
        pixels = (
            ember_colors
            + self.hue(0.15) * (spark * 1.2 + burst + self._flying)[:, None]
        )
        return mix_white(pixels, np.clip(spark * 0.7 + self._flying, 0, 1))
