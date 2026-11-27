import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, bump, mix_white

# Three racers, one for each band: the bass, the mids and the highs. Each runs the length of the
# room, from the keyboard to the end of the wall, this fast (the length of the room a second)
# at the least, the band's level adding to it, and a hit of the band giving it a kick
BASE_SPEED = 0.1
LEVEL_SPEED = 0.32
HIT_SPEED = 0.4
# The racers' heads are this wide, and the track glows this much between them
HEAD = 0.015
TRACK = 0.05
# The winner's color floods the room this brightly when it crosses the line, and fades this fast
FLASH = 0.6
FLASH_FADE = 6.0
# The finishing line, the last stretch of the room, lights for a moment
LINE = 0.06


class RoomRace(RoomEffect):
    """Three racers run the whole length of the room, from the keyboard through the PC to the
    end of the wall, one for each part of the music: the bass, the mids and the highs. The
    louder their part, the faster each goes, and each of its hits gives it a kick. The first to
    cross the line floods the room with its color, and the three start again."""

    NAME = "Room Race"

    class Config(RoomEffect.Config):
        tail: CoercedFloat = Field(
            0.12,
            description="How long the tail of a racer is, as a share of the room",
            ge=0.03,
            le=0.4,
        )

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        self._position: FloatArray = np.zeros(3)
        self.wins = np.zeros(3, dtype=int)
        self._flash = 0.0
        self._winner = 0
        self._line = 0.0

    @override
    def draw(self, dt: float) -> FloatArray:
        move = dt * self.alive
        speed = BASE_SPEED + LEVEL_SPEED * np.clip(self.mood, 0, 1) ** 1.3
        speed = speed + HIT_SPEED * self.pulse
        self._position += speed * move
        if self._position.max() >= 1.0:
            self._winner = int(np.argmax(self._position))
            self.wins[self._winner] += 1
            self._flash = 1.0
            self._line = 1.0
            self._position[:] = 0.0
        self._flash *= float(np.exp(-dt * FLASH_FADE))
        self._line *= float(np.exp(-dt * FLASH_FADE))
        colors = np.stack([self.hue((band + 0.5) / 3) for band in range(3)])
        tail = float(self.config.tail)
        frame = self.color(self.path) * TRACK
        for band in range(3):
            behind = self._position[band] - self.path
            body = np.where(
                (behind >= 0) & (behind < tail), (1 - behind / tail) ** 2, 0.0
            )
            head = bump(self.path - self._position[band], HEAD)
            light = np.maximum(body * 0.8, head)
            frame = np.maximum(
                frame, mix_white(colors[band] * light[:, None], 0.5 * head)
            )
        if self._flash > 0.01:
            flood = colors[self._winner] * (FLASH * self._flash)
            frame = np.maximum(frame, flood)
            frame = np.maximum(
                frame,
                colors[self._winner] * (self._line * (self.path > 1 - LINE))[:, None],
            )
        return frame
