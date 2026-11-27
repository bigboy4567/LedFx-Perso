from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.sections import (
    BANDS,
    HitConfig,
    MovingCutConfig,
    SectionsEffect,
)

Grow = Literal["Start", "Center", "End"]


class RoomLevelBlocks(SectionsEffect):
    """A volume meter made of sections: the louder the music, the more sections are lit, dead
    sharp, each in its color of the gradient, growing from one end of the room or from the
    middle, and when it gets quieter they cut out one step at a time, in a dark room."""

    NAME = "Room Level Blocks"

    class Config(MovingCutConfig, HitConfig):
        sections: CoercedInt = Field(
            8, description="How many sections the room is cut into", ge=2, le=12
        )
        grow: Grow = Field(
            "Start",
            description="Where the meter grows from: Start (the first section), Center "
            "(the middle) or End (the last section)",
        )
        fall: CoercedFloat = Field(
            0.12,
            description="Seconds between one step down and the next, as it gets quieter",
            ge=0.03,
            le=0.5,
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._shown = 0
        self._since_drop = 0.0

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        count = self._count
        band = BANDS.get(config.reacts_to)
        level = float(self.mood.max() if band is None else self.mood[band])
        target = min(1.0, level * (0.4 + 1.2 * config.sensitivity)) * count
        goal = int(np.ceil(target - 1e-9))
        if goal >= self._shown:
            # Up in one go
            self._shown = goal
            self._since_drop = 0.0
        else:
            # Down a step at a time
            self._since_drop += dt
            if self._since_drop >= config.fall:
                self._since_drop = 0.0
                self._shown = max(self._shown - 1, goal)
        which = np.arange(count)
        if config.grow == "Start":
            lit = which < self._shown
        elif config.grow == "End":
            lit = which >= count - self._shown
        else:
            nearness = np.argsort(
                np.argsort(np.abs(which - (count - 1) / 2), kind="stable")
            )
            lit = nearness < self._shown
        colors = self.color((which + 0.5) / count)
        return colors[self._section] * lit[self._section][:, None]
