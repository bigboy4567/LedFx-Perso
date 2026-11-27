from typing import Literal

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
    SectionsEffect,
)

Axis = Literal["Across", "Chain", "Up"]


class RoomShards(SectionsEffect):
    """Shards of light: on each hit a handful of narrow slivers of the room, each at a place
    and of a width of its own and in a color of its own, snap on dead sharp, hold for a
    moment and cut out, in a dark room."""

    NAME = "Room Shards"

    class Config(HitConfig, FlashConfig):
        shards: CoercedInt = Field(
            5, description="How many shards flash on each hit", ge=1, le=12
        )
        width: CoercedFloat = Field(
            0.1,
            description="How wide a shard is, as a share of the room",
            ge=0.02,
            le=0.4,
        )
        axis: Axis = Field(
            "Across",
            description="Where the shards are laid: Across (from the keyboard to the PC), "
            "Chain (along the chain of devices) or Up (from the desk to the wall)",
        )

    config = TypedConfig(Config)

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        heard = self.listen(dt)
        place = self._places[config.axis]
        if heard.loud and self.main_hit(heard):
            leds = np.zeros(self.size, dtype=bool)
            colors = np.zeros((self.size, 3))
            for _ in range(config.shards):
                centre = self._rng.random()
                half = config.width * self._rng.uniform(0.5, 1.5) / 2
                inside = np.abs(place - centre) <= half
                leds |= inside
                colors[inside] = self.color(np.array([self._rng.random()]))[0]
            self.flash_leds(leds, colors, config.flash_length, heard.level)
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
