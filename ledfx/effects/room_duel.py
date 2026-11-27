from typing import Literal

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import mix_white
from ledfx.effects.utils.sections import (
    BAR,
    BAR_STEP,
    MIN_GAP,
    ONSET_WHITE,
    FlashConfig,
    MovingCutConfig,
    SectionsEffect,
    SensitivityConfig,
)

Teams = Literal["Halves", "Interleaved"]


class RoomDuel(SectionsEffect):
    """Two teams of sections, each in a color of its own: the bass strikes one team, dead
    sharp, and the mids and the treble the other, so that the room flashes one side and the
    other as the music goes back and forth, in a dark room."""

    NAME = "Room Duel"

    class Config(MovingCutConfig, SensitivityConfig, FlashConfig):
        teams: Teams = Field(
            "Halves",
            description="How the sections are split: Halves (the first half against the "
            "second) or Interleaved (every other section for one team)",
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._since_treble = 9.0

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        self._since_treble += dt
        count = self._count
        which = np.arange(count)
        bass_team = which < count / 2 if config.teams == "Halves" else which % 2 == 0
        shift = (self.beat_number // BAR) * BAR_STEP
        # The bass team in the start of the gradient, the other in the middle of it
        places = np.where(bass_team, 0.0, 0.5) + shift
        rise = heard.rise
        if heard.loud:
            if (self.on_beat or rise[0] > heard.threshold) and self._since >= MIN_GAP:
                self._since = 0.0
                self.flash(
                    bass_team, config.flash_length, 0.0, heard.level, places=places % 1
                )
            if (
                max(rise[1], rise[2]) > heard.threshold
                and self._since_treble >= MIN_GAP
            ):
                self._since_treble = 0.0
                self.flash(
                    ~bass_team, config.flash_length, 0.0, heard.level, places=places % 1
                )
        flash, opening, _ = self.flashes(dt)
        return mix_white(flash, ONSET_WHITE * opening)
