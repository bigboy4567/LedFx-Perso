import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import TAU, RoomEffect, bump

# The room glows faintly with a warm color, a little more with the music
AMBIENT = 0.14
AMBIENT_MUSIC = 0.1
# A flame is this wide and this tall (desk widths), sways this far from its place (once in this
# many beats), flickers this much (this many times a second, a little differently for each) and
# rises this far with each kick
WIDTH = 0.05
HEIGHT = 0.08
SWAY = 0.05
SWAY_BEATS = 6.0
FLICKER = 0.28
FLICKER_RATE = (1.3, 2.7)
LIFT = 0.04
# The flames use the first stretch of the gradient: the warm one
WARM = (0.0, 0.3)


class RoomBallad(RoomEffect):
    """For the slow songs: the room is lit by flames, like lighters held up at a concert,
    spread over the whole of it from the keyboard to the wall. They sway together in time with
    the music, slowly, flicker like real flames, lift a little at every kick and burn brighter
    the louder the music; the room itself glows faintly in a warm color."""

    NAME = "Room Ballad"

    class Config(RoomEffect.Config):
        lights: CoercedInt = Field(
            16, description="How many flames there are", ge=4, le=40
        )

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        count = int(self.config.lights)
        left, right = float(self.x.min()), float(self.x.max())
        bottom, top = float(self.y.min()), float(self.y.max())
        # Spread out over the room: across by the golden ratio, up in turn, a little at random
        across = (np.arange(count) * 0.618034 + 0.2) % 1.0
        up = (np.arange(count) + 0.5) / count
        jitter = self._rng.uniform(-0.04, 0.04, (2, count))
        self._home = np.stack(
            [
                left + (right - left) * across + jitter[0],
                bottom + (top - bottom) * up + jitter[1],
            ]
        )
        self._sway: FloatArray = self._rng.random(count)
        self._flicker: FloatArray = self._rng.random((2, count))
        self._rate = self._rng.uniform(*FLICKER_RATE, (2, count))
        self._warm = self.color(
            WARM[0] + (WARM[1] - WARM[0]) * (np.arange(count) % 5) / 4
        )

    @override
    def draw(self, dt: float) -> FloatArray:
        swaying = np.sin(TAU * (self.cycle / SWAY_BEATS + self._sway))
        flame_x = self._home[0] + SWAY * swaying
        flame_y = self._home[1] + LIFT * self.kick
        # Two flickers at different rates make each flame's own
        flicker = 1 - FLICKER * (
            0.5
            + 0.25 * np.sin(TAU * (self.clock * self._rate[0] + self._flicker[0]))
            + 0.25 * np.sin(TAU * (self.clock * self._rate[1] + self._flicker[1]))
        )
        burn = flicker * (0.5 + 0.5 * float(self.mood.mean()))
        frame = self.hue(WARM[0])[None, :] * (AMBIENT + AMBIENT_MUSIC * self.energy)
        frame = np.broadcast_to(frame, (self.size, 3)).copy()
        for index in range(len(flame_x)):
            reach = np.hypot(
                (self.x - flame_x[index]) / WIDTH, (self.y - flame_y[index]) / HEIGHT
            )
            light = bump(reach, 1.0) * burn[index]
            frame = np.maximum(frame, self._warm[index] * light[:, None])
        return frame
