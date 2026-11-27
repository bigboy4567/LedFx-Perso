import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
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


class RoomPanels(SectionsEffect):
    """The room is a wall of panels, the sections across it cut into rows from the desk up to
    the wall: on each hit a share of the panels snap on, each in its own color of the
    gradient, hold for a moment and cut out, in a dark room."""

    NAME = "Room Panels"

    class Config(MovingCutConfig, HitConfig, FlashConfig):
        rows: CoercedInt = Field(
            3,
            description="How many rows the room is cut into, from the desk up to the wall",
            ge=1,
            le=4,
        )
        density: CoercedFloat = Field(
            0.4,
            description="The share of the panels that flash on each hit",
            ge=0.1,
            le=1.0,
        )

    config = TypedConfig(Config)

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        rows = config.rows
        row = np.minimum((self._places["Up"] * rows).astype(int), rows - 1)
        panel = self._section * rows + row
        panels = self._count * rows
        if heard.loud and self.main_hit(heard):
            chosen = self._rng.random(panels) < config.density
            if not chosen.any():
                chosen[int(self._rng.integers(panels))] = True
            self.flash(chosen, config.flash_length, 0.0, heard.level, of=panel)
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
