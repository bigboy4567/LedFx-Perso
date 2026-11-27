import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.sections import HitConfig, MovingCutConfig, SectionsEffect


class RoomSwatches(SectionsEffect):
    """The room is a set of color swatches, each section a color of the gradient with a dark
    line between neighbours so that every edge shows: on each hit some of the swatches go
    dark for an instant and come back in a new color, dead sharp."""

    NAME = "Room Swatches"

    class Config(MovingCutConfig, HitConfig):
        gap: CoercedFloat = Field(
            0.12,
            description="The dark line between neighbouring swatches, as a share of a swatch",
            ge=0.0,
            le=0.5,
        )
        swap: CoercedFloat = Field(
            0.5,
            description="The share of the swatches that change color on each hit",
            ge=0.1,
            le=1.0,
        )
        blink: CoercedFloat = Field(
            0.06,
            description="Seconds a swatch stays dark before it comes back in its new color",
            ge=0.0,
            le=0.3,
        )

    config = TypedConfig(Config)

    @override
    def setup(self) -> None:
        self._made_for = 0

    @override
    def draw(self, dt: float) -> FloatArray:
        config = self.config
        self.cut()
        heard = self.listen(dt)
        count = self._count
        if self._made_for != count:
            # Each swatch: the color it shows, the one it will show, and how long it is dark
            self._made_for = count
            self._shown = self.color((np.arange(count) + 0.5) / count)
            self._next = self._shown.copy()
            self._blank = np.zeros(count)
            self._pending = np.zeros(count, dtype=bool)
        if heard.loud and self.main_hit(heard):
            chosen = self._rng.random(count) < config.swap
            if not chosen.any():
                chosen[int(self._rng.integers(count))] = True
            self._next[chosen] = self.color(self._rng.random(int(chosen.sum())))
            self._blank[chosen] = config.blink
            self._pending |= chosen
        self._blank = np.maximum(self._blank - dt, 0.0)
        arrived = self._pending & (self._blank <= 0)
        self._shown[arrived] = self._next[arrived]
        self._pending &= ~arrived
        # A dark line along each edge between swatches (not at the room's own edges, and not
        # between whole devices, which are cut apart already)
        if self._layout == "Devices" or self._edges.size == 0:
            apart = np.ones(self.size, dtype=bool)
        else:
            near = np.abs(self._place[:, None] - self._edges[None, :]).min(axis=1)
            apart = near >= config.gap / (2 * count)
        lit = (self._blank <= 0)[self._section] & apart
        return self._shown[self._section] * (lit * (0.7 + 0.3 * self.kick))[:, None]
