import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects.audio import AudioAnalysisSource
from ledfx.effects.utils.corsair import (
    HIGHS,
    LOWS,
    MIDS,
    room_layout,
)
from ledfx.effects.utils.custom import FloatArray, PeakTracker
from ledfx.effects.utils.room import RoomEffect

# What the room is doing: following the groove, holding its breath through a breakdown
# with no bass, or exploding on the drop that ends it
GROOVE, BREAK, DROP = range(3)

# The bass is gone when it falls under this share of its recent peak...
BREAK_LEVEL = 0.25
# ...for this long, after at least this long of groove (so the peak is known)
BREAK_AFTER = 0.8
MIN_GROOVE = 4.0
# The rest of the music has to carry on, at least this share of its own peak; under the
# lower one it has stopped, and a breakdown that was waiting gives up
MUSIC_LEVEL = 0.2
SILENCE_LEVEL = 0.1
# The drop is the bass coming back this strongly, after at least this much breakdown;
# a breakdown that outlasts the build by this factor gives up
KICK_LEVEL = 0.7
MIN_BREAK = 1.0
PATIENCE = 1.5
# The recent peaks fade this fast, and the levels are smoothed over this long
PEAK_FADE = 0.1
SMOOTHING = 0.2
# A drop lasts this long, its shock leaving the PC at this many desk widths a second,
# as a ring this wide, leaving a glow behind it that fades this fast
DROP_TIME = 2.0
SHOCK_SPEED = 2.0
SHOCK_WIDTH = 0.12
SHOCK_TRAIL = 4.0
FLASH_FADE = 7.0
# What a device shows when nothing lights it, and how fast a kick fades
FLOOR = 0.04
KICK_FADE = 9.0
# The strobe starts at this share of the build, then speeds up
STROBE_FROM = 0.75
WHITE = np.array((255.0, 255.0, 255.0))


class RoomDrop(RoomEffect):
    """The room follows the music; when the bass drops out the keyboard glitters, the RAM
    beats faster and faster, and the wall closes in from both ends. When the bass comes
    back the whole room whites out and a shock leaves the PC for the keyboard and the wall."""

    NAME = "Room Drop"

    class Config(RoomEffect.Config):
        build_seconds: CoercedFloat = Field(
            8.0,
            description="Seconds of breakdown for the wall to close in all the way",
            ge=2.0,
            le=30.0,
        )

    config = TypedConfig(Config)

    def on_activate(self, pixel_count: int) -> None:
        room = room_layout(pixel_count)
        self._room = room
        self._color: FloatArray = np.clip(room.x, 0, 0.999)
        # How far each wall LED is from the nearest end of the wall
        self._edge: FloatArray = np.minimum(room.across, 1 - room.across)
        # The shock leaves from the middle of the PC, the wall right above it; with no PC
        # (any other strip) from the middle of the room
        pc = ~room.wall & (room.rig.band != HIGHS)
        source_x = float(room.x[pc].mean()) if pc.any() else 0.5
        source_height = float(room.height[pc].mean()) if pc.any() else 0.5
        self._distance: FloatArray = room.distance_from(source_x, source_height)
        self.state = GROOVE
        self._bass_now = 0.0
        self._rest_now = 0.0
        self._bass_peak = PeakTracker(1, fade=PEAK_FADE)
        self._rest_peak = PeakTracker(1, fade=PEAK_FADE)
        # The bass and the rest of the music against their own recent peaks, smoothed
        self._bass = 0.0
        self._rest = 0.0
        self._quiet = 0.0
        self._groove = 0.0
        self._clock = 0.0
        self._kick = 0.0
        self._pulse = 0.0
        self._strobe = 0.0

    @override
    def audio_data_updated(self, data: AudioAnalysisSource) -> None:
        super().audio_data_updated(data)
        self._bass_now = float(data.lows_power())
        self._rest_now = (float(data.mids_power()) + float(data.high_power())) / 2

    def _enter(self, state: int) -> None:
        self.state = state
        self._clock = 0.0
        self._groove = 0.0
        self._strobe = 0.0

    def _listen(self, dt: float) -> float:
        """Follow the bass and the rest of the music; the bass against its peak, unsmoothed."""
        bass = float(self._bass_peak.update(np.array([self._bass_now]), dt)[0])
        rest = float(self._rest_peak.update(np.array([self._rest_now]), dt)[0])
        follow = min(1.0, dt / SMOOTHING)
        self._bass += (bass - self._bass) * follow
        self._rest += (rest - self._rest) * follow
        self._quiet = self._quiet + dt if self._bass < BREAK_LEVEL else 0.0
        return bass

    def _advance(self, dt: float, bass: float) -> None:
        if self.state == GROOVE:
            if self._bass >= BREAK_LEVEL:
                self._groove += dt
            if (
                self._quiet >= BREAK_AFTER
                and self._groove >= MIN_GROOVE
                and self._rest >= MUSIC_LEVEL
            ):
                self._enter(BREAK)
        elif self.state == BREAK:
            self._clock += dt
            if bass > KICK_LEVEL:
                # The bass is back: a drop if the breakdown was long enough, else just a gap
                self._enter(DROP if self._clock >= MIN_BREAK else GROOVE)
            elif (
                self._clock > self.config.build_seconds * PATIENCE
                or self._rest < SILENCE_LEVEL
            ):
                self._enter(GROOVE)
        else:
            self._clock += dt
            if self._clock >= DROP_TIME:
                self._enter(GROOVE)

    def _groove_level(self) -> FloatArray:
        band = self._room.rig.band
        return np.clip(
            FLOOR + 0.55 * self.levels[band] + 0.45 * self._kick * (band == LOWS), 0, 1
        )

    def _breakdown_level(self, tension: float, dt: float) -> FloatArray:
        room = self._room
        band = room.rig.band
        wall = room.wall
        # The RAM beats faster as the tension builds
        self._pulse += dt * (0.6 + 4.0 * tension)
        pulse = 0.5 + 0.5 * np.sin(2 * np.pi * self._pulse)
        level = np.full(band.size, FLOOR)
        # The PC's bass devices swell slowly, the keyboard and pad glitter, the RAM beats
        level = np.where((band == LOWS) & ~wall, FLOOR + 0.5 * tension**2, level)
        level = np.where(
            (band == MIDS) & ~wall, 0.1 + 0.8 * pulse * (0.3 + 0.7 * tension), level
        )
        chance = 0.03 + 0.4 * tension * (0.3 + self.levels[HIGHS])
        glitter = self._rng.random(band.size) < chance
        level = np.where((band == HIGHS) & ~wall & glitter, 0.9, level)
        # The wall closes in from both ends, a bright front leading the lit part
        reach = 0.5 * tension
        front = np.exp(-(((self._edge - reach) / 0.03) ** 2))
        closed = np.clip((reach - self._edge) / 0.02, 0, 1) * (0.3 + 0.4 * tension)
        level = np.where(wall, np.maximum(closed, 0.95 * front), level)
        if tension > STROBE_FROM:
            speed = 6 + 24 * (tension - STROBE_FROM) / (1 - STROBE_FROM)
            self._strobe += dt * speed
            level = level * np.where(self._strobe % 1 < 0.5, 1.0, 0.3)
        return level

    def _drop_level(self) -> tuple[FloatArray, FloatArray]:
        """How bright each LED is, and how much of it is white, as the shock goes out."""
        t = self._clock
        distance = self._distance
        radius = t * SHOCK_SPEED * self.pace
        ring = np.exp(-(((distance - radius) / SHOCK_WIDTH) ** 2))
        inside = np.where(
            distance <= radius, np.exp(-(radius - distance) * SHOCK_TRAIL), 0.0
        )
        settle = min(t / DROP_TIME, 1.0)
        level = np.maximum(ring, 0.7 * inside * (1 - settle))
        level = np.maximum(level, self._groove_level() * settle)
        flash = float(np.exp(-t * FLASH_FADE))
        return np.maximum(level, flash), np.maximum(flash, 0.5 * ring**2)

    @override
    def render(self) -> None:
        self.sync_layout()
        dt = self.step()
        bass = self._listen(dt)
        self._kick *= float(np.exp(-dt * KICK_FADE))
        beat = self.beat()
        self.hear(dt, beat)
        if beat:
            self._kick = 1.0
        self._advance(dt, bass)
        white = np.zeros(self._color.size)
        if self.state == BREAK:
            tension = min(1.0, self._clock / self.config.build_seconds)
            level = self._breakdown_level(tension, dt * self.pace)
        elif self.state == DROP:
            level, white = self._drop_level()
        else:
            level = self._groove_level()
        colors = self.get_gradient_color_vectorized1d(self._color) * level[:, None]
        self.pixels = (
            np.clip(colors + (WHITE - colors) * white[:, None], 0, 255) * self.glow()
        )
