import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white


class RoomMarquee(RoomEffect):
    """A theater marquee: rows of bulbs chase along every device, a spacing a beat, the
    devices taking turns to run one way and the other, the whole sign reversing every bar
    and flashing white on the downbeat."""

    NAME = "Room Marquee"

    class Config(RoomEffect.Config):
        spacing: CoercedInt = Field(
            4, description="LEDs from one bulb to the next", ge=2, le=12
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        starts = np.array([first for first, _ in self.runs])
        # Where each LED is in its own device, counted in LEDs
        self._cell = (np.arange(self.size) - starts[self.stage]).astype(float)
        self._count = max(int(self.stage.max()) + 1, 1)
        self._flash = 0.0

    @override
    def draw(self, dt: float) -> FloatArray:
        bar = self.beat_number // 4
        way = 1.0 if bar % 2 == 0 else -1.0
        # Neighbouring devices run in opposite ways
        direction = np.where(self.stage % 2 == 0, way, -way)
        cell = (self._cell / self.config.spacing - self.cycle * direction) % 1
        bulb = bump(cell - 0.25, 0.2)
        if self.on_beat and self.beat_number % 4 == 0:
            self._flash = 1.0
        self._flash *= float(np.exp(-dt * 6))
        index = (self.stage / self._count + bar * 0.15 + 0.2 * cell) % 1
        level = 0.04 + 0.1 * self.mood[self.band] + bulb * (0.7 + 0.3 * self.kick)
        return mix_white(self.color(index) * level[:, None], 0.8 * self._flash * bulb)
