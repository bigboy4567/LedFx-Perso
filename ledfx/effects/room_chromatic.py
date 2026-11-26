import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import TAU, RoomEffect, smoothstep

# How far, along the whole chain, each color is thrown by a hit of its band: the red by the
# bass, the green by the mids and the blue by the treble
THROW = np.array((0.16, 0.08, 0.035))


class RoomChromatic(RoomEffect):
    """Chromatic aberration: broad stripes flow along the whole room and every band pulls one
    color of them out of register, the red thrown far by each hit of the bass, the green a
    little by the mids and the blue a hair by the treble, alternately one way and the other,
    colored fringes opening on every edge and closing again."""

    NAME = "Room Chromatic"

    class Config(RoomEffect.Config):
        stripes: CoercedFloat = Field(
            1.0, description="How many stripes cross the room", ge=0.4, le=3.0
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._way = np.ones(3)

    def _picture(self, place: FloatArray) -> FloatArray:
        """The stripes seen at a place along the chain: their colors."""
        wave = 0.5 + 0.5 * np.sin(
            (place * 7 * self.config.stripes - self.clock * 0.9) * TAU / 2
        )
        index = (place * 1.4 + self.clock * 0.04) % 1
        level = 0.12 + 0.88 * smoothstep(0.35, 0.8, wave)
        return self.color(index) * (level * (0.6 + 0.4 * self.energy))[:, None]

    @override
    def draw(self, dt: float) -> FloatArray:
        # Each hit throws its color the other way from the last one
        self._way = np.where(self.hits, -self._way, self._way)
        shift = self._way * self.pulse * THROW
        # Each color is seen a little further along the chain than the others
        return np.stack(
            [
                self._picture(self.path + shift[channel])[:, channel]
                for channel in range(3)
            ],
            axis=1,
        )
