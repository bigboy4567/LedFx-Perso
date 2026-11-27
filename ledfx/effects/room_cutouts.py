import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.sections import (
    FlashConfig,
    HitConfig,
    MovingCutConfig,
    PatternConfig,
    SectionsEffect,
)


class RoomCutouts(SectionsEffect):
    """The negative of Room Sections: the room is lit in its gradient, and on each hit some
    of the sections are cut out of it, dead sharp, black against the rest, for a moment, so
    that the edges of the sections show as dark blocks in the light."""

    NAME = "Room Cutouts"

    class Config(MovingCutConfig, PatternConfig, HitConfig, FlashConfig):
        lit: CoercedFloat = Field(
            0.7,
            description="How bright the room is, between the cutouts",
            ge=0.1,
            le=1.0,
        )

    config = TypedConfig(Config)

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        if heard.loud and self.main_hit(heard):
            self.flash(self.choose(), config.flash_length, 0.0, heard.level)
        _, _, level = self.flashes(dt)
        # How cut out each LED is, 1 for black down to 0 for the light again
        cut = np.where(self._gain > 0, level / np.maximum(self._gain, 1e-9), 0.0)
        room = self.color(self._place * 0.999) * (
            config.lit * (0.35 + 0.65 * self.energy)
        )
        return room * (1 - np.clip(cut, 0.0, 1.0))[:, None]
