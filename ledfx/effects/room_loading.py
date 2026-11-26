import numpy as np
from typing_extensions import override

from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white

# Beats the bar takes to fill, and beats it stays done before it starts over
LOAD_BEATS = 8
DONE_BEATS = 2
# How fast the stripes of the bar run (LEDs a second) and how wide they are (LEDs)
STRIPE_SPEED = 24.0
STRIPE_WIDTH = 7.0


class RoomLoading(RoomEffect):
    """A loading bar fills the whole room from the keyboard to the end of the wall over
    eight beats, its filled part barber-pole striped, a bright head at its front and a
    tick at the end of every device; when it is full the room flashes rainbow strobes for
    two beats and the bar starts over."""

    NAME = "Room Loading"

    class Config(RoomEffect.Config):
        pass

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._index = np.arange(self.size, dtype=float)
        # The LED where each device ends
        ends = np.zeros(self.size, dtype=bool)
        for _, end in self.runs:
            ends[max(end - 1, 0)] = True
        self._ends = ends

    @override
    def draw(self, dt: float) -> FloatArray:
        turn = self.cycle % (LOAD_BEATS + DONE_BEATS)
        if turn >= LOAD_BEATS:
            # Loaded: the room strobes through the rainbow
            done = turn - LOAD_BEATS
            flash = 0.55 + 0.45 * (np.floor(self.clock * 12) % 2)
            index = (self.path * 2 + self.clock * 2) % 1
            lit = self.color(index) * flash
            return mix_white(lit, 0.6 * max(0.0, 1 - done * 2))
        progress = turn / LOAD_BEATS
        filled = self.path <= progress
        stripes = 0.65 + 0.35 * np.sin(
            (self._index - self.clock * STRIPE_SPEED) * np.pi / STRIPE_WIDTH * 2
        )
        head = bump(self.path - progress, 0.018)
        level = 0.04 + filled * stripes * (0.7 + 0.2 * self.energy) + self._ends * 0.25
        lit = self.color(self.path * 0.8 + 0.1) * level[:, None]
        return mix_white(lit, 0.8 * head + 0.25 * self.kick * filled)
