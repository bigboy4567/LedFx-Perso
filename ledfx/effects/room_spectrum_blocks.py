import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.sections import MovingCutConfig, SectionsEffect


class RoomSpectrumBlocks(SectionsEffect):
    """The room's sections are the music's spectrum from the bass to the treble, the bass
    at one end: each section snaps on dead sharp, in its own color of the gradient, the
    moment its part of the spectrum rises over the threshold, and cuts out as it falls
    under it, in a dark room."""

    NAME = "Room Spectrum Blocks"

    class Config(MovingCutConfig):
        sections: CoercedInt = Field(
            8, description="How many sections the room is cut into", ge=2, le=12
        )
        threshold: CoercedFloat = Field(
            0.5,
            description="How loud a part of the spectrum must be for its section to light",
            ge=0.1,
            le=0.9,
        )
        hold: CoercedFloat = Field(
            0.08,
            description="Seconds a section stays lit after its part of the spectrum falls",
            ge=0.0,
            le=0.4,
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._until = np.zeros(0)

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        count = self._count
        if self._until.size != count:
            self._until = np.zeros(count)
        position = (np.arange(count) + 0.5) / count
        # The three bands spread over the sections, from the bass to the treble
        level = np.interp(position, [0.0, 0.5, 1.0], self.mood)
        on = level > config.threshold
        self._until = np.where(on, config.hold, self._until - dt)
        lit = on | (self._until > 0)
        colors = self.color(position)
        gain = 0.6 + 0.4 * level
        return colors[self._section] * (lit * gain)[self._section][:, None]
