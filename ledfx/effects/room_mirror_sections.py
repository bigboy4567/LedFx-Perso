from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    BAR,
    BAR_STEP,
    ONSET_WHITE,
    FlashConfig,
    HitConfig,
    MovingCutConfig,
    SectionsEffect,
)

Way = Literal["Out", "In", "Pairs"]


class RoomMirrorSections(SectionsEffect):
    """The room's sections are mirrored about its middle: on each hit a pair of sections, the
    same distance from the middle on either side, snap on together in the same color, dead
    sharp, the pairs taking their turn from the middle outwards, from the edges in, or every
    other pair at once, in a dark room."""

    NAME = "Room Mirror Sections"

    class Config(MovingCutConfig, HitConfig, FlashConfig):
        sections: CoercedInt = Field(
            6, description="How many sections the room is cut into", ge=2, le=12
        )
        way: Way = Field(
            "Out",
            description="Which pairs flash on each hit: Out (from the middle outwards), In "
            "(from the edges in) or Pairs (every other pair, then the others)",
        )

    config = TypedConfig(Config)

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        if heard.loud and self.main_hit(heard):
            which = np.arange(self._count)
            # How far in from the edge each section is, the same for its mirror image
            ring = np.minimum(which, self._count - 1 - which)
            rings = int(ring.max()) + 1
            if config.way == "Out":
                chosen = ring == rings - 1 - self._turn % rings
            elif config.way == "In":
                chosen = ring == self._turn % rings
            else:
                chosen = ring % 2 == self._turn % 2
            self._turn += 1
            places = (ring + 0.5) / rings + (self.beat_number // BAR) * BAR_STEP
            self.flash(chosen, config.flash_length, 0.0, heard.level, places=places % 1)
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
