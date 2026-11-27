from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.sections import HitConfig, MovingCutConfig, SectionsEffect

Groups = Literal["Alternate", "Together"]
# Each hit slides the colors this far along the gradient
SHIFT = 0.17


class RoomStrobeZones(SectionsEffect):
    """The room is cut into zones that strobe: while the music is being struck the zones
    blink on and off dead sharp, fast, every other zone lit while the others are dark and
    then the other way round, each in a color of the gradient that changes with every hit,
    and the strobing stops a moment after the last hit, leaving the room dark."""

    NAME = "Room Strobe Zones"

    class Config(MovingCutConfig, HitConfig):
        rate: CoercedFloat = Field(
            12.0,
            description="How many times a second the zones strobe",
            ge=3.0,
            le=30.0,
        )
        duty: CoercedFloat = Field(
            0.4,
            description="The share of each strobe a zone is lit",
            ge=0.15,
            le=0.8,
        )
        hold: CoercedFloat = Field(
            0.3,
            description="Seconds the strobing goes on after a hit",
            ge=0.05,
            le=1.0,
        )
        groups: Groups = Field(
            "Alternate",
            description="Alternate (every other zone is lit while the others are dark, "
            "then the other way round) or Together (all at once)",
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._hold = 0.0
        self._shift = 0.0

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        if self.main_hit(heard):
            self._hold = config.hold
            self._shift += SHIFT
        self._hold = max(self._hold - dt, 0.0)
        if self._hold <= 0:
            return np.zeros((self.size, 3))
        zone = np.arange(self._count)
        phase = (self.clock * config.rate) % 1
        late = 0.5 * (zone % 2) if config.groups == "Alternate" else np.zeros(zone.size)
        lit = (phase + late) % 1 < config.duty
        colors = self.color(((zone + 0.5) / self._count + self._shift) % 1)
        return (
            colors[self._section]
            * (lit[self._section] * (0.7 + 0.3 * heard.level))[:, None]
        )
