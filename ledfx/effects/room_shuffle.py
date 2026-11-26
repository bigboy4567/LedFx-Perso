import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, mix_white

# How many pairs of LEDs a hit of the treble swaps, and how fast the flash of a change fades
SWAPS = 8
FLASH_FADE = 6.0


class RoomShuffle(RoomEffect):
    """Each device shows a stretch of a flowing rainbow and the music shuffles them, a
    different way for each band: a hit of the bass swaps two whole devices, a hit of the mids
    rolls the colors round inside one device, and a hit of the treble swaps pairs of single
    LEDs; every few bars the room is put back in order, the changes flashing white."""

    NAME = "Room Shuffle"

    class Config(RoomEffect.Config):
        bars: CoercedInt = Field(
            2,
            description="Bars of music before the room is put back in order",
            ge=1,
            le=8,
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._count = len(self.runs)
        self._reset()
        self._bar = 0

    def _reset(self) -> None:
        self._device = np.arange(self._count)
        self._roll = np.zeros(self._count, dtype=int)
        self._led = np.arange(self.size)
        self._flash: FloatArray = np.ones(self.size)

    def _source(self) -> np.ndarray:
        """Which LED's color each LED shows."""
        source = np.empty(self.size, dtype=int)
        for target, (first, end) in enumerate(self.runs):
            from_first, from_end = self.runs[int(self._device[target])]
            # The device it shows, spread over its own length, then rolled round
            places = np.round(
                np.linspace(0, 1, end - first) * (from_end - from_first - 1)
            )
            source[first:end] = from_first + (
                places.astype(int) + self._roll[target]
            ) % (from_end - from_first)
        return source[self._led]

    @override
    def draw(self, dt: float) -> FloatArray:
        rng = self._rng
        bar = self.beat_number // 4 // self.config.bars
        if bar != self._bar:
            self._bar = bar
            self._reset()
        if self.hits[LOWS] and self._count > 1:
            a, b = rng.choice(self._count, 2, replace=False)
            self._device[[a, b]] = self._device[[b, a]]
            for device in (a, b):
                self._flash[slice(*self.runs[int(device)])] = 1.0
        if self.hits[MIDS]:
            device = int(rng.integers(self._count))
            first, end = self.runs[device]
            self._roll[device] += int(
                rng.integers(1, max((end - first) // 3, 2))
            ) * int(rng.choice((-1, 1)))
            self._flash[first:end] = 1.0
        if self.hits[HIGHS]:
            for _ in range(SWAPS):
                first, end = self.runs[int(rng.integers(self._count))]
                i, j = rng.integers(first, end, 2)
                self._led[[i, j]] = self._led[[j, i]]
                self._flash[[i, j]] = 1.0
        self._flash *= float(np.exp(-dt * FLASH_FADE))
        stripes = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(self.local * 14 - self.clock * 2.0))
        index = (
            self.stage / max(self._count, 1) + 0.3 * self.local + self.clock * 0.04
        ) % 1
        picture = self.color(index) * (stripes * (0.6 + 0.4 * self.energy))[:, None]
        return mix_white(picture[self._source()], 0.7 * self._flash)
