import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.corsair import HIGHS, LOWS, MIDS
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import RoomEffect, mix_white

# Each band has a layer of tiles of its own size (in desk widths), the bass the biggest; the
# share of its tiles a layer paints (the bass paints the whole room, the treble a few
# specks); the share of its tiles that change color on a hit of the band
SIZES = (0.4, 0.17, 0.06)
COVER = (1.0, 0.55, 0.25)
CHANGE = (1.0, 0.4, 0.3)
# How fast a tile's flash fades, by band
FLASH_FADE = (4.0, 7.0, 12.0)
# Tiles are a little less tall than wide
SQUASH = 0.8
ORDER = (LOWS, MIDS, HIGHS)


class RoomMosaic(RoomEffect):
    """A mosaic of tiles in three sizes laid over one another, one layer for each band: the
    bass changes the colors of the huge tiles all at once, the mids those of some of the
    medium ones, the treble those of a few small ones, each change in a flash."""

    NAME = "Room Mosaic"

    class Config(RoomEffect.Config):
        spread: CoercedFloat = Field(
            1.0,
            description="How far the color of a tile is from its neighbours'",
            ge=0.2,
            le=2.0,
        )

    config = TypedConfig(Config)

    def begin(self) -> None:
        self._tile: list[np.ndarray] = []
        self._hue: list[FloatArray] = []
        self._painted: list[np.ndarray] = []
        self._flash: list[FloatArray] = []
        for size in SIZES:
            columns = int(1 / size) + 2
            cell = np.floor(self.x / size) + columns * np.floor(
                self.y / (size * SQUASH)
            )
            _, tile = np.unique(cell, return_inverse=True)
            tile = tile.reshape(-1)
            count = int(tile.max()) + 1
            self._tile.append(tile)
            self._hue.append(self._rng.random(count))
            self._painted.append(self._rng.random(count) < COVER[len(self._tile) - 1])
            self._flash.append(np.zeros(count))

    @override
    def draw(self, dt: float) -> FloatArray:
        pixels = np.zeros((self.size, 3))
        white = np.zeros(self.size)
        for layer, band in enumerate(ORDER):
            hue, flash = self._hue[layer], self._flash[layer]
            if self.hits[band]:
                changing = self._rng.random(hue.size) < CHANGE[layer]
                hue[changing] = self._rng.random(int(changing.sum()))
                flash[changing] = 1.0
            flash *= float(np.exp(-dt * FLASH_FADE[layer]))
            tile = self._tile[layer]
            painted = self._painted[layer][tile]
            level = 0.3 + 0.55 * self.mood[band] + 0.3 * flash[tile]
            colors = self.color((hue[tile] * self.config.spread + 0.07 * layer) % 1)
            # Each layer paints over the ones under it
            pixels = np.where(painted[:, None], colors * level[:, None], pixels)
            white = np.where(painted, flash[tile], white)
        return mix_white(pixels, 0.6 * white)
