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


class RoomBeacons(SectionsEffect):
    """Emergency beacons: the sections are two sets, every other one, in two contrasting
    colors of the gradient, and on each hit one set blinks a few times, dead sharp, and then
    the other, in a dark room."""

    NAME = "Room Beacons"

    class Config(MovingCutConfig, HitConfig, FlashConfig):
        blinks: CoercedInt = Field(
            2,
            description="How many times each set blinks on a hit",
            ge=1,
            le=4,
        )

    config = TypedConfig(Config)

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        # A new round only when the last one is over
        if heard.loud and not self._queue and self.main_hit(heard):
            which = np.arange(self._count)
            first = which % 2 == 0
            places = np.where(first, 0.0, 0.5)
            shift = (self.beat_number // BAR) * BAR_STEP
            length = config.flash_length * 0.6
            # Long enough for the section to have rested before its next blink
            spacing = length + config.pause + 0.02
            for blink in range(config.blinks):
                self.schedule(
                    blink * spacing, first, length, shift, heard.level, places=places
                )
            for blink in range(config.blinks):
                self.schedule(
                    (config.blinks + blink) * spacing,
                    ~first,
                    length,
                    shift,
                    heard.level,
                    places=places,
                )
        self.run_queue(dt)
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
