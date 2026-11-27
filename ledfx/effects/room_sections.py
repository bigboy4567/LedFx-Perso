import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat, CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    BAR,
    ONSET_WHITE,
    SPARK_LENGTH,
    FlashConfig,
    HitConfig,
    MovingCutConfig,
    PatternConfig,
    SectionsEffect,
)

# How fast the flowing phase comes and goes (a second)
FADE_IN = 4.0


class RoomSections(SectionsEffect):
    """The room is cut into sections that flash with the music, vivid and dead sharp, in a
    dark room: on each hit some of the sections snap on in a color of the gradient, hold for
    a moment and cut out, leaving a short dark pause before they can flash again, the others
    taking their turn (every other one, one after another, or at random), while a treble hit
    sets off a quick flash of a contrasting color somewhere else. The flashes can be made to
    react to the bass, the mids or the highs alone. Every few bars the sections themselves
    move: their edges jump or glide to new places, the room being cut another way. A smooth
    gradient can be made to flow behind the flashes, and to take their place for a bar every
    few bars, but nothing is lit between the flashes unless asked."""

    NAME = "Room Sections"

    class Config(MovingCutConfig, PatternConfig, HitConfig, FlashConfig):
        flow: CoercedFloat = Field(
            0.0,
            description="How much of a smooth flowing gradient shows behind the flashes "
            "(0 leaves the room dark between them)",
            ge=0.0,
            le=1.0,
        )
        fluid_every: CoercedInt = Field(
            0,
            description="Every this many bars the flashes make way for a flowing gradient "
            "for a bar (0 for never)",
            ge=0,
            le=32,
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._fluid = 0.0

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        # The flowing phase: the last bar of every few
        bar = self.beat_number // BAR
        flowing = (
            config.fluid_every > 0
            and bar % config.fluid_every == config.fluid_every - 1
        )
        self._fluid += ((1.0 if flowing else 0.0) - self._fluid) * min(
            1.0, dt * FADE_IN
        )
        if heard.loud and self._fluid < 0.5:
            if self.main_hit(heard):
                self.flash(self.choose(), config.flash_length, 0.0, heard.level)
            if self.spark_hit(heard):
                spark = np.zeros(self._count, dtype=bool)
                spark[int(self._rng.integers(self._count))] = True
                # A contrasting color, on the other side of the gradient
                self.flash(spark, config.flash_length * SPARK_LENGTH, 0.5, heard.level)
        flash, opening, _ = self.flashes(dt)
        # Nothing between the flashes, unless a gradient is asked to flow there, as it does
        # in the flowing phase
        strength = config.flow + (1 - config.flow) * 0.85 * self._fluid
        if strength <= 0:
            return mix_white(flash, ONSET_WHITE * opening)
        wash = self.color((self.path * 1.3 - self.clock * 0.06 + bar * 0.1) % 1) * (
            strength * (0.25 + 0.5 * self.energy)
        )
        return mix_white(np.maximum(flash, wash), ONSET_WHITE * opening)
