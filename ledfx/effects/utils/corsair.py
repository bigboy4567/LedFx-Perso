"""Geometry of the Corsair gear for the Corsair effects, with a fallback for any other strip.

Each layout takes the pixel count of the virtual. With the exact count of the
device, as the LedFx to iCUE bridge streams it, the real positions are used;
with any other count the effect still runs, on a simple stand-in layout.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike
from typing_extensions import override

from ledfx.effects import Effect
from ledfx.effects.audio import AudioAnalysisSource, AudioReactiveEffect
from ledfx.effects.utils.corsair_layouts import (
    AIO_FAN_LEDS,
    AIO_LEDS,
    AIO_PUMP_LEDS,
    FAN_COUNT,
    FAN_HUB,
    FAN_LEDS,
    FAN_PLACES,
    FAN_RIM,
    KEYBOARD_LEDS,
    KEYBOARD_XY,
    KEYBOARD_ZONES,
    MAT_ALONG,
    MAT_LEDS,
    MOUSE_LEDS,
    RAM_LEDS,
    RAM_STICK_LEDS,
    RAM_STICKS,
)
from ledfx.effects.utils.custom import (
    BeatLatch,
    BoolArray,
    FloatArray,
    HitClassifier,
    IntArray,
    PeakTracker,
    TempoTracker,
    frame_step,
    heard_note,
    segment_widths,
    volume_of,
)

# The Corsair effects list themselves here in the effect picker
CORSAIR_CATEGORY = "Corsair"
# The K95 is about three times as wide as it is deep
KEYBOARD_DEPTH = 0.31
# Parts of the keyboard
KEY, BAR, LOGO, G_KEY = range(4)
ZONE_CODES = {"KEY": KEY, "BAR": BAR, "LOGO": LOGO, "G_KEY": G_KEY}

__all__ = ["FAN_HUB", "FAN_RIM"]


def _segments(pixel_count: int, count: int) -> tuple[IntArray, FloatArray]:
    """Which of count near-equal segments each pixel is in, and where in it, 0 to 1."""
    widths = segment_widths(pixel_count, count)
    segment = np.repeat(np.arange(widths.size), widths)
    starts = np.cumsum(widths) - widths
    within = (np.arange(pixel_count) - starts[segment]) / np.maximum(
        widths[segment] - 1, 1
    )
    return segment, within


@dataclass(frozen=True)
class Keyboard:
    """x from left to right and y from top to bottom, both 0 to 1, and the zone of each LED."""

    x: FloatArray
    y: FloatArray
    zone: IntArray


def keyboard_layout(pixel_count: int) -> Keyboard:
    if pixel_count == KEYBOARD_LEDS:
        xy = np.array(KEYBOARD_XY, dtype=float)
        zones = np.array([ZONE_CODES[zone] for zone in KEYBOARD_ZONES])
        return Keyboard(xy[:, 0], xy[:, 1], zones)
    # Any other strip: one row of keys
    x = np.arange(pixel_count) / max(pixel_count - 1, 1)
    return Keyboard(x, np.full(pixel_count, 0.5), np.full(pixel_count, KEY))


@dataclass(frozen=True)
class Fans:
    """For each LED: its fan (0 at the top), its ring (0 rim, 1 hub), and its angle
    round the ring, 0 to 1 clockwise from the top."""

    fan: IntArray
    ring: IntArray
    angle: FloatArray
    count: int


def fan_layout(pixel_count: int) -> Fans:
    if pixel_count == FAN_LEDS:
        places = np.array(FAN_PLACES, dtype=float)
        return Fans(
            places[:, 0].astype(int), places[:, 1].astype(int), places[:, 2], FAN_COUNT
        )
    # Any other strip: rings one after the other, a rim and no hub
    count = max(1, min(FAN_COUNT, pixel_count))
    fan, angle = _segments(pixel_count, count)
    return Fans(fan, np.full(pixel_count, FAN_RIM), angle, count)


@dataclass(frozen=True)
class Aio:
    """The pump's ring and the radiator fans: for each LED, whether it is on the pump,
    its radiator fan (-1 on the pump) and its angle round its ring, 0 to 1."""

    pump: BoolArray
    fan: IntArray
    angle: FloatArray


def aio_layout(pixel_count: int) -> Aio:
    index = np.arange(pixel_count)
    if pixel_count == AIO_LEDS:
        pump = index < AIO_PUMP_LEDS
        fan = np.where(pump, -1, (index - AIO_PUMP_LEDS) // AIO_FAN_LEDS)
        angle = np.where(
            pump,
            index / AIO_PUMP_LEDS,
            (index - AIO_PUMP_LEDS) % AIO_FAN_LEDS / AIO_FAN_LEDS,
        )
        return Aio(pump, fan, angle)
    # Any other strip: the whole strip is the pump's ring
    return Aio(
        np.ones(pixel_count, dtype=bool),
        np.full(pixel_count, -1),
        index / max(pixel_count, 1),
    )


@dataclass(frozen=True)
class Ram:
    """For each LED: its stick (0 on the left) and its height, 0 at the bottom, 1 at the top."""

    stick: IntArray
    height: FloatArray
    sticks: int


def ram_layout(pixel_count: int) -> Ram:
    index = np.arange(pixel_count)
    if pixel_count == RAM_LEDS:
        return Ram(
            index // RAM_STICK_LEDS,
            1 - index % RAM_STICK_LEDS / (RAM_STICK_LEDS - 1),
            RAM_STICKS,
        )
    count = max(1, min(RAM_STICKS, pixel_count))
    stick, within = _segments(pixel_count, count)
    return Ram(stick, 1 - within, count)


@dataclass(frozen=True)
class Mat:
    """For each LED of the pad, how far along its U it sits (0 top of the left side,
    1 top of the right side), and which LED is the mouse."""

    along: FloatArray
    mouse: BoolArray


def mat_layout(pixel_count: int) -> Mat:
    if pixel_count == MAT_LEDS + MOUSE_LEDS:
        along = np.concatenate(
            (np.array(MAT_ALONG, dtype=float), np.full(MOUSE_LEDS, 0.5))
        )
        mouse = np.arange(pixel_count) >= MAT_LEDS
        return Mat(along, mouse)
    # Any other strip: the whole strip is the pad's edge, with no mouse
    return Mat(
        np.arange(pixel_count) / max(pixel_count - 1, 1),
        np.zeros(pixel_count, dtype=bool),
    )


# The LED strip on the wall (the "led du mur" device, over DDP): the last device of the
# chain, after the PC
WALL_LEDS = 150
# The LED strip under the bed (the "ruban" device, "Sous le lit", over DDP): after the wall
BED_LEDS = 122

# Bands each device answers to: the fans, the pump, the wall and the bed the bass, the RAM
# the mids, the keyboard and the pad the treble
LOWS, MIDS, HIGHS = range(3)


@dataclass(frozen=True)
class Rig:
    """The whole setup as one path: for each LED, which device along the way it is
    on, how far through that device the path has come (0 to 1), and the band the
    device answers to. local follows the order of the LEDs; along follows the way the path
    runs through the device, which is the same except on the wall (see WALL_ENTERED_AT_END).
    """

    stage: IntArray
    local: FloatArray
    band: IntArray
    stages: int
    along: FloatArray


def _rim_height(fans: Fans) -> FloatArray:
    # Height down the stack of fans: a rim LED's angle tells how high on its fan it sits
    radius = np.where(fans.ring == FAN_RIM, 0.42, 0.15)
    return (fans.fan + 0.5 - radius * np.cos(2 * np.pi * fans.angle)) / max(
        fans.count, 1
    )


def _device_path(kind: str, pixel_count: int) -> tuple[FloatArray, int]:
    """How far along each LED of one device sits, 0 to 1, and the band it answers to."""
    if kind == "keyboard":
        return keyboard_layout(pixel_count).x, HIGHS
    if kind == "mat":
        return mat_layout(pixel_count).along, HIGHS
    if kind == "fans":
        return _rim_height(fan_layout(pixel_count)), LOWS
    if kind == "aio":
        aio = aio_layout(pixel_count)
        return np.where(aio.pump, aio.angle, 1.0), LOWS
    if kind in ("wall", "bed"):
        return np.arange(pixel_count) / max(pixel_count - 1, 1), LOWS
    ram = ram_layout(pixel_count)
    return (ram.stick + ram.height) / max(ram.sticks, 1), MIDS


Devices = tuple[tuple[str, int], ...]
_DESK_DEVICES: Devices = (
    ("keyboard", KEYBOARD_LEDS),
    ("mat", MAT_LEDS + MOUSE_LEDS),
    ("fans", FAN_LEDS),
    ("aio", AIO_LEDS),
    ("ram", RAM_LEDS),
)
_PC_DEVICES: Devices = _DESK_DEVICES[2:]
_WALL_DEVICES: Devices = (("wall", WALL_LEDS),)
_BED_DEVICES: Devices = (("bed", BED_LEDS),)

# The device groups of the setup, in the order their segments run: the PC alone, the
# whole desk, the whole desk with the wall after it, and the strip under the bed after
# that. The PC alone with the wall is left out: its 262 LEDs are as many as the whole
# desk, so the count could not tell them apart.
RIGS: dict[int, Devices] = {
    sum(count for _, count in devices): devices
    for devices in (
        _PC_DEVICES,
        _DESK_DEVICES,
        _DESK_DEVICES + _WALL_DEVICES,
        _DESK_DEVICES + _WALL_DEVICES + _BED_DEVICES,
    )
}


def rig_layout(pixel_count: int) -> Rig:
    devices = RIGS.get(pixel_count)
    if devices is None:
        # Any other strip: one device, from one end to the other
        local = np.arange(pixel_count) / max(pixel_count - 1, 1)
        return Rig(
            np.zeros(pixel_count, dtype=int),
            local,
            np.full(pixel_count, MIDS),
            1,
            local,
        )
    stages: list[IntArray] = []
    locals_: list[FloatArray] = []
    alongs: list[FloatArray] = []
    bands: list[IntArray] = []
    for stage, (kind, count) in enumerate(devices):
        local, band = _device_path(kind, count)
        stages.append(np.full(count, stage))
        locals_.append(local)
        alongs.append(1 - local if kind == "wall" and WALL_ENTERED_AT_END else local)
        bands.append(np.full(count, band))
    return Rig(
        np.concatenate(stages),
        np.concatenate(locals_),
        np.concatenate(bands),
        len(devices),
        np.concatenate(alongs),
    )


def ring_gap(a: FloatArray | float, b: FloatArray | float) -> FloatArray:
    """How far apart two places round a ring are, 0 to 0.5 of a turn."""
    return np.abs((np.asarray(a, dtype=float) - b + 0.5) % 1 - 0.5)


def fan_xy(fans: Fans) -> tuple[FloatArray, FloatArray]:
    """Each LED's place on the face of its own fan: x to the right and y up, the rim at 1."""
    radius = np.where(fans.ring == FAN_RIM, 1.0, 0.4)
    turn = 2 * np.pi * fans.angle
    return radius * np.sin(turn), radius * np.cos(turn)


def stack_height(fans: Fans) -> FloatArray:
    """Each LED's height up the stack of fans, 0 at the bottom of the lowest, 1 at the top."""
    return 1 - _rim_height(fans)


def keyboard_rows(board: Keyboard) -> tuple[IntArray, int]:
    """Which row of keys each LED is in, 0 for the light bar at the top, and how many rows."""
    levels = np.unique(np.round(board.y, 1))
    rows = np.searchsorted(levels, np.round(board.y, 1))
    return rows.astype(int), int(levels.size)


def mat_height(mat: Mat) -> FloatArray:
    """How far up the sides of the U each LED is: 0 in the middle of the bottom, 1 at the tips."""
    return np.abs(mat.along - 0.5) * 2


@Effect.no_registration
class CorsairEffect(AudioReactiveEffect):
    """What every Corsair effect listens to: the three bands against their own recent
    peaks, the loudness, the note heard, the song's tempo, its beats and its hits."""

    CATEGORY = CORSAIR_CATEGORY

    def __init__(self, ledfx: object, config: object) -> None:
        self.levels: FloatArray = np.zeros(3)
        self.loudness = 0.0
        self.heard: float | None = None
        self.song = TempoTracker()
        self._song_seen = 0.0
        self._band_peaks = PeakTracker(3)
        self._beats = BeatLatch()
        self._hits = BeatLatch()
        self._rng = np.random.default_rng()
        super().__init__(ledfx, config)

    @override
    def audio_data_updated(self, data: AudioAnalysisSource) -> None:
        bands = np.array(
            (data.lows_power(), data.mids_power(), data.high_power()), dtype=float
        )
        self.levels = np.clip(self._band_peaks.update(bands), 0, 1)
        self.loudness = min(1.0, volume_of(data) * 2)
        self.heard = heard_note(data)
        self.song.listen(data)
        self._beats.listen(data, "Beat")
        self._hits.listen(data, "Percussion")

    def beat(self) -> bool:
        """True once for each beat of the bass."""
        return self._beats.take(self.now)

    def hit(self) -> bool:
        """True once for each percussive hit."""
        return self._hits.take(self.now)

    def song_moved(self) -> float:
        """Beats of the song since the last call; call it once a frame."""
        moved = self.song.beats - self._song_seen
        self._song_seen = self.song.beats
        return moved

    def step(self) -> float:
        """Seconds since the last frame, never more than a stalled frame's worth."""
        return frame_step(self.passed)


def pump_turn(aio: Aio, top_led: int) -> FloatArray:
    """Each LED's place round the pump's ring, 0 to 1 clockwise from the LED at the top.

    iCUE does not say which way up the pump is mounted, so the effects that care
    let the user say which LED of the ring is at the top.
    """
    return (aio.angle - top_led / AIO_PUMP_LEDS) % 1


# An aurora runs from green through teal to violet
AURORA = np.array(((0.0, 255.0, 110.0), (0.0, 170.0, 255.0), (170.0, 50.0, 255.0)))


def aurora_colors(shade: FloatArray) -> FloatArray:
    """The aurora's color for each shade, 0 green to 1 violet."""
    scaled = np.clip(shade, 0, 1) * (len(AURORA) - 1)
    low = np.minimum(scaled.astype(int), len(AURORA) - 2)
    mix = (scaled - low)[:, None]
    return AURORA[low] * (1 - mix) + AURORA[low + 1] * mix


def breath(phase: ArrayLike) -> FloatArray:
    """How full a breath is at this point of it, 0 empty to 1 full, one breath per unit."""
    return 0.5 - 0.5 * np.cos(2 * np.pi * np.asarray(phase, dtype=float))


class DrumLatch:
    """Holds the drums heard on the audio thread (KICK, SNARE, HAT) until a frame takes them."""

    def __init__(self) -> None:
        self._classifier = HitClassifier()
        self._pending: set[int] = set()

    def listen(self, data: AudioAnalysisSource) -> None:
        drum = self._classifier.listen(data)
        if drum is not None:
            self._pending.add(drum)

    def take(self) -> set[int]:
        """The drums hit since the last call."""
        drums, self._pending = self._pending, set()
        return drums


# Where each device sits across the desk, left to right, as shares of its width:
# the keyboard, the mat and mouse to its right, then the PC with its fans, AIO and RAM
DESK_SPANS: dict[str, tuple[float, float]] = {
    "keyboard": (0.0, 0.42),
    "mat": (0.46, 0.58),
    "fans": (0.64, 0.74),
    "aio": (0.76, 0.86),
    "ram": (0.88, 1.0),
    # The led du mur runs along the wall above the PC, across the PC's width
    "wall": (0.64, 1.0),
    # The strip under the bed is to the left of the PC (the mat is between), and lower
    "bed": (0.22, 0.61),
}
# True when the wall's first LED is on the far side of the PC from the keyboard
WALL_REVERSED = False
# True when what runs through the devices one after the other (a wave, a snake, a loading
# bar...) enters the wall by its last LED and runs to its first; False for the other way
WALL_ENTERED_AT_END = True
# The room's full height (the desk to the wall), in desk widths
ROOM_HEIGHT = 0.6
# How high the strip under the bed is, 0 at the desk: below it, near the floor
BED_HEIGHT = -0.35

# The devices of the room that can be moved, and how far from their place (to the right and up,
# in desk widths) a device can be put. The gear is not where the layout puts it in every
# room: the simulator moves the devices (see ledfx.api.room, ledfx.room) and every Room effect
# follows, since they all take the places of the LEDs from here.
MOVABLE = ("keyboard", "mat", "fans", "aio", "ram", "wall", "bed")
OFFSET_LIMITS = (1.0, 0.6)
_offsets: dict[str, tuple[float, float]] = {}
_layout_version = 0


def device_offsets() -> dict[str, tuple[float, float]]:
    """How far each moved device is from its place: (right, up), in desk widths."""
    return dict(_offsets)


def layout_version() -> int:
    """A number that changes each time the devices are moved, so that what was worked out
    from the places of the LEDs (the Room effects do it as they start) can be worked out again."""
    return _layout_version


def set_device_offsets(offsets: Mapping[str, Sequence[float]]) -> bool:
    """Put the devices where the offsets say (what is not named is back in its place): each
    is kept inside the limits. Returns whether anything moved."""
    global _layout_version
    moved: dict[str, tuple[float, float]] = {}
    for kind, offset in offsets.items():
        if kind not in MOVABLE:
            continue
        right, up = (float(value) if np.isfinite(value) else 0.0 for value in offset)
        right = round(float(np.clip(right, -OFFSET_LIMITS[0], OFFSET_LIMITS[0])), 4)
        up = round(float(np.clip(up, -OFFSET_LIMITS[1], OFFSET_LIMITS[1])), 4)
        if (right, up) != (0.0, 0.0):
            moved[kind] = (right, up)
    if moved == _offsets:
        return False
    _offsets.clear()
    _offsets.update(moved)
    _layout_version += 1
    return True


@dataclass(frozen=True)
class Desk:
    """Each LED's place on the desk: x from the keyboard's left edge (0) to the far side
    of the PC (1), and its height above the desk, 0 to 1. The wall is above the PC, at
    the top of the height range."""

    x: FloatArray
    height: FloatArray


def _desk_device(kind: str, pixel_count: int) -> tuple[FloatArray, FloatArray]:
    """How far across its own device each LED is, 0 to 1, and how high it is."""
    if kind == "keyboard":
        board = keyboard_layout(pixel_count)
        return board.x, np.full(pixel_count, 0.05)
    if kind == "mat":
        mat = mat_layout(pixel_count)
        return mat.along, np.zeros(pixel_count)
    if kind == "fans":
        fans = fan_layout(pixel_count)
        x, _ = fan_xy(fans)
        return (x + 1) / 2, stack_height(fans)
    if kind == "aio":
        aio = aio_layout(pixel_count)
        turn = 2 * np.pi * aio.angle
        return (np.sin(turn) + 1) / 2, 0.75 + 0.15 * np.cos(turn)
    if kind == "wall":
        # High on the wall, along it from one end to the other
        along = np.arange(pixel_count) / max(pixel_count - 1, 1)
        return (1 - along if WALL_REVERSED else along), np.ones(pixel_count)
    if kind == "bed":
        # Low in the room, along it from one end to the other
        along = np.arange(pixel_count) / max(pixel_count - 1, 1)
        return along, np.full(pixel_count, BED_HEIGHT)
    ram = ram_layout(pixel_count)
    return ram.stick / max(ram.sticks - 1, 1), 0.35 + 0.3 * ram.height


def desk_layout(pixel_count: int) -> Desk:
    devices = RIGS.get(pixel_count)
    if devices is None:
        # Any other strip: from one end to the other
        return Desk(
            np.arange(pixel_count) / max(pixel_count - 1, 1), np.full(pixel_count, 0.5)
        )
    spans = DESK_SPANS
    if devices[0][0] != "keyboard":
        # The PC alone: its devices share the whole width
        spans = {
            kind: (index / len(devices), (index + 0.85) / len(devices))
            for index, (kind, _) in enumerate(devices)
        }
    xs: list[FloatArray] = []
    heights: list[FloatArray] = []
    for kind, count in devices:
        across, height = _desk_device(kind, count)
        left, right = spans[kind]
        moved_right, moved_up = _offsets.get(kind, (0.0, 0.0))
        xs.append(left + across * (right - left) + moved_right)
        heights.append(height + moved_up / ROOM_HEIGHT)
    return Desk(np.concatenate(xs), np.concatenate(heights))


@dataclass(frozen=True)
class Room:
    """The desk and the wall as one room: the chain of devices (see Rig), where each LED
    is (x across the desk, 0 to 1, and height, 0 at the desk to 1 on the wall), and which
    LEDs are the wall, with how far along it each sits, 0 to 1, and how far each is along
    the whole chain of LEDs (path, 0 to 1): the order the LEDs run in, the wall entered at its
    last LED when WALL_ENTERED_AT_END.

    The wall runs above the PC, so what spreads through the room from the PC reaches the
    wall as soon as the desk. Without the wall in the gear none of the LEDs is the wall;
    any other strip is all wall, so a room effect still draws something on it."""

    rig: Rig
    x: FloatArray
    height: FloatArray
    wall: BoolArray
    across: FloatArray
    path: FloatArray
    # Which LEDs are the strip under the bed (none without it)
    bed: BoolArray

    @property
    def pc(self) -> BoolArray:
        """The LEDs of the PC: what the bass drives, neither the wall nor the bed."""
        return ~self.wall & ~self.bed & (self.rig.band != HIGHS)

    def distance_from(self, x: float, height: float) -> FloatArray:
        """How far each LED is from a point of the room, in desk widths."""
        return np.hypot(self.x - x, (self.height - height) * ROOM_HEIGHT)


def room_layout(pixel_count: int) -> Room:
    rig = rig_layout(pixel_count)
    desk = desk_layout(pixel_count)
    devices = RIGS.get(pixel_count)
    height = desk.height
    kinds = [kind for kind, _ in devices] if devices is not None else []
    if devices is None:
        wall = np.ones(pixel_count, dtype=bool)
    elif "wall" in kinds:
        wall = rig.stage == kinds.index("wall")
    else:
        wall = np.zeros(pixel_count, dtype=bool)
    bed = (
        rig.stage == kinds.index("bed")
        if "bed" in kinds
        else np.zeros(pixel_count, dtype=bool)
    )
    if devices is not None and devices[0][0] == "keyboard":
        # Seen from the front, the keyboard's far rows sit a little higher than its near ones
        height = height.copy()
        height[:KEYBOARD_LEDS] = (
            0.02
            + 0.2 * (1 - keyboard_layout(KEYBOARD_LEDS).y)
            + _offsets.get("keyboard", (0.0, 0.0))[1] / ROOM_HEIGHT
        )
    path = np.arange(pixel_count) / max(pixel_count - 1, 1)
    if devices is not None and wall.any() and WALL_ENTERED_AT_END:
        # The wall's LEDs are a block at the end of the chain, taken from its last LED back
        path[wall] = path[wall][::-1]
    return Room(rig, desk.x, height, wall, np.where(wall, rig.local, 0.0), path, bed)
