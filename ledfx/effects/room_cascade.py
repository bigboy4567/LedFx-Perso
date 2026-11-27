from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    ONSET_WHITE,
    FlashConfig,
    HitConfig,
    MovingCutConfig,
    SectionsEffect,
)

Way = Literal["Alternate", "Forward", "Backward", "Outward", "Inward"]


class RoomCascade(SectionsEffect):
    """On each hit a wave of flashes runs through the sections one after another, dead sharp,
    each section snapping on a moment after the one before it and cutting out, from the
    keyboard to the PC, back, from the middle outwards or from the edges in, in a dark room."""

    NAME = "Room Cascade"

    class Config(MovingCutConfig, HitConfig, FlashConfig):
        delay: CoercedFloat = Field(
            0.06,
            description="Seconds between one section and the next in the cascade",
            ge=0.01,
            le=0.3,
        )
        way: Way = Field(
            "Alternate",
            description="Which way the cascade runs: Forward, Backward, Alternate (one "
            "way and the other, hit after hit), Outward (from the middle) or Inward",
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._runs = 0

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        if heard.loud and self.main_hit(heard):
            order = np.arange(self._count, dtype=float)
            way = config.way
            if way == "Backward" or (way == "Alternate" and self._runs % 2 == 1):
                order = order[::-1]
            elif way in ("Outward", "Inward"):
                middle = np.abs(order - (self._count - 1) / 2)
                order = middle if way == "Outward" else middle.max() - middle
            self._runs += 1
            # Sections the same distance from the start go together
            rank = np.unique(order, return_inverse=True)[1]
            for step in range(int(rank.max()) + 1):
                self.schedule(
                    step * config.delay,
                    rank == step,
                    config.flash_length,
                    0.0,
                    heard.level,
                )
        self.run_queue(dt)
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
