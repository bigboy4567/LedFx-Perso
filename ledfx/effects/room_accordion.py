import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    ONSET_WHITE,
    CutConfig,
    FlashConfig,
    HitConfig,
    SectionsEffect,
)


class RoomAccordion(SectionsEffect):
    """The room's sections breathe like an accordion: with every beat the edges swing, every
    other section widening as its neighbours narrow and then the other way round, and on each
    hit the wide ones snap on, dead sharp, in a dark room."""

    NAME = "Room Accordion"

    class Config(CutConfig, HitConfig, FlashConfig):
        swing: CoercedFloat = Field(
            0.6,
            description="How far the edges swing, as a share of the way to the next one",
            ge=0.1,
            le=0.9,
        )

    config = TypedConfig(Config)

    @override
    def edges_now(self, count: int, epoch: int) -> FloatArray:
        # Each edge swings the opposite way to the one next to it, once every two beats
        reach = self.config.swing * 0.5 / count
        way = np.where(np.arange(count - 1) % 2 == 0, 1.0, -1.0)
        return self._equal(count) + way * reach * float(np.cos(np.pi * self.cycle))

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        if heard.loud and self.main_hit(heard):
            # The sections that are wide now: the even ones while the cosine is up
            wide = 0 if np.cos(np.pi * self.cycle) > 0 else 1
            chosen = np.arange(self._count) % 2 == wide
            self.flash(chosen, config.flash_length, 0.0, heard.level)
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
