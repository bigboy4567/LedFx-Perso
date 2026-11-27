"""Shared pieces of the Room effects, which light the whole room at once.

The room is a cloud of LEDs with a place each: x across the desk (0 at the keyboard's left
edge to 1 on the far side of the PC) and y up the room, both in desk widths, the wall
running along the top above the PC. An effect describes what happens in that plane, and the
LEDs of the keyboard, the fans, the RAM, the wall... simply sit at their own spots in it.
"""

import copy
from typing import ClassVar

import numpy as np
from pydantic import Field
from typing_extensions import override

from ledfx.configuration.fields import CoercedFloat
from ledfx.configuration.plugin import TypedConfig
from ledfx.effects import Effect
from ledfx.effects.gradient import GradientEffect
from ledfx.effects.utils.corsair import (
    HIGHS,
    LOWS,
    MIDS,
    ROOM_HEIGHT,
    CorsairEffect,
    layout_version,
    room_layout,
)
from ledfx.effects.utils.custom import FloatArray

# The Room effects list themselves under their own menu in the effect picker
ROOM_CATEGORY = "Room"
TAU = 2 * np.pi
WHITE = np.array((255.0, 255.0, 255.0))
# How fast the smoothed levels rise and fall, and how fast a kick or a hit fades
RISE = 25.0
FALL = 4.0
KICK_FADE = 6.0
# A band has been hit when its level jumps this far over its own recent average, to at least
# this level, and not again within this many seconds; the average follows at this rate. A
# band's pulse then fades at its own pace: the bass lingers, the treble blinks.
BAND_JUMP = 0.22
BAND_FLOOR = 0.3
BAND_COOLDOWN = 0.09
BAND_AVERAGE = 6.0
BAND_FADE = np.array((5.0, 8.0, 14.0))
# How close to its own beat (as a share of a beat) the clock snaps onto a beat it hears
SNAP = 0.2
# The clock locked to the beat runs at the pace of the beats actually heard, as if counting
# them: the gap between two (taken when it is within these seconds, and followed at this
# rate). The tempo the song tracker estimates only stands in until two beats have been
# heard, since it often reads twice or half the rate of the kicks.
BEAT_GAP = (0.2, 1.6)
GAP_FOLLOW = 0.3
HIT_FADE = 8.0
# The music is playing once it is this loud (or any of its bands is this high); the room is
# fully lit from the second level up. When it stops the room fades down, over a second or so,
# to a faint glow, as the Corsair effects do, and the clock locked to the beat stands still.
HEARD_FROM = 0.02
HEARD_FULL = 0.12
QUIET_GLOW = 0.05
QUIET_FALL = 2.5


def smoothstep(low: float, high: float, value: FloatArray) -> FloatArray:
    """0 below low, 1 above high, a smooth ramp between."""
    ramp = np.clip((value - low) / (high - low), 0.0, 1.0)
    return ramp * ramp * (3 - 2 * ramp)


def bump(distance: FloatArray, width: float) -> FloatArray:
    """A soft glow, 1 at the middle and fading over about the given width."""
    return np.exp(-((distance / width) ** 2))


def mix_white(colors: FloatArray, white: FloatArray | float) -> FloatArray:
    """Colors pushed toward white by the given amount (0 to 1, one per color or one for all)."""
    amount = np.asarray(white, dtype=float)
    if amount.ndim:
        amount = amount[:, None]
    return colors + (WHITE - colors) * amount


@Effect.no_registration
class RoomEffect(CorsairEffect, GradientEffect):
    """What every Room effect shares.

    Chosen on any virtual of the room, a Room effect runs on all of it (see ledfx.room). An
    effect names its pieces in begin() and draws a frame in draw(): the pixels it returns
    are clipped for it. It finds the room's geometry (x, y, wall, across, path, hub and the
    runs of LEDs of each device), the music (mood, energy, kick, snap and the on_beat and
    on_hit of this frame), its own time (clock) and a clock locked to the beat (cycle) ready.
    Without music (alive fades to 0) the room settles to a faint glow and the beat clock
    stands still, whatever the effect draws.

    Each frequency band, LOWS, MIDS and HIGHS (the bass, the middle and the treble), has its
    own hits (hits, true on the frame a band is struck) and pulse (1 on a hit, fading), so an
    effect can do one thing for the bass, another for the mids and another for the treble.
    zone says which band each LED belongs to: the one its device answers to (the fans, the
    pump and the wall the bass, the RAM the mids, the keyboard and the pad the treble), or on
    any other strip its first third (treble), its middle third (mids) and its last (bass);
    zone_local is how far through its device, or its third, each LED is.
    """

    CATEGORY = ROOM_CATEGORY
    ROOM: ClassVar[bool] = True

    class Config(GradientEffect.Config):
        speed: CoercedFloat = Field(
            1.0,
            description="How fast the effect runs (1 is its own pace, 2 twice as fast, 0.5 half as fast)",
            ge=0.2,
            le=4.0,
        )

    config = TypedConfig(Config)
    # How much music is playing: 1 as soon as there is some, fading to 0 in the quiet (the
    # effects that set themselves up without begin() start from this)
    alive: float = 0.0
    # Effect declares HIDDEN_KEYS = None, so every list override trips bad-override.
    HIDDEN_KEYS: ClassVar[list[str]] = ["gradient_roll"]  # pyrefly: ignore[bad-override]

    def on_activate(self, pixel_count: int) -> None:
        # The places of the LEDs as they are now (see sync_layout)
        self._layout_seen = layout_version()
        room = room_layout(pixel_count)
        self.room = room
        self.size = pixel_count
        # Where each LED is: across the desk, and up the room (both in desk widths)
        self.x: FloatArray = room.x
        self.y: FloatArray = room.height * ROOM_HEIGHT
        self.wall = room.wall
        # How far along the wall (0 to 1) each wall LED is, 0 elsewhere
        self.across: FloatArray = room.across
        self.stage = room.rig.stage
        self.local: FloatArray = room.rig.local
        self.band = room.rig.band
        # How far along the whole chain of LEDs, from the keyboard to the end of the wall,
        # the wall entered by its last LED
        self.path: FloatArray = room.path
        # The middle of the PC, where what the bass makes starts; the middle of the room
        # when there is no PC (any other strip)
        pc = ~room.wall & (room.rig.band != HIGHS)
        self.hub = (
            (float(self.x[pc].mean()), float(self.y[pc].mean()))
            if pc.any()
            else (0.5, float(self.y.mean()))
        )
        self.clock = 0.0
        # The three bands, the loudness, a kick and a hit, smoothed for the eye
        self.mood: FloatArray = np.zeros(3)
        self.energy = 0.0
        self.kick = 0.0
        self.snap = 0.0
        self.on_beat = False
        self.on_hit = False
        self.beats_seen = 0
        self.hits_seen = 0
        self.hits = np.zeros(3, dtype=bool)
        self.pulse = np.zeros(3)
        # How much music is playing: 1 as soon as there is some, fading to 0 in the quiet
        self.alive = 0.0
        self._average = np.zeros(3)
        self._rest = np.zeros(3)
        if np.unique(self.band).size > 1:
            self.zone = self.band
            self.zone_local: FloatArray = self.local
        else:
            thirds = self.path * 3
            self.zone = np.select([thirds < 1, thirds < 2], [HIGHS, MIDS], LOWS)
            self.zone_local = np.where(thirds >= 3, 1.0, thirds % 1)
        # Beats elapsed on a clock locked to the music: it keeps its own time through the
        # quiet and settles back on the beat whenever one is heard
        self.cycle = 0.0
        self._beat_gap: float | None = None
        self._since_beat = 0.0
        # Each device as a run of LEDs, first included and last excluded, in order
        edges = (np.flatnonzero(np.diff(self.stage)) + 1).tolist()
        self.runs: list[tuple[int, int]] = list(
            zip([0, *edges], [*edges, pixel_count], strict=True)
        )
        self._afterglow: FloatArray | None = None
        self.begin()

    def begin(self) -> None:
        """Set up the effect's own state; the room's geometry is ready."""

    # What an effect has learned of the music: the levels, the tempo, the beat clock...
    MUSIC = (
        "levels", "loudness", "heard", "song", "_song_seen", "_band_peaks", "mood",
        "energy", "kick", "snap", "pulse", "alive", "_average", "cycle", "_beat_gap",
        "_since_beat",
    )  # fmt: skip

    def music_state(self) -> dict[str, object]:
        """A copy of what this effect has learned of the music."""
        return {
            name: copy.deepcopy(getattr(self, name))
            for name in self.MUSIC
            if hasattr(self, name)
        }

    def adopt(self, other: "RoomEffect") -> None:
        """Take over what another Room effect has learned of the music, so that this one,
        started in the middle of a song (by the Autopilot), is already on the beat, at the
        song's tempo and against its peaks, instead of learning them again."""
        for name, value in other.music_state().items():
            setattr(self, name, value)

    def sync_layout(self) -> None:
        """Work out the places of the LEDs again if the devices were moved (in the simulator)
        since this effect did: it starts over where it is, on the music it was playing."""
        seen = self.__dict__.get("_layout_seen")
        now = layout_version()
        if seen is None:
            self._layout_seen = now
        elif seen != now:
            music = self.music_state()
            for base in (*type(self).__bases__, type(self)):
                if hasattr(base, "on_activate"):
                    base.on_activate(self, self.pixel_count)
            for name, value in music.items():
                setattr(self, name, value)

    def runs_first(self) -> list[int]:
        """The first LED of each device."""
        return [first for first, _ in self.runs]

    def draw(self, dt: float) -> FloatArray:
        """The frame: one color per LED, (size, 3)."""
        raise NotImplementedError

    @property
    def pace(self) -> float:
        """How fast the effect runs: the speed setting, 1 being its own pace."""
        return float(self.config.speed)

    @override
    def render(self) -> None:
        self.sync_layout()
        passed = self.step()
        # How the music is followed (smoothing, hits) does not depend on the speed ...
        self._follow(passed)
        # ... the effect's own time does: draw() is given the time at the effect's speed,
        # and it stands still without music, so nothing keeps flashing or drifting in the
        # quiet
        dt = passed * self.pace
        self.clock += dt * self.alive
        self.pixels = np.clip(self.draw(dt), 0, 255) * self.glow()

    def hear(self, dt: float, struck: bool = False) -> None:
        """Work out how much music is playing, once a frame (alive); an effect that does
        its own render() calls it, and glow(), instead of letting render() do it.

        Music is playing when it is loud, or a band is high, or a beat or a hit was just
        heard (struck). It counts at once and fades out slowly, so a short gap does not
        black the room out."""
        heard = max(self.loudness, float(self.levels.max()))
        playing = (
            1.0
            if struck
            else float(smoothstep(HEARD_FROM, HEARD_FULL, np.asarray(heard)))
        )
        self.alive = max(playing, self.alive * float(np.exp(-dt * QUIET_FALL)))

    def glow(self) -> float:
        """How much of its picture the room shows: all of it with music, a faint glow of it
        without: no music, no show, whatever the effect is doing."""
        return QUIET_GLOW + (1 - QUIET_GLOW) * self.alive

    def _follow(self, dt: float) -> None:
        up = min(1.0, dt * RISE)
        down = min(1.0, dt * FALL)
        self.mood += (self.levels - self.mood) * np.where(
            self.levels > self.mood, up, down
        )
        self.energy += (self.loudness - self.energy) * (
            up if self.loudness > self.energy else down
        )
        self.kick *= float(np.exp(-dt * KICK_FADE))
        self.snap *= float(np.exp(-dt * HIT_FADE))
        # Each band is hit when it jumps over its own recent average
        jump = self.levels - self._average
        self._average += (self.levels - self._average) * min(1.0, dt * BAND_AVERAGE)
        self._rest -= dt
        self.hits = (jump > BAND_JUMP) & (self.levels > BAND_FLOOR) & (self._rest <= 0)
        self._rest = np.where(self.hits, BAND_COOLDOWN, self._rest)
        self.pulse = np.where(self.hits, 1.0, self.pulse * np.exp(-dt * BAND_FADE))
        self.on_beat = self.beat()
        self.on_hit = self.hit()
        self.hear(dt, self.on_beat or self.on_hit)
        self._since_beat += dt
        if self.on_beat:
            if BEAT_GAP[0] <= self._since_beat <= BEAT_GAP[1]:
                gap = self._beat_gap or self._since_beat
                self._beat_gap = gap + (self._since_beat - gap) * GAP_FOLLOW
            self._since_beat = 0.0
        # The clock locked to the beat only runs while there is music to be locked to; it
        # gains as many beats of its own as the speed says for each beat heard
        pace = self.pace
        gap = self._beat_gap or self.song.beat_length()
        self.cycle += dt * pace / gap * self.alive
        if self.on_beat:
            # A beat close to the clock's own snaps it onto the beat (the clock is on a
            # multiple of the speed at each one); a far one only nudges it
            error = ((self.cycle / pace + 0.5) % 1 - 0.5) * pace
            self.cycle -= error if abs(error) < SNAP * pace else 0.5 * error
            self.kick = 1.0
            self.beats_seen += 1
        if self.on_hit:
            self.snap = 1.0
            self.hits_seen += 1

    @property
    def beat_phase(self) -> float:
        """How far through the current beat the music is, 0 to 1."""
        return self.cycle % 1.0

    @property
    def beat_number(self) -> int:
        """Whole beats elapsed on the clock locked to the music."""
        return int(self.cycle)

    def color(self, index: FloatArray) -> FloatArray:
        """The gradient's colors for positions 0 to 1 (clipped), one per value."""
        return self.get_gradient_color_vectorized1d(np.clip(index, 0.0, 0.999))

    def hue(self, position: float) -> FloatArray:
        """One color of the gradient, for a position from 0 to 1."""
        return self.color(np.array([position]))[0]

    def afterglow(self, frame: FloatArray, dt: float, fade: float) -> FloatArray:
        """The frame with what the last ones left behind, fading at the given rate."""
        if self._afterglow is None or self._afterglow.shape != frame.shape:
            self._afterglow = np.zeros_like(frame)
        self._afterglow = np.maximum(self._afterglow * float(np.exp(-dt * fade)), frame)
        return self._afterglow

    def random_led(self) -> int:
        """A LED chosen at random."""
        return int(self._rng.integers(self.size))

    def distance_to(self, x: float, y: float) -> FloatArray:
        """How far each LED is from a point of the room, in desk widths."""
        return np.hypot(self.x - x, self.y - y)
