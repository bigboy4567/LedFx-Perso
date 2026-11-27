import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.audio import AudioAnalysisSource
from ledfx.effects.utils.corsair import HIGHS, LOWS, ROOM_HEIGHT
from ledfx.effects.utils.custom import FloatArray
from ledfx.effects.utils.room import TAU, RoomEffect, bump, mix_white
from ledfx.effects.utils.structure import (
    BUILD,
    CALM,
    CUT,
    DROP,
    DROP_TIME,
    PAUSE,
    Structure,
)

# What the room shows when nothing lights it, and how much of the groove a calm passage keeps
FLOOR = 0.04
CALM_SHARE = 0.5
# The lit part of the room, rising from the desk to the wall, has this soft an edge, and a
# bright front this wide on it
EDGE = 0.12
FRONT = 0.05
# The strobe starts at this share of the build-up, then speeds up from the first rate to the
# second (flashes a second), its light share of a flash falling from the first to the second
STROBE_FROM = 0.6
STROBE_RATE = (3.0, 24.0)
STROBE_ON = (0.5, 0.25)
# A drop's shock leaves the PC at this many desk widths a second, as a ring this wide,
# leaving a glow behind it that fades this fast; the flash fades this fast
SHOCK_SPEED = 2.2
SHOCK_WIDTH = 0.14
SHOCK_TRAIL = 3.5
FLASH_FADE = 8.0
# The wave that runs through the room in the groove makes this many turns a second
WAVE_SPEED = 0.6


class RoomBuildDrop(RoomEffect):
    """A build-up, a gap, a drop. When the bass drops out and the music starts to rise the
    room lights from the desk up to the wall, brighter and warmer along the gradient as it
    climbs, and strobing faster and faster through the end of it; in the gap of silence just
    before the drop everything cuts to black; and when the bass slams back the whole room
    whites out and a shock leaves the PC for the desk and the wall above it, then settles
    into the groove. The groove, the breakdown and the quiet passages show softly in
    between. Played by the Autopilot it follows what that hears."""

    NAME = "Room Build Drop"

    class Config(RoomEffect.Config):
        build_seconds: CoercedFloat = Field(
            8.0,
            description="Seconds of breakdown and build-up for the room to be lit all the way up",
            ge=2.0,
            le=30.0,
        )
        sensitivity: CoercedFloat = Field(
            0.5,
            description="How readily a build-up and a drop are heard (higher hears them on "
            "softer music, and more often)",
            ge=0.0,
            le=1.0,
        )
        strobe: bool = Field(
            True, description="Strobe through the last of the build-up"
        )

    config = TypedConfig(Config)

    @override
    def begin(self) -> None:
        # Whether something else (the Autopilot) listens for the structure of the song; it
        # keeps doing so when the places of the LEDs are worked out again
        self._borrowed = getattr(self, "_borrowed", False)
        if not self._borrowed:
            self.structure = Structure(
                self.config.sensitivity, self.config.build_seconds
            )
        # How high up the room each LED is, 0 on the desk to 1 on the wall
        self._up: FloatArray = np.clip(self.y / ROOM_HEIGHT, 0.0, 1.0)
        # How far each LED is from where the drop's shock leaves
        self._distance: FloatArray = self.distance_to(*self.hub)
        self._strobe = 0.0
        self._bass_now = 0.0
        self._rest_now = 0.0

    def borrow(self, structure: Structure) -> None:
        """Follow the structure of the song that something else listens for."""
        self.structure = structure
        self._borrowed = True

    @override
    def config_updated(self, config: Config) -> None:
        structure = getattr(self, "structure", None)
        if structure is not None and not self._borrowed:
            structure.set(config.sensitivity, config.build_seconds)

    @override
    def audio_data_updated(self, data: AudioAnalysisSource) -> None:
        super().audio_data_updated(data)
        self._bass_now = float(data.lows_power())
        self._rest_now = (float(data.mids_power()) + float(data.high_power())) / 2

    def _groove_level(self) -> FloatArray:
        """The room following the music, each LED by its own band, the bass kicking."""
        level = np.clip(
            FLOOR
            + 0.55 * self.levels[self.zone]
            + 0.4 * self.kick * (self.zone == LOWS),
            0,
            1,
        )
        return level * (CALM_SHARE if self.structure.state == CALM else 1.0)

    def _build_level(self, tension: float, dt: float) -> tuple[FloatArray, FloatArray]:
        """How bright each LED is, and how much of it white, as the light climbs the room."""
        up = self._up
        reach = tension * (1.0 + EDGE)
        lit = np.clip((reach - up) / EDGE, 0.0, 1.0)
        front = bump(up - reach, FRONT) * (tension > 0.02)
        level = lit * (0.25 + 0.5 * tension) + 0.8 * front
        if self.config.strobe and tension > STROBE_FROM:
            rise = (tension - STROBE_FROM) / (1 - STROBE_FROM)
            self._strobe += dt * (
                STROBE_RATE[0] + (STROBE_RATE[1] - STROBE_RATE[0]) * rise
            )
            light = STROBE_ON[0] + (STROBE_ON[1] - STROBE_ON[0]) * rise
            level = level * np.where(self._strobe % 1 < light, 1.0, 0.25)
        # The treble glitters over what is lit
        chance = (0.01 + 0.2 * tension) * self.pulse[HIGHS]
        glitter = self._rng.random(self.size) < chance
        level = np.where(glitter & (lit > 0), 1.0, level)
        white = np.clip((tension - 0.75) * 4, 0, 1) * 0.45 * lit
        return np.clip(level, 0, 1), white

    def _drop_level(self, since: float) -> tuple[FloatArray, FloatArray]:
        """How bright each LED is, and how much of it white, as the shock goes out."""
        distance = self._distance
        radius = since * SHOCK_SPEED * self.pace
        ring = np.exp(-(((distance - radius) / SHOCK_WIDTH) ** 2))
        inside = np.where(
            distance <= radius, np.exp(-(radius - distance) * SHOCK_TRAIL), 0.0
        )
        settle = min(since / DROP_TIME, 1.0)
        level = np.maximum(ring, 0.7 * inside * (1 - settle))
        level = np.maximum(level, self._groove_level() * settle)
        flash = float(np.exp(-since * FLASH_FADE))
        return np.maximum(level, flash), np.maximum(flash, 0.5 * ring**2)

    @override
    def draw(self, dt: float) -> FloatArray:
        real = self.step()
        structure = self.structure
        if not self._borrowed:
            structure.update(real, self._bass_now, self._rest_now, self.loudness)
        state = structure.state
        white = np.zeros(self.size)
        if state == CUT:
            return np.zeros((self.size, 3))
        if state in (PAUSE, BUILD):
            level, white = self._build_level(structure.tension, dt)
            index = 0.08 + 0.55 * structure.tension + 0.37 * self._up
        elif state == DROP:
            level, white = self._drop_level(structure.since)
            index = 0.1 + 0.8 * np.clip(self._distance, 0, 1)
        else:
            # A soft wave runs through the room over the music, and the gradient drifts
            # along it, back and forth rather than round
            wave = 0.8 + 0.2 * np.sin(TAU * (self.path * 3 - self.clock * WAVE_SPEED))
            level = self._groove_level() * wave
            index = np.abs((self.path * 0.8 + self.clock * 0.1) % 2 - 1)
        colors = self.color(index) * level[:, None]
        return mix_white(colors, white)
