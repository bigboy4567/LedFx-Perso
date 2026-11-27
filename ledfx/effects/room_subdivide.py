import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    BAR,
    ONSET_WHITE,
    FlashConfig,
    HitConfig,
    LayoutConfig,
    SectionsEffect,
)


class RoomSubdivide(SectionsEffect):
    """The room is cut finer bar after bar: first it flashes whole on each hit, then in two
    halves taking their turn, then in four, then eight, and then starts again, every flash
    dead sharp, in a dark room."""

    NAME = "Room Subdivide"

    class Config(LayoutConfig, HitConfig, FlashConfig):
        levels: CoercedInt = Field(
            4,
            description="How many bars it takes to cut the room finer and finer before it "
            "starts again (1, 2, 4, 8... sections, a bar each)",
            ge=2,
            le=5,
        )

    config = TypedConfig(Config)

    @override
    def section_count(self) -> int:
        return 2 ** (self.beat_number // BAR % self.config.levels)

    @override
    def edges_now(self, count: int, epoch: int) -> FloatArray:
        return self._equal(count)

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        if heard.loud and self.main_hit(heard):
            if self._count == 1:
                chosen = np.ones(1, dtype=bool)
            else:
                chosen = np.arange(self._count) % 2 == self._turn % 2
            self._turn += 1
            self.flash(chosen, config.flash_length, 0.0, heard.level)
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
