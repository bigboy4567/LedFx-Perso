import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedInt
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import TAU, RoomEffect, bump, mix_white

# The orbits go from this far from the middle of the PC to that far, in desk widths: the inner
# ones round the PC and the wall above it, the outer ones out over the whole desk
INNER = 0.14
OUTER = 0.68
# A planet turns round at this many turns a second at the middle of the PC, slower the farther out
TURNS = 0.32
# A planet is this wide, grown by its band's hits; a moon is this wide and turns this many times
# faster than its planet, at this distance from it
PLANET = 0.09
FLARE = 0.9
MOON = 0.025
MOON_TURNS = 6.0
MOON_DISTANCE = 0.075
# The orbits glow faintly, and the sun this wide, brighter with the music
RING = 0.16
RING_WIDTH = 0.012
SUN = 0.1


class RoomSolarSystem(RoomEffect):
    """The PC is a sun, and planets go round it over the whole room, each with a moon: the
    inner ones round the PC and the wall, the outer ones across the desk to the keyboard. Each
    planet answers a band of the music (the bass, the mids, the highs in turn) and flares at
    each hit of it; the sun swells with the loudness and with every kick, and the orbits glow
    faintly."""

    NAME = "Room Solar System"

    class Config(RoomEffect.Config):
        planets: CoercedInt = Field(
            4, description="How many planets go round the PC", ge=2, le=6
        )

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        count = int(self.config.planets)
        self._radius = np.linspace(INNER, OUTER, count)
        self._turn: FloatArray = self._rng.random(count) * TAU
        self._moon: FloatArray = self._rng.random(count) * TAU
        # The outer planets are slower; every other one goes round the other way
        self._rate = (
            TAU * TURNS / (1 + 3 * self._radius) * np.where(np.arange(count) % 2, -1, 1)
        )
        self._band = np.arange(count) % 3
        self._colors = np.stack(
            [self.hue((index + 0.5) / count) for index in range(count)]
        )
        self._from_sun: FloatArray = np.hypot(
            self.x - self.hub[0], self.y - self.hub[1]
        )

    @override
    def draw(self, dt: float) -> FloatArray:
        move = dt * self.alive
        self._turn += self._rate * move
        self._moon += self._rate * MOON_TURNS * move
        frame = np.zeros((self.size, 3))
        sun = bump(self._from_sun, SUN) * np.clip(
            0.6 + 0.4 * self.energy + 0.5 * self.kick, 0, 1
        )
        frame += mix_white(self.hue(0.08)[None, :] * sun[:, None], 0.35 * sun)
        for index, radius in enumerate(self._radius):
            color = self._colors[index]
            ring = bump(self._from_sun - radius, RING_WIDTH) * RING
            flare = 1 + FLARE * float(self.pulse[self._band[index]])
            px = self.hub[0] + radius * np.cos(self._turn[index])
            py = self.hub[1] + radius * np.sin(self._turn[index])
            planet = bump(np.hypot(self.x - px, self.y - py), PLANET * flare)
            mx = px + MOON_DISTANCE * np.cos(self._moon[index])
            my = py + MOON_DISTANCE * np.sin(self._moon[index])
            moon = bump(np.hypot(self.x - mx, self.y - my), MOON) * 0.8
            light = np.maximum(ring, np.maximum(planet, moon))
            frame = np.maximum(frame, mix_white(color * light[:, None], 0.4 * planet))
        return frame
