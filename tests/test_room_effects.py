"""The room effects: the whole desk and the led du mur as one setup."""

from __future__ import annotations

import itertools

import numpy as np
import pytest
from numpy.typing import NDArray

from ledfx.effects import Effect
from ledfx.effects.room_accordion import RoomAccordion
from ledfx.effects.room_autopilot import RoomAutopilot
from ledfx.effects.room_ballad import RoomBallad
from ledfx.effects.room_beacons import RoomBeacons
from ledfx.effects.room_beat_repeat import RoomBeatRepeat
from ledfx.effects.room_bounce import RoomBounce
from ledfx.effects.room_build_drop import RoomBuildDrop
from ledfx.effects.room_cascade import RoomCascade
from ledfx.effects.room_chromatic import RoomChromatic
from ledfx.effects.room_cutouts import RoomCutouts
from ledfx.effects.room_disco import RoomDisco
from ledfx.effects.room_drop import BREAK, DROP, DROP_TIME, GROOVE, RoomDrop
from ledfx.effects.room_duel import RoomDuel
from ledfx.effects.room_fireflies import RoomFireflies
from ledfx.effects.room_fuse import RoomFuse
from ledfx.effects.room_glitch import RoomGlitch
from ledfx.effects.room_lasers import RoomLasers
from ledfx.effects.room_level_blocks import RoomLevelBlocks
from ledfx.effects.room_loading import RoomLoading
from ledfx.effects.room_marquee import RoomMarquee
from ledfx.effects.room_meteors import RoomMeteors
from ledfx.effects.room_mirror_sections import RoomMirrorSections
from ledfx.effects.room_mosaic import RoomMosaic
from ledfx.effects.room_packets import RoomPackets
from ledfx.effects.room_panels import RoomPanels
from ledfx.effects.room_pointer import RoomPointer
from ledfx.effects.room_race import RoomRace
from ledfx.effects.room_sections import RoomSections
from ledfx.effects.room_sequencer import RoomSequencer
from ledfx.effects.room_shards import RoomShards
from ledfx.effects.room_shuffle import RoomShuffle
from ledfx.effects.room_solar_system import RoomSolarSystem
from ledfx.effects.room_spectrum_blocks import RoomSpectrumBlocks
from ledfx.effects.room_staircase import RoomStaircase
from ledfx.effects.room_strobe_zones import RoomStrobeZones
from ledfx.effects.room_subdivide import RoomSubdivide
from ledfx.effects.room_swatches import RoomSwatches
from ledfx.effects.room_tunnel import RoomTunnel
from ledfx.effects.utils.corsair import WALL_LEDS, desk_layout, room_layout
from ledfx.effects.utils.room import ROOM_CATEGORY, RoomEffect
from ledfx.room import is_room_effect
from tests.test_corsair_effects import (
    QUIET_HIT,
    SILENCE,
    literal_options,
    make,
    plain,
    song,
)
from tests.test_custom_effects import FPS, FakeAudio, frame, run

COUNT = 262 + WALL_LEDS
ROOM = room_layout(COUNT)
STAGE = ROOM.rig.stage
WALL = ROOM.wall
# How far each LED is from the nearest end of the wall, and from its middle
END = np.minimum(ROOM.across, 1 - ROOM.across)
MIDDLE = np.abs(ROOM.across - 0.5)

ROOM_EFFECTS: list[type[RoomEffect]] = [
    RoomDrop,
    RoomMosaic,
    RoomChromatic,
    RoomShuffle,
    RoomFuse,
    RoomBeatRepeat,
    RoomMarquee,
    RoomLoading,
    RoomLasers,
    RoomMeteors,
    RoomSequencer,
    RoomSections,
    RoomStrobeZones,
    RoomPanels,
    RoomCascade,
    RoomMirrorSections,
    RoomSpectrumBlocks,
    RoomSwatches,
    RoomDuel,
    RoomAccordion,
    RoomStaircase,
    RoomShards,
    RoomCutouts,
    RoomLevelBlocks,
    RoomSubdivide,
    RoomBeacons,
    RoomPointer,
    RoomTunnel,
    RoomDisco,
    RoomBounce,
    RoomGlitch,
    RoomBuildDrop,
    RoomAutopilot,
    RoomFireflies,
    RoomRace,
    RoomPackets,
    RoomSolarSystem,
    RoomBallad,
]

# Sharp flashes in a dark room: dark and still between them, and a still picture while one holds
FLASHES = {
    RoomSections,
    RoomStrobeZones,
    RoomPanels,
    RoomCascade,
    RoomMirrorSections,
    RoomSpectrumBlocks,
    RoomDuel,
    RoomAccordion,
    RoomShards,
    RoomSubdivide,
    RoomBeacons,
    RoomPointer,
    RoomLevelBlocks,
    RoomCutouts,
}
# A meter that goes up and down in steps with the music
STEPS = {RoomLevelBlocks}
# What takes a whole bar of music to light up
BARS = {RoomStaircase}

BASS = FakeAudio(lows=1.0, mids=0.0, highs=0.0)
TREBLE = FakeAudio(lows=0.0, mids=0.0, highs=1.0)
# Music that goes on without a beat or a hit: time passes, the room stays lit, nothing is struck
PLAYING = FakeAudio(lows=0.5, mids=0.5, highs=0.5)
BREAKDOWN = FakeAudio(lows=0.0, mids=0.4, highs=0.5)
KICK = FakeAudio(beat=True, lows=1.0, mids=0.5, highs=0.5)


def groove(index: int) -> FakeAudio:
    """A steady groove: a kick every half second over the rest of the music."""
    return FakeAudio(beat=index % 30 == 0, lows=0.9, mids=0.5, highs=0.5)


def play_groove(effect: RoomDrop, seconds: float) -> NDArray[np.float64]:
    pixels = frame(effect, groove(0))
    for index in range(1, int(seconds * FPS)):
        pixels = frame(effect, groove(index))
    return pixels


def hold(
    effect: RoomDrop, seconds: float, audio: FakeAudio, states: set[int] | None = None
) -> NDArray[np.float64]:
    pixels = frame(effect, audio)
    for _ in range(int(seconds * FPS) - 1):
        pixels = frame(effect, audio)
        if states is not None:
            states.add(effect.state)
    return pixels


def test_the_room_is_the_desk_and_the_wall() -> None:
    assert WALL.sum() == WALL_LEDS
    assert WALL[262:].all()
    assert not WALL[:262].any()
    assert ROOM.across[WALL].min() == 0
    assert ROOM.across[WALL].max() == 1
    # The wall runs along the wall above the PC, across its width, at the top of the room
    pc = ROOM.x[150:262]
    assert ROOM.x[WALL].min() <= pc.min() + 1e-9
    assert ROOM.x[WALL].max() >= pc.max() - 1e-9
    assert (ROOM.height[WALL] == 1).all()
    assert (ROOM.height[~WALL] < 1).all() or ROOM.height[~WALL].max() < 1.0 + 1e-9
    assert ROOM.x[:262].tolist() == desk_layout(262).x.tolist()
    # Distances are in desk widths: the wall right above the PC is close to it
    pc_x, pc_height = float(pc.mean()), 0.5
    assert ROOM.distance_from(pc_x, pc_height)[WALL].mean() < 0.5
    assert ROOM.distance_from(pc_x, pc_height)[STAGE == 0].mean() > 0.5
    # Without the wall in the gear there is none, and any other strip is all wall
    assert not room_layout(262).wall.any()
    assert room_layout(100).wall.all()
    assert room_layout(1).wall.all()


def test_the_chain_runs_through_the_room_entering_the_wall_by_its_last_led() -> None:
    wall = np.flatnonzero(WALL)
    # The wall's LEDs come last in the chain, from its last LED back to its first
    assert (np.diff(ROOM.path[wall]) < 0).all()
    assert ROOM.path[wall].max() == 1
    assert ROOM.path[wall[-1]] > ROOM.path[~WALL].max()
    # The devices before it run in the order of their LEDs
    assert (np.diff(ROOM.path[~WALL]) > 0).all()
    # A strip on its own, the room being all wall, runs from its first LED to its last
    assert (np.diff(room_layout(100).path) > 0).all()


def test_the_loading_bar_enters_the_wall_by_its_last_led() -> None:
    effect = plain(make(RoomLoading, COUNT))
    # Between the end of the RAM and the middle of the wall, only its last LEDs are filled
    pixels = run(effect, 2.9, PLAYING)
    wall = pixels[WALL, 0]
    assert wall[-20:].mean() > 60
    assert wall[:20].mean() < 30


def test_drop_follows_the_groove_at_first() -> None:
    effect = plain(make(RoomDrop, COUNT))
    states: set[int] = set()
    play_groove(effect, 6.0)
    states.add(effect.state)
    assert states == {GROOVE}


def test_drop_waits_through_the_breakdown_with_the_wall_closing_in() -> None:
    effect = plain(make(RoomDrop, COUNT))
    play_groove(effect, 6.0)
    pixels = hold(effect, 3.0, BREAKDOWN)
    assert effect.state == BREAK
    # The wall has closed in from both ends, the middle and the bass devices still dark
    assert pixels[WALL & (END < 0.08)].mean() > 3 * pixels[WALL & (MIDDLE < 0.1)].mean()
    assert pixels[STAGE == 2].mean() < 40


def test_drop_whites_out_when_the_bass_comes_back() -> None:
    effect = plain(make(RoomDrop, COUNT))
    play_groove(effect, 6.0)
    hold(effect, 3.0, BREAKDOWN)
    pixels = frame(effect, KICK)
    assert effect.state == DROP
    assert pixels.min() > 250
    hold(effect, DROP_TIME + 0.5, groove(1))
    assert effect.state == GROOVE


def test_drop_shocks_out_from_the_pc_to_the_wall_above_it_then_the_keyboard() -> None:
    effect = plain(make(RoomDrop, COUNT))
    play_groove(effect, 6.0)
    hold(effect, 3.0, BREAKDOWN)
    frame(effect, KICK)
    # The wall is just above the PC: closer to the shock than the keyboard is
    near = effect._distance
    assert near[WALL].mean() < near[STAGE == 1].mean() < near[STAGE == 0].mean()
    snapshots = {}
    for index in range(1, 21):
        pixels = frame(effect, groove(index))
        snapshots[index] = (
            float(pixels[WALL].mean()),
            float(pixels[STAGE == 0].mean()),
        )
    # As the ring crosses the wall the keyboard has not been reached; later it has
    wall, keyboard = snapshots[9]
    assert wall > keyboard + 50
    wall, keyboard = snapshots[20]
    assert keyboard > wall + 50


def test_drop_ignores_a_short_gap_in_the_bass() -> None:
    effect = plain(make(RoomDrop, COUNT))
    play_groove(effect, 6.0)
    states = {effect.state}
    hold(effect, 0.5, BREAKDOWN, states)
    for index in range(2 * FPS):
        frame(effect, groove(index))
        states.add(effect.state)
    assert states == {GROOVE}


def test_drop_needs_a_real_breakdown_before_the_bass_counts_as_a_drop() -> None:
    effect = plain(make(RoomDrop, COUNT))
    play_groove(effect, 6.0)
    states = {effect.state}
    hold(effect, 1.3, BREAKDOWN, states)
    assert effect.state == BREAK
    frame(effect, KICK)
    states.add(effect.state)
    assert effect.state == GROOVE
    assert DROP not in states


def test_drop_does_not_mistake_silence_for_a_breakdown() -> None:
    effect = plain(make(RoomDrop, COUNT))
    play_groove(effect, 6.0)
    states = {effect.state}
    hold(effect, 4.0, SILENCE, states)
    assert states == {GROOVE}


def test_drop_gives_up_on_a_breakdown_that_never_ends() -> None:
    effect = plain(make(RoomDrop, COUNT, build_seconds=4.0))
    play_groove(effect, 6.0)
    states = {effect.state}
    hold(effect, 12.0, BREAKDOWN, states)
    assert BREAK in states
    assert effect.state == GROOVE
    assert DROP not in states


def test_drop_strobes_as_the_build_peaks() -> None:
    effect = plain(make(RoomDrop, COUNT, build_seconds=2.0))
    play_groove(effect, 6.0)
    hold(effect, 2.9, BREAKDOWN)
    assert effect.state == BREAK
    totals = [float(frame(effect, BREAKDOWN).sum()) for _ in range(12)]
    assert max(totals) > 1.5 * min(totals)


@pytest.mark.parametrize("count", [1, 7, 150, 262, 412])
def test_drop_runs_on_any_strip(count: int) -> None:
    effect = plain(make(RoomDrop, count, build_seconds=2.0))
    for index in range(8 * FPS):
        audio = groove(index) if index < 4 * FPS else BREAKDOWN
        if index == int(6.5 * FPS):
            audio = KICK
        pixels = frame(effect, audio)
        assert pixels.shape == (count, 3)
        assert np.isfinite(pixels).all()


# What every Room effect shares


def test_the_room_effects_have_their_own_category() -> None:
    assert {
        cls
        for cls in Effect.registry().values()
        if getattr(cls, "CATEGORY", None) == ROOM_CATEGORY
    } == set(ROOM_EFFECTS)
    assert len(ROOM_EFFECTS) == 38
    assert len({cls.NAME for cls in ROOM_EFFECTS}) == 38
    for cls in ROOM_EFFECTS:
        assert cls.NAME.startswith("Room "), cls.NAME
        assert is_room_effect(cls), cls.NAME


@pytest.mark.parametrize("cls", ROOM_EFFECTS, ids=lambda cls: cls.__name__)
@pytest.mark.parametrize("count", [1, 2, 7, 150, 262, 412, 37555])
def test_renders_valid_frames_with_every_option(
    cls: type[RoomEffect], count: int
) -> None:
    configs: list[dict[str, str]] = [{}]
    configs += [{name: value} for name, value in literal_options(cls)]
    frames = 150 if cls in BARS else 90 if count < 1000 else 20
    for config in configs:
        effect = make(cls, count, **config)
        lit = False
        for index in range(frames):
            pixels = frame(effect, song(index))
            assert pixels.shape == (count, 3), config
            assert np.isfinite(pixels).all(), config
            assert pixels.min() >= 0, config
            assert pixels.max() <= 255, config
            lit = lit or pixels.max() > 0
        assert lit, f"{cls.__name__} {config} never lit up"


def play(cls: type[RoomEffect], seconds: float, audio: object = None, **config: object):
    """The frames of an effect on the whole room, over a song or over a fixed audio."""
    effect = make(cls, COUNT, **config)
    frames = []
    for index in range(int(seconds * FPS)):
        frames.append(
            frame(effect, audio if isinstance(audio, FakeAudio) else song(index)).copy()
        )
    return effect, np.array(frames)


@pytest.mark.parametrize("cls", ROOM_EFFECTS, ids=lambda cls: cls.__name__)
def test_every_room_effect_is_lit_animated_and_follows_the_music(
    cls: type[RoomEffect],
) -> None:
    _, played = play(cls, 4.0)
    assert played.max() > 100, "never really lights up"
    # Neither a white-out nor a blackout, and always moving
    assert 4 < played.mean() < 200
    motion = np.abs(np.diff(played, axis=0)).mean(axis=(1, 2))
    assert motion.mean() > 0.3, "hardly moves"
    # (what is dark between its flashes, and holds each one, stands still much of the time)
    still = 0.01 if cls in STEPS else 0.15 if cls in FLASHES else 0.6
    assert (motion > 0.05).mean() > still, "stands still too often"
    # The music changes what it shows
    _, quiet = play(cls, 4.0, SILENCE)
    # (a room that is dark between flashes may be dark in the very last frame: look at all)
    last = slice(None) if cls in FLASHES else -1
    assert np.abs(played[last] - quiet[last]).mean() > 1, "ignores the music"
    # And the same music always gives the same show
    _, again = play(cls, 4.0)
    assert np.array_equal(played, again)


@pytest.mark.parametrize("cls", ROOM_EFFECTS, ids=lambda cls: cls.__name__)
def test_every_room_effect_goes_quiet_and_still_when_the_music_stops(
    cls: type[RoomEffect],
) -> None:
    effect = make(cls, COUNT)
    for index in range(4 * FPS):
        frame(effect, song(index))
    for _ in range(3 * FPS):
        frame(effect, SILENCE)
    quiet = np.array([frame(effect, SILENCE).copy() for _ in range(3 * FPS)])
    # Nothing but a faint glow, and nothing that keeps flashing, sweeping or drifting
    assert quiet.max() < 0.08 * 255, "still lit with no music"
    assert np.abs(np.diff(quiet, axis=0)).mean() < 0.5, "still animating with no music"


@pytest.mark.parametrize("cls", ROOM_EFFECTS, ids=lambda cls: cls.__name__)
def test_every_room_effect_lights_up_again_when_the_music_comes_back(
    cls: type[RoomEffect],
) -> None:
    effect = make(cls, COUNT)
    for _ in range(3 * FPS):
        frame(effect, SILENCE)
    back = np.array([frame(effect, song(index)).copy() for index in range(2 * FPS)])
    assert back.max() > 100, "stays dark with the music back"


def test_every_room_effect_draws_on_the_whole_room_not_just_a_corner() -> None:
    for cls in ROOM_EFFECTS:
        _, played = play(cls, 4.0)
        # Each device lights up at some point: the keyboard, the PC and the wall alike
        for name, region in (
            ("keyboard", STAGE == 0),
            ("fans", STAGE == 2),
            ("ram", STAGE == 4),
            ("wall", WALL),
        ):
            assert played[:, region].max() > 40, (
                f"{cls.__name__} never lights the {name}"
            )


# What each of them is about


def first_over(values: list[float], limit: float) -> int:
    return next(index for index, value in enumerate(values) if value > limit)


def test_meteors_fall_across_the_room_and_leave_it() -> None:
    effect = plain(make(RoomMeteors, COUNT))
    frame(effect, QUIET_HIT)
    assert len(effect._meteors) == 1
    start = float(effect._meteors[0, 1])
    run(effect, 0.3, SILENCE)
    assert float(effect._meteors[0, 1]) < start - 0.2
    run(effect, 3.0, SILENCE)
    assert len(effect._meteors) == 0


def test_a_ball_falls_bounces_lower_and_settles() -> None:
    effect = plain(make(RoomBounce, COUNT, gravity=2.2))
    frame(effect, FakeAudio(beat=True, lows=0.2, mids=0.2, highs=0.2))
    heights = []
    for _ in range(2 * FPS):
        frame(effect, SILENCE)
        heights.append(float(effect._balls[0, 1]))
    landed = int(np.argmin(heights))
    assert heights[landed] < 0.05
    # It comes back up, but not as high as it fell from
    assert 0.05 < max(heights[landed:]) < heights[0] - 0.1


def beats_then(
    effect: RoomSequencer,
    beats: int,
    after: FakeAudio = PLAYING,
    seconds: float = 0.0,
) -> list[int]:
    """Feed a beat every half second over music that goes on, then the given seconds of
    something else; the pattern each time."""
    patterns = []
    for _ in range(beats):
        frame(effect, BEAT)
        patterns.append(effect._pattern)
        for _ in range(29):
            frame(effect, PLAYING)
    for _ in range(int(seconds * FPS)):
        frame(effect, after)
        patterns.append(effect._pattern)
    return patterns


@pytest.mark.parametrize(
    ("tracker_rate", "kick_gap"),
    [(2.0, 0.5), (3.5, 0.5), (3.5, 0.25), (1.0, 0.5), (2.0, 1.0)],
)
def test_the_beat_clock_keeps_the_pace_of_the_kicks_whatever_tempo_is_estimated(
    tracker_rate: float, kick_gap: float
) -> None:
    # The song tracker often reads twice or half the rate of the kicks; the patterns
    # used to run that much faster or slower than the beats the room hears
    effect = make(RoomSequencer, COUNT)
    bar, kicks = 0.0, 0
    for index in range(20 * FPS):
        bar = (bar + tracker_rate / FPS) % 4
        kick = index % round(kick_gap * FPS) == 0
        kicks += kick
        frame(effect, FakeAudio(beat=kick, lows=0.9 if kick else 0.5, bar=bar))
    assert effect.cycle == pytest.approx(kicks, rel=0.08)


# Room Sections

# The sections where they begin, and nothing flowing behind them
SECTIONS_QUIET = {"move": "Never", "fluid_every": 0, "flow": 0.0}


def lit_sections(pixels: np.ndarray, effect: RoomSections) -> list[float]:
    """How bright each section is: the mean of its LEDs' brightest channel."""
    return [
        float(pixels[effect._section == s].max(axis=1).mean())
        for s in range(effect.config.sections)
    ]


def sections_effect(**config: object) -> RoomSections:
    """The effect on plain white, the music going but nothing struck yet."""
    effect = unglowed(plain(make(RoomSections, COUNT, **{**SECTIONS_QUIET, **config})))
    run(effect, 1.0, PLAYING)
    return effect


@pytest.mark.parametrize("layout", ["Across", "Chain", "Devices"])
def test_the_room_is_cut_into_sections_the_way_it_is_asked(layout: str) -> None:
    effect = make(RoomSections, COUNT, sections=5, layout=layout, move="Never")
    frame(effect, SILENCE)
    section = effect._section
    assert 0 <= section.min() and section.max() <= 4
    if layout == "Across":
        # Slices from the keyboard to the PC, the wall above the PC cut with it
        assert (np.diff(section[np.argsort(effect.x, kind="stable")]) >= 0).all()
        assert section[STAGE == 0].max() <= 2
        assert section[WALL].min() >= 3
        assert len(np.unique(section)) == 5
    elif layout == "Chain":
        # Along the chain of devices, the wall last
        assert (np.diff(section[np.argsort(effect.path, kind="stable")]) >= 0).all()
        assert len(np.unique(section)) == 5
        assert section[WALL].min() >= 3
    else:
        # Whole devices, never cut
        for device in range(6):
            assert len(np.unique(section[STAGE == device])) == 1, device


def test_a_beat_flashes_every_other_section_then_the_others() -> None:
    effect = sections_effect(sections=4)
    first = lit_sections(frame(effect, BEAT), effect)
    flashing = [s for s, level in enumerate(first) if level > 150]
    assert len(flashing) == 2 and flashing[1] - flashing[0] == 2
    assert max(first[s] for s in range(4) if s not in flashing) < 20
    run(effect, 0.5, PLAYING)
    second = lit_sections(frame(effect, BEAT), effect)
    # The other sections take their turn
    assert [s for s, level in enumerate(second) if level > 150] == [
        s for s in range(4) if s not in flashing
    ]


def test_a_flash_is_cut_dead_and_its_section_rests_before_it_flashes_again() -> None:
    effect = sections_effect(
        sections=2, flash_length=0.2, pause=0.1, fade=0.0, pattern="Alternate"
    )
    beats = (0, 6, 14, 25)
    levels = []
    for index in range(30):
        audio = BEAT if index in beats else PLAYING
        levels.append(lit_sections(frame(effect, audio), effect))
    first = int(np.argmax(levels[0]))
    other = 1 - first
    # The first section is on for its flash length ...
    assert min(level[first] for level in levels[1:12]) > 150
    # ... then dead, with no fade, and the beat at frame 14 (its turn again, a fraction of a
    # second after the flash ended and inside the dark pause) finds it resting and sets off
    # nothing
    assert max(level[first] for level in levels[12:25]) < 20
    # The other section was set off by the beat in between, and is cut as dead as that one
    assert levels[6][other] > 150
    assert max(level[other] for level in levels[18:25]) < 20
    # Once it has rested, a beat sets it off again
    assert levels[25][other] > 150


@pytest.mark.parametrize(("fade", "dies"), [(0.0, True), (1.0, False)])
def test_the_fade_lets_a_flash_die_out_smoothly_or_cuts_it_dead(
    fade: float, dies: bool
) -> None:
    effect = sections_effect(sections=2, flash_length=0.1, fade=fade)
    first = lit_sections(frame(effect, BEAT), effect)
    flashed = int(np.argmax(first))
    for _ in range(17):
        after = lit_sections(frame(effect, PLAYING), effect)
    # A third of a second on: dead, or half way down its slow fade
    if dies:
        assert after[flashed] < 20
    else:
        assert 40 < after[flashed] < 200


def test_the_sensitivity_sets_how_soft_a_hit_can_be() -> None:
    def flashes(sensitivity: float) -> int:
        effect = make(RoomSections, COUNT, sensitivity=sensitivity, fluid_every=0)
        for _ in range(60):
            frame(effect, FakeAudio(lows=1.0, mids=0.0, highs=0.0))
        started = effect._turn
        # A pulse every quarter second that dips to 0.4 of the level and comes back
        for index in range(240):
            lows = 1.0 if (index // 8) % 2 == 0 else 0.4
            frame(effect, FakeAudio(lows=lows, mids=0.0, highs=0.0))
        return effect._turn - started

    counts = [flashes(s) for s in (0.0, 0.3, 0.6, 1.0)]
    assert counts == sorted(counts)
    assert counts[0] == 0
    assert counts[-1] > 20


def test_the_treble_sets_off_a_short_flash_of_a_contrasting_color() -> None:
    effect = make(RoomSections, COUNT, **SECTIONS_QUIET)
    strike(effect, HIGH)
    flashing = effect._age < 0.02
    # One section, whole
    assert flashing.any() and len(np.unique(effect._section[flashing])) == 1
    # Short, and the main flashes (the bass) are not: they have the whole length
    assert effect._length[flashing][0] == pytest.approx(0.15 * 0.45)
    assert effect._turn == 0
    bass = make(RoomSections, COUNT, **SECTIONS_QUIET)
    strike(bass, LOW)
    assert (bass._length[bass._age < 0.02] == 0.15).all()
    assert bass._turn == 1


def flash_starts(reacts_to: str, audio: FakeAudio, between: FakeAudio = SILENCE) -> int:
    """How many frames a flash is just beginning in, over music struck four times a second
    with `between` going on in the gaps."""
    effect = make(RoomSections, COUNT, reacts_to=reacts_to, **SECTIONS_QUIET)
    # The music has been going for a moment: what is steady is not a hit
    for _ in range(60):
        frame(effect, between)
    starts = 0
    for index in range(4 * FPS):
        frame(effect, audio if index % 15 < 6 else between)
        starts += bool(effect._age.min() < 1.2 / FPS)
    return starts


@pytest.mark.parametrize("reacts_to", ["Bass", "Mids", "Highs"])
def test_the_flashes_react_only_to_the_part_of_the_music_asked_for(
    reacts_to: str,
) -> None:
    asked = ["Bass", "Mids", "Highs"].index(reacts_to)
    for heard in (LOW, MID, HIGH):
        starts = flash_starts(reacts_to, band_only(heard))
        if heard == asked:
            assert starts >= 6, f"{reacts_to} does not react to {BAND_NAMES[heard]}"
        else:
            assert starts == 0, f"{reacts_to} reacts to {BAND_NAMES[heard]}"


def test_all_reacts_to_the_bass_the_mids_and_the_treble() -> None:
    for heard in (LOW, MID, HIGH):
        assert flash_starts("All", band_only(heard)) >= 6, BAND_NAMES[heard]


def test_a_kick_sets_off_the_bass_and_all_but_not_the_mids_or_the_highs() -> None:
    # Mids and treble go on steadily, loud enough to count, and only the kick strikes
    steady = FakeAudio(lows=0.3, mids=0.5, highs=0.5)
    kick = FakeAudio(beat=True, lows=1.0, mids=0.5, highs=0.5)
    assert flash_starts("Bass", kick, steady) >= 6
    assert flash_starts("All", kick, steady) >= 6
    assert flash_starts("Mids", kick, steady) == 0
    assert flash_starts("Highs", kick, steady) == 0


@pytest.mark.parametrize("reacts_to", ["Bass", "Mids", "Highs"])
def test_one_band_flashes_whole_sections_and_never_the_quick_sparks_of_all(
    reacts_to: str,
) -> None:
    def lengths(reacts_to: str) -> set[float]:
        effect = make(RoomSections, COUNT, reacts_to=reacts_to, **SECTIONS_QUIET)
        for _ in range(20):
            frame(effect, SILENCE)
        # Every band is struck at once
        frame(effect, FakeAudio(beat=True, lows=1.0, mids=1.0, highs=1.0))
        return {round(float(v), 4) for v in effect._length[effect._age < 0.02]}

    assert lengths(reacts_to) == {0.15}
    # All flashes the same whole sections
    assert 0.15 in lengths("All")


def test_a_flowing_phase_takes_the_flashes_place_every_few_bars() -> None:
    def fluid(every: int, beats: int) -> tuple[float, int]:
        effect = make(RoomSections, COUNT, fluid_every=every, flow=0.0, move="Never")
        for _ in range(60):
            frame(effect, PLAYING)
        for index in range(beats * 30):
            frame(effect, BEAT if index % 30 == 0 else PLAYING)
        return effect._fluid, effect._turn

    # Every other bar is a flowing one: the second (beats 4 to 7), not the first or third
    assert fluid(2, 7)[0] > 0.8
    assert fluid(2, 3)[0] < 0.1
    assert fluid(2, 10)[0] < 0.1
    # The flashes wait while it flows: the last two beats of that bar set off none
    assert fluid(2, 8)[1] == fluid(2, 6)[1]
    # ... and never stop for a room that has no flowing phase
    assert fluid(0, 8)[1] > fluid(0, 6)[1]
    assert fluid(0, 7)[0] == 0.0


@pytest.mark.parametrize(("flow", "bright"), [(0.0, False), (1.0, True)])
def test_the_flow_sets_how_much_gradient_shows_between_the_flashes(
    flow: float, bright: bool
) -> None:
    effect = make(RoomSections, COUNT, flow=flow, fluid_every=0)
    effect = unglowed(plain(effect))
    pixels = run(effect, 3.0, PLAYING)
    if bright:
        assert pixels.mean() > 60
    else:
        assert pixels.mean() < 20


def test_sections_flash_in_colors_taken_from_the_gradient_and_unlike_each_other() -> (
    None
):
    effect = unglowed(make(RoomSections, COUNT, sections=4, **SECTIONS_QUIET))
    run(effect, 1.0, PLAYING)
    pixels = frame(effect, BEAT)
    flashing = [
        s for s, level in enumerate(lit_sections(pixels, effect)) if level > 150
    ]
    colors = [pixels[effect._section == s].mean(axis=0) for s in flashing]
    assert len(colors) == 2
    assert float(np.abs(colors[0] - colors[1]).sum()) > 150


def test_devices_flash_whole_but_across_cuts_through_them() -> None:
    def spread(layout: str) -> float:
        effect = sections_effect(sections=3, layout=layout)
        pixels = frame(effect, BEAT)
        return max(float(np.ptp(pixels[STAGE == d].max(axis=1))) for d in range(6))

    assert spread("Devices") < 1
    assert spread("Across") > 100


def test_nothing_is_lit_between_the_flashes() -> None:
    # By default: no ghost of the sections, no gradient flowing behind them
    config = RoomSections.config_model().model_validate({})
    assert config.flow == 0.0 and config.fluid_every == 0
    effect = unglowed(make(RoomSections, COUNT))
    run(effect, 1.0, PLAYING)
    frame(effect, BEAT)
    # Once the flashes are over the room is dark, not dim
    pixels = run(effect, 0.6, PLAYING)
    assert pixels.max() == 0
    # And while one section flashes the others are as dark
    flash = frame(effect, BEAT)
    assert (flash.max(axis=1) == 0).sum() > 0.3 * COUNT


def edges_over(effect: RoomSections, bars: int, move_every: int) -> list[np.ndarray]:
    """The section of each LED at the end of each bar, the music going with a kick a beat."""
    frame(effect, SILENCE)
    seen = []
    for beat in range(bars * 4):
        for index in range(30):
            frame(effect, BEAT if index == 0 else PLAYING)
        if beat % 4 == 3:
            seen.append(effect._section.copy())
    return seen


def test_the_sections_keep_their_places_when_told_not_to_move() -> None:
    effect = make(RoomSections, COUNT, move="Never", move_every=1)
    seen = edges_over(effect, 6, 1)
    assert all(np.array_equal(seen[0], other) for other in seen)


def test_the_sections_jump_to_new_places_every_few_bars() -> None:
    effect = make(RoomSections, COUNT, move="Jump", move_every=2)
    seen = edges_over(effect, 8, 2)
    # They stay put for the bars between two moves and change at each move
    assert np.array_equal(seen[0], seen[1])
    assert np.array_equal(seen[2], seen[3])
    assert not np.array_equal(seen[1], seen[2])
    assert not np.array_equal(seen[3], seen[4])
    # Every move cuts the room into the same number of sections, of different widths
    for section in seen:
        assert section.min() >= 0 and section.max() <= 3
    widths = {tuple(np.bincount(section, minlength=4)) for section in seen}
    assert len(widths) > 1


def test_the_sections_slide_to_their_new_places_instead_of_jumping() -> None:
    effect = make(RoomSections, COUNT, move="Slide", move_every=2)
    frame(effect, SILENCE)
    sections = [frame_sections(effect, index) for index in range(16 * 30)]
    steps = [int((a != b).sum()) for a, b in itertools.pairwise(sections)]
    # Never more than a small share of the LEDs change section in a frame ...
    assert max(steps) < 0.15 * COUNT
    # ... and over the time the sections have moved
    assert not np.array_equal(sections[0], sections[-1])
    assert sum(steps) > 0.05 * COUNT


def frame_sections(effect: RoomSections, index: int) -> np.ndarray:
    frame(effect, BEAT if index % 30 == 0 else PLAYING)
    return effect._section.copy()


def test_a_flash_stays_where_it_began_when_the_sections_move() -> None:
    effect = sections_effect(move="Jump", move_every=1, flash_length=0.8)
    first = frame(effect, BEAT)
    lit = first.max(axis=1) > 150
    assert 0 < lit.sum() < COUNT
    placed = effect._section.copy()
    # A bar goes by: the sections jump to new places while the flash holds
    effect.cycle += 4.0
    for _ in range(12):
        pixels = frame(effect, PLAYING)
        # The LEDs it lit stay lit, and no others take over
        assert (pixels.max(axis=1)[lit] > 150).all()
        assert (pixels.max(axis=1)[~lit] == 0).all()
    assert not np.array_equal(effect._section, placed)


def test_the_mixed_layout_changes_the_direction_of_the_cut_at_each_move() -> None:
    effect = make(
        RoomSections, COUNT, layout="Mixed", move="Never", move_every=1, sections=4
    )
    seen = edges_over(effect, 3, 1)
    across = np.argsort(effect.x, kind="stable")
    along = np.argsort(effect.path, kind="stable")
    # The first cut is across the room, the next along the chain of devices
    assert (np.diff(seen[0][across]) >= 0).all()
    assert (np.diff(seen[1][along]) >= 0).all()
    assert not (np.diff(seen[1][across]) >= 0).all()
    # Then by devices: each is whole
    for device in range(6):
        assert len(np.unique(seen[2][STAGE == device])) == 1


# The variants of Room Sections


def fixed(cls: type[RoomEffect], **config: object) -> RoomEffect:
    """The effect on plain white with its sections where they begin, the music going."""
    if "move" in cls.config_model().model_fields:
        config = {"move": "Never", **config}
    effect = unglowed(plain(make(cls, COUNT, **config)))
    run(effect, 2.0, PLAYING)
    return effect


def per_section(effect: RoomEffect, pixels: np.ndarray) -> list[float]:
    return [
        float(pixels[effect._section == s].max(axis=1).mean())
        for s in range(effect._count)
    ]


def test_the_strobe_zones_blink_in_opposite_phase_while_the_music_is_struck() -> None:
    effect = fixed(RoomStrobeZones, sections=4, groups="Alternate", hold=0.4)
    frames = [
        per_section(effect, frame(effect, BEAT if i == 0 else PLAYING))
        for i in range(20)
    ]
    even = np.array([f[0] + f[2] for f in frames])
    odd = np.array([f[1] + f[3] for f in frames])
    # Every other zone is lit while the others are dark, and then the other way round
    assert not ((even > 150) & (odd > 150)).any()
    assert (even > 150).any() and (odd > 150).any()
    # All the zones at once when they are told to blink together
    together = fixed(RoomStrobeZones, sections=4, groups="Together", hold=0.4)
    rows = [
        per_section(together, frame(together, BEAT if i == 0 else PLAYING))
        for i in range(20)
    ]
    assert all(np.ptp(row) < 1 for row in rows)
    # The strobing stops a moment after the last hit
    for _ in range(40):
        last = frame(effect, PLAYING)
    assert last.max() == 0


def test_the_panels_are_cells_of_the_sections_and_the_rows_of_the_room() -> None:
    effect = fixed(RoomPanels, sections=4, rows=3, density=1.0)
    everything = frame(effect, BEAT)
    assert (everything.max(axis=1) > 150).all()
    # A share of the panels flash, and each is lit whole
    effect = fixed(RoomPanels, sections=4, rows=3, density=0.4)
    pixels = frame(effect, BEAT)
    lit = pixels.max(axis=1) > 150
    assert 0 < lit.sum() < COUNT
    row = np.minimum((effect._places["Up"] * 3).astype(int), 2)
    cell = effect._section * 3 + row
    for panel in np.unique(cell):
        assert len(np.unique(lit[cell == panel])) == 1, panel


@pytest.mark.parametrize(
    ("way", "order"),
    [("Forward", [0, 1, 2, 3]), ("Backward", [3, 2, 1, 0]), ("Outward", [1, 2, 0, 3])],
)
def test_the_cascade_runs_through_the_sections_one_after_another(
    way: str, order: list[int]
) -> None:
    effect = fixed(RoomCascade, sections=4, way=way, delay=0.1, flash_length=0.8)
    first = {}
    for index in range(40):
        for s, level in enumerate(
            per_section(effect, frame(effect, BEAT if index == 0 else PLAYING))
        ):
            if level > 150:
                first.setdefault(s, index)
    ranked = sorted(first, key=lambda s: (first[s], s))
    assert ranked == order
    # A tenth of a second between the steps
    steps = sorted(set(first.values()))
    assert 5 <= steps[1] - steps[0] <= 7


def test_the_cascade_alternates_its_direction_hit_after_hit() -> None:
    effect = fixed(
        RoomCascade, sections=4, way="Alternate", delay=0.1, flash_length=0.3
    )

    def starts() -> dict[int, int]:
        first = {}
        run(effect, 0.8, PLAYING)
        for index in range(30):
            for s, level in enumerate(
                per_section(effect, frame(effect, BEAT if index == 0 else PLAYING))
            ):
                if level > 150:
                    first.setdefault(s, index)
        return first

    one, other = starts(), starts()
    assert (one[0] < one[3]) != (other[0] < other[3])


def test_the_mirror_flashes_pairs_of_sections_the_same_distance_from_the_middle() -> (
    None
):
    effect = fixed(RoomMirrorSections, sections=6, way="Out", move="Never")
    effect = unglowed(
        make(RoomMirrorSections, COUNT, sections=6, way="Out", move="Never")
    )
    run(effect, 2.0, PLAYING)
    seen = []
    for _ in range(4):
        pixels = frame(effect, BEAT)
        lit = [s for s, level in enumerate(per_section(effect, pixels)) if level > 100]
        colors = [pixels[effect._section == s].mean(axis=0) for s in lit]
        seen.append((lit, colors))
        run(effect, 0.5, PLAYING)
    # From the middle outwards, over and over, each pair together and in one color
    cycle = [[2, 3], [1, 4], [0, 5]]
    first = cycle.index(seen[0][0])
    assert [lit for lit, _ in seen] == [cycle[(first + k) % 3] for k in range(4)]
    for _, colors in seen:
        assert np.allclose(colors[0], colors[1])


@pytest.mark.parametrize(("band", "lit_side"), [(0, "first"), (2, "last")])
def test_the_spectrum_blocks_light_where_their_part_of_the_spectrum_is(
    band: int, lit_side: str
) -> None:
    effect = unglowed(plain(make(RoomSpectrumBlocks, COUNT, sections=8, move="Never")))
    pixels = run(effect, 1.0, band_only(band))
    levels = per_section(effect, pixels)
    low, high = np.mean(levels[:2]), np.mean(levels[-2:])
    if lit_side == "first":
        assert low > 150 and high < 20
    else:
        assert high > 150 and low < 20


def test_the_spectrum_threshold_decides_how_loud_a_part_must_be() -> None:
    def lit(threshold: float) -> int:
        effect = unglowed(
            plain(
                make(
                    RoomSpectrumBlocks,
                    COUNT,
                    sections=8,
                    move="Never",
                    threshold=threshold,
                )
            )
        )
        # Every band has been at its loudest, then the bass stays there and the others fall
        run(effect, 1.0, FakeAudio(lows=1.0, mids=1.0, highs=1.0))
        pixels = run(effect, 0.5, FakeAudio(lows=1.0, mids=0.6, highs=0.2))
        return sum(level > 100 for level in per_section(effect, pixels))

    assert lit(0.2) > lit(0.5) > lit(0.8)


def test_the_swatches_show_the_dark_lines_between_them_and_change_color_on_a_hit() -> (
    None
):
    def dark(gap: float) -> int:
        effect = unglowed(make(RoomSwatches, COUNT, sections=4, move="Never", gap=gap))
        pixels = run(effect, 1.0, PLAYING)
        return int((pixels.max(axis=1) == 0).sum())

    assert dark(0.0) == 0
    assert dark(0.4) > 0.03 * COUNT
    effect = unglowed(
        make(
            RoomSwatches, COUNT, sections=4, move="Never", gap=0.0, blink=0.1, swap=1.0
        )
    )
    run(effect, 1.0, PLAYING)
    before = [effect._shown[s].copy() for s in range(4)]
    dark_now = frame(effect, BEAT)
    # Every swatch goes dark for an instant ...
    assert dark_now.max() == 0
    run(effect, 0.3, PLAYING)
    # ... and comes back in a new color
    assert all(not np.allclose(before[s], effect._shown[s]) for s in range(4))


def test_the_duel_sets_the_bass_against_the_mids_and_the_treble() -> None:
    effect = unglowed(
        plain(make(RoomDuel, COUNT, sections=4, teams="Halves", move="Never"))
    )
    run(effect, 1.0, PLAYING)
    bass = per_section(
        effect, frame(effect, FakeAudio(beat=True, lows=1.0, mids=0.5, highs=0.5))
    )
    assert bass[0] > 150 and bass[1] > 150 and bass[2] < 20 and bass[3] < 20
    # Then the music goes quiet and the treble strikes alone
    run(effect, 0.5, SILENCE)
    treble = per_section(
        effect, frame(effect, FakeAudio(lows=0.0, mids=0.5, highs=1.0))
    )
    assert treble[2] > 150 and treble[3] > 150 and treble[0] < 20 and treble[1] < 20
    # Every other section for a team when they are interleaved
    woven = unglowed(
        plain(make(RoomDuel, COUNT, sections=4, teams="Interleaved", move="Never"))
    )
    run(woven, 1.0, PLAYING)
    levels = per_section(
        woven, frame(woven, FakeAudio(beat=True, lows=1.0, mids=0.5, highs=0.5))
    )
    assert [level > 150 for level in levels] == [True, False, True, False]


def test_the_accordion_swings_its_edges_and_flashes_the_wide_sections() -> None:
    effect = unglowed(plain(make(RoomAccordion, COUNT, sections=4, swing=0.8)))
    run(effect, 2.0, PLAYING)

    def widths(cycle: float) -> np.ndarray:
        effect.cycle = cycle
        edges = effect.edges_now(4, 0)
        return np.diff(np.concatenate(([0.0], edges, [1.0])))

    # The edges swing every beat: the even sections wide, then the odd ones
    one, next_beat = widths(8.0), widths(9.0)
    assert one[0] > one[1] and one[2] > one[3]
    assert next_beat[1] > next_beat[0] and next_beat[3] > next_beat[2]
    # The wide ones flash on a hit
    effect.cycle = 8.0
    levels = per_section(effect, frame(effect, BEAT))
    assert levels[0] > 150 and levels[2] > 150 and levels[1] < 20 and levels[3] < 20


def test_the_staircase_climbs_a_step_a_beat_and_starts_again_each_bar() -> None:
    effect = fixed(RoomStaircase, sections=4)
    counts = []
    for beat in range(8):
        effect.cycle = beat + 0.5
        counts.append(
            sum(level > 100 for level in per_section(effect, frame(effect, PLAYING)))
        )
    assert counts == [1, 2, 3, 4, 1, 2, 3, 4]
    # From the other end when it is told to climb down
    down = fixed(RoomStaircase, sections=4, climb="Down")
    down.cycle = 0.5
    levels = per_section(down, frame(down, PLAYING))
    assert [level > 100 for level in levels] == [False, False, False, True]


def test_the_shards_are_narrow_slivers_at_places_of_their_own() -> None:
    def lit(**config: object) -> np.ndarray:
        effect = fixed(RoomShards, **config)
        return frame(effect, BEAT).max(axis=1) > 150

    narrow, wide = lit(shards=3, width=0.04), lit(shards=3, width=0.3)
    assert 0 < narrow.sum() < 0.3 * COUNT
    assert wide.sum() > narrow.sum()
    # More shards light more of the room
    assert lit(shards=10, width=0.1).sum() > lit(shards=1, width=0.1).sum()
    # And not the same places every time
    effect = fixed(RoomShards, shards=2, width=0.05)
    first = frame(effect, BEAT).max(axis=1) > 150
    run(effect, 0.5, PLAYING)
    assert not np.array_equal(first, frame(effect, BEAT).max(axis=1) > 150)


def test_the_cutouts_are_dark_blocks_in_a_lit_room() -> None:
    effect = unglowed(
        plain(make(RoomCutouts, COUNT, sections=4, move="Never", lit=0.8))
    )
    quiet = run(effect, 1.0, PLAYING)
    assert (quiet.max(axis=1) > 100).all()
    cut = frame(effect, BEAT)
    levels = per_section(effect, cut)
    # Every other section is cut out, black against the lit rest
    assert sorted(level < 5 for level in levels) == [False, False, True, True]
    run(effect, 0.5, PLAYING)
    assert (frame(effect, PLAYING).max(axis=1) > 100).all()
    # The room is as bright as it is told to be
    dim = unglowed(plain(make(RoomCutouts, COUNT, sections=4, move="Never", lit=0.3)))
    assert run(dim, 1.0, PLAYING).mean() < 0.6 * quiet.mean()


def test_the_level_blocks_grow_with_the_volume_and_fall_a_step_at_a_time() -> None:
    effect = unglowed(
        plain(make(RoomLevelBlocks, COUNT, sections=8, move="Never", fall=0.2))
    )
    loud = run(effect, 1.0, band_only(LOW, 1.0))
    full = sum(level > 100 for level in per_section(effect, loud))
    # Quieter: it comes down one step every fall, not at once
    steps = []
    for _ in range(40):
        pixels = frame(effect, band_only(LOW, 0.05))
        steps.append(sum(level > 100 for level in per_section(effect, pixels)))
    assert full >= 7 and steps[-1] < full
    drops = np.diff(steps)
    assert (drops <= 0).all() and (drops >= -1).all() and (drops == -1).sum() >= 2
    # ... a step every 0.2 s: twelve frames apart
    assert (np.diff(np.flatnonzero(drops == -1)) >= 11).all()
    # It grows from the middle when it is told to: the middle ones are the last to go
    middle = unglowed(
        plain(
            make(
                RoomLevelBlocks,
                COUNT,
                sections=8,
                move="Never",
                grow="Center",
                fall=0.03,
            )
        )
    )
    run(middle, 1.0, band_only(LOW, 1.0))
    levels = per_section(middle, run(middle, 0.5, band_only(LOW, 0.4)))
    lit = [level > 100 for level in levels]
    assert 0 < sum(lit) < 8 and lit[3] and lit[4] and not lit[0] and not lit[7]


def test_the_subdivide_halves_the_sections_every_bar() -> None:
    effect = unglowed(plain(make(RoomSubdivide, COUNT, levels=4)))
    run(effect, 1.0, PLAYING)
    counts, lit_shares = [], []
    for bar in range(5):
        effect.cycle = bar * 4 + 0.5
        pixels = frame(effect, BEAT)
        counts.append(effect._count)
        lit_shares.append(float((pixels.max(axis=1) > 150).mean()))
        run(effect, 0.5, PLAYING)
    assert counts == [1, 2, 4, 8, 1]
    # Whole at the start, then cut finer and finer
    assert lit_shares[0] == 1.0 and 0.3 < lit_shares[1] < 0.7


def test_the_beacons_blink_one_set_a_few_times_and_then_the_other() -> None:
    effect = fixed(RoomBeacons, sections=4, blinks=2, flash_length=0.15, pause=0.05)
    first, second = [], []
    for index in range(70):
        levels = per_section(effect, frame(effect, BEAT if index == 0 else PLAYING))
        first.append(levels[0] > 100 or levels[2] > 100)
        second.append(levels[1] > 100 or levels[3] > 100)
    first, second = np.array(first), np.array(second)
    blinks_a = int((np.diff(first.astype(int)) == 1).sum() + first[0])
    blinks_b = int((np.diff(second.astype(int)) == 1).sum() + second[0])
    assert (blinks_a, blinks_b) == (2, 2)
    # The first set is done before the second begins
    assert np.flatnonzero(first).max() < np.flatnonzero(second).min()


def test_the_pointer_sits_where_the_weight_of_the_music_is() -> None:
    def where(effect: RoomEffect, audio: FakeAudio) -> list[int]:
        pixels = run(effect, 2.0, audio)
        return [s for s, level in enumerate(per_section(effect, pixels)) if level > 100]

    effect = fixed(RoomPointer, sections=8)
    # Every band has been at its loudest; then the bass alone, or the treble alone
    assert where(effect, band_only(LOW)) == [0]
    assert where(effect, band_only(HIGH)) == [7]
    # It lights as many neighbours as it is told to
    wide = fixed(RoomPointer, sections=8, spread=3)
    assert len(where(wide, band_only(HIGH))) == 3


# The speed setting

# What moves with the music more than with time: the picture changes on the hits
AUDIO_DRIVEN = {RoomDrop, RoomMosaic, RoomMeteors, RoomGlitch, RoomSpectrumBlocks}
# ... and one whose strobe is already faster than the frames at a high speed
AUDIO_DRIVEN |= {RoomStrobeZones}
# ... and one whose motion is mostly the changes between the effects it plays, which come with
# the song (it hands its speed to each of them: see its own tests)
AUDIO_DRIVEN |= {RoomAutopilot}
# ... and one that moves with the phases of the song, a drop, a build-up (see its own tests)
AUDIO_DRIVEN |= {RoomBuildDrop}


@pytest.mark.parametrize("cls", ROOM_EFFECTS, ids=lambda cls: cls.__name__)
def test_every_room_effect_has_a_speed_slider(cls: type[RoomEffect]) -> None:
    field = cls.config_model().model_fields["speed"]
    assert field.default == 1.0
    assert (
        next(m.ge for m in field.metadata if hasattr(m, "ge")),
        next(m.le for m in field.metadata if hasattr(m, "le")),
    ) == (0.2, 4.0)
    assert make(cls, COUNT, speed=2.5).config.speed == 2.5


@pytest.mark.parametrize(
    "cls",
    [cls for cls in ROOM_EFFECTS if cls not in AUDIO_DRIVEN],
    ids=lambda cls: cls.__name__,
)
def test_the_speed_setting_makes_every_room_effect_move_faster(
    cls: type[RoomEffect],
) -> None:
    def motion(speed: float) -> float:
        _, played = play(cls, 4.0, speed=speed)
        return float(np.abs(np.diff(played, axis=0)).mean())

    assert motion(4.0) > 1.3 * motion(0.5)


@pytest.mark.parametrize("speed", [0.25, 0.5, 1.0, 2.0, 4.0])
def test_the_beat_clock_gains_as_many_beats_as_the_speed_says(speed: float) -> None:
    effect = make(RoomSequencer, COUNT, speed=speed)
    kicks = 0
    for index in range(20 * FPS):
        kick = index % 30 == 0
        kicks += kick
        frame(effect, FakeAudio(beat=kick, lows=0.9 if kick else 0.5))
    # Still locked on the kicks: a multiple of the speed at each one
    assert effect.cycle == pytest.approx(kicks * speed, rel=0.08)


def test_the_speed_does_not_change_how_the_music_is_followed() -> None:
    def heard(speed: float) -> tuple[list[float], float]:
        effect = make(RoomGlitch, COUNT, speed=speed)
        for index in range(30):
            frame(effect, KICK if index == 10 else TREBLE)
        return effect.mood.tolist(), effect.energy

    assert heard(0.25) == heard(4.0)


def test_the_speed_quickens_what_room_drop_draws_in_a_breakdown() -> None:
    def pulse(speed: float) -> float:
        effect = make(RoomDrop, COUNT, speed=speed)
        play_groove(effect, 6.0)
        before = effect._pulse
        hold(effect, 2.0, BREAKDOWN)
        assert effect.state == BREAK
        return effect._pulse - before

    # The RAM beats twice as often at twice the speed (the breakdown itself lasts as long)
    assert pulse(2.0) == pytest.approx(2 * pulse(1.0), rel=0.15)


def test_the_sequencer_plays_a_new_pattern_each_bar() -> None:
    patterns = beats_then(plain(make(RoomSequencer, COUNT)), 9)
    assert patterns[:5] == [0, 0, 0, 0, 1]
    assert patterns[-1] == 2
    slower = plain(make(RoomSequencer, COUNT, bars_per_pattern=2))
    assert beats_then(slower, 9)[-1] == 1


def test_the_sequencer_never_stays_stuck_on_a_pattern_when_the_beats_stop() -> None:
    # Seven bars bring the sparkle pattern, which used to flicker on for ever once no
    # more beats were heard even though the music went on
    effect = plain(make(RoomSequencer, COUNT))
    patterns = beats_then(effect, 28 + 2, seconds=20.0)
    assert patterns[28] == 7
    music = patterns[30:]
    assert set(music) == set(range(8))
    # It stays on the sparkle for a bar at most, not for ever
    longest = max(
        len(run_) for run_ in np.split(music, np.flatnonzero(np.diff(music)) + 1)
    )
    assert longest <= 2.5 * 4 * 30


def test_the_sequencer_stops_when_the_music_stops_and_goes_on_when_it_comes_back() -> (
    None
):
    effect = plain(make(RoomSequencer, COUNT))
    beats_then(effect, 6)
    playing = np.array([frame(effect, PLAYING).copy() for _ in range(FPS)])
    assert playing.max() > 150
    # The pattern fades to the faint glow and then nothing moves at all, however long
    for _ in range(3 * FPS):
        frame(effect, SILENCE)
    pattern = effect._pattern
    quiet = np.array([frame(effect, SILENCE).copy() for _ in range(20 * FPS)])
    assert quiet.max() < 0.08 * 255
    assert np.abs(np.diff(quiet, axis=0)).max() < 0.5
    assert effect._pattern == pattern
    # The music comes back and the show picks up from there
    after = np.array(
        [frame(effect, BEAT if i == 0 else PLAYING).copy() for i in range(30)]
    )
    assert after.max() > 150


def test_the_sequencers_sparkle_is_flecks_that_fade_not_noise_redrawn_each_frame() -> (
    None
):
    effect = plain(make(RoomSequencer, COUNT))
    beats_then(effect, 28 + 1)
    assert effect._pattern == 7
    frames = np.array([frame(effect, PLAYING).copy() for _ in range(20)])
    # A fleck lit in one frame is still glowing in the next: frames resemble each other
    corr = np.corrcoef(frames[:-1].ravel(), frames[1:].ravel())[0, 1]
    assert corr > 0.5


def test_the_drums_break_the_room_with_glitches() -> None:
    effect = plain(make(RoomGlitch, COUNT))
    most = 0
    for index in range(80):
        audio = QUIET_HIT if index % 6 == 0 else SILENCE
        frame(effect, audio)
        most = max(most, len(effect._glitches))
    assert most > 0
    run(effect, 1.0, SILENCE)
    assert len(effect._glitches) <= 1


# The VJ and glitch style ones


BEAT = FakeAudio(beat=True, lows=0.5, mids=0.5, highs=0.5)

# The effects that do something different for each band of the music
BAND_EFFECTS = [
    RoomSequencer,
    RoomGlitch,
    RoomMosaic,
    RoomChromatic,
    RoomShuffle,
    RoomFuse,
    RoomBeatRepeat,
]


def test_the_marquee_runs_the_neighbouring_devices_in_opposite_ways() -> None:
    effect = plain(make(RoomMarquee, COUNT, spacing=4))

    def lag(before: np.ndarray, after: np.ndarray) -> int:
        shifts = range(-3, 4)
        return max(shifts, key=lambda k: float((before * np.roll(after, -k)).sum()))

    keyboard_before = frame(effect, SILENCE)[STAGE == 0, 0].copy()
    mat_before = frame(effect, SILENCE)[STAGE == 1, 0].copy()
    run(effect, 0.1, SILENCE)
    pixels = frame(effect, SILENCE)
    keyboard_after, mat_after = pixels[STAGE == 0, 0], pixels[STAGE == 1, 0]
    assert lag(keyboard_before, keyboard_after) * lag(mat_before, mat_after) <= 0


def test_the_loading_bar_fills_from_the_keyboard_to_the_wall_then_strobes() -> None:
    effect = plain(make(RoomLoading, COUNT))
    early = run(effect, 1.0, PLAYING)
    # A tick marks the end of each device from the start; the bar itself has only just begun
    assert early[STAGE == 0].max() > 100
    assert early[WALL].mean() < 20
    later = run(effect, 3.0, PLAYING)
    assert later[WALL].mean() > 40
    # Once full (eight beats, then two of strobes) the room alternates bright and dim
    strobing = [float(frame(effect, PLAYING).sum()) for _ in range(int(1.2 * FPS))][
        -20:
    ]
    assert max(strobing) > 1.4 * min(strobing)


def test_the_lasers_cut_in_and_out_with_the_beat() -> None:
    effect = plain(make(RoomLasers, COUNT))
    lit, dark = [], []
    for index in range(2 * FPS):
        pixels = frame(effect, song(index))
        (lit if effect.beat_phase < 0.7 else dark).append(float(pixels.mean()))
    assert np.mean(lit) > 2 * np.mean(dark)


# A different effect for each band of the music

LOW, MID, HIGH = 0, 1, 2
BAND_NAMES = ("the bass", "the mids", "the treble")


def unglowed(effect: RoomEffect) -> RoomEffect:
    """The effect showing all it draws whatever the music, for the tests that look at its
    picture and not at how much of it the room shows."""
    vars(effect)["glow"] = lambda: 1.0
    return effect


def band_only(band: int, level: float = 1.0) -> FakeAudio:
    values = [0.0, 0.0, 0.0]
    values[band] = level
    return FakeAudio(lows=values[0], mids=values[1], highs=values[2])


def played_on(cls: type[RoomEffect], band: int, seconds: float = 4.0, **config: object):
    """The frames of an effect over music made of one band only, struck four times a second."""
    effect = make(cls, COUNT, **config)
    frames = [
        frame(effect, band_only(band) if index % 15 < 6 else SILENCE).copy()
        for index in range(int(seconds * FPS))
    ]
    return effect, np.array(frames)


def strike(effect: RoomEffect, band: int, quiet: int = 20) -> np.ndarray:
    """A moment of quiet, then one hit of a band: the frame of the hit."""
    for _ in range(quiet):
        frame(effect, SILENCE)
    return frame(effect, band_only(band)).copy()


def test_a_band_is_struck_only_by_its_own_part_of_the_music() -> None:
    for band in (LOW, MID, HIGH):
        effect = make(RoomMosaic, COUNT)
        struck = np.zeros(3, dtype=int)
        for index in range(120):
            frame(effect, band_only(band) if index % 15 < 6 else SILENCE)
            struck += effect.hits
        assert struck[band] >= 6, BAND_NAMES[band]
        assert struck.sum() == struck[band], BAND_NAMES[band]


def test_a_hit_pulses_and_fades_at_the_pace_of_its_band() -> None:
    effect = make(RoomMosaic, COUNT)
    for _ in range(20):
        frame(effect, SILENCE)
    # All three bands are struck at once
    frame(effect, FakeAudio(lows=1.0, mids=1.0, highs=1.0))
    assert effect.hits.all()
    assert effect.pulse.tolist() == [1.0, 1.0, 1.0]
    for _ in range(6):
        frame(effect, SILENCE)
    # The bass lingers, the treble has blinked out
    assert effect.pulse[LOW] > effect.pulse[MID] > effect.pulse[HIGH]


def test_each_led_belongs_to_the_band_its_device_answers_to() -> None:
    effect = make(RoomMosaic, COUNT)
    assert np.bincount(effect.zone).tolist() == [222, 40, 150]
    assert (effect.zone[WALL] == LOW).all()
    assert (effect.zone[STAGE == 4] == MID).all()
    assert (effect.zone[STAGE == 0] == HIGH).all()
    # Any other strip is cut in thirds: the treble first, the bass last
    strip = make(RoomMosaic, 300)
    assert np.bincount(strip.zone).tolist() == [100, 100, 100]
    assert strip.zone[0] == HIGH
    assert strip.zone[-1] == LOW
    assert strip.zone_local[:100].max() == pytest.approx(1.0, abs=0.02)


@pytest.mark.parametrize("cls", BAND_EFFECTS, ids=lambda cls: cls.__name__)
def test_the_music_makes_a_different_effect_for_each_band(
    cls: type[RoomEffect],
) -> None:
    runs = [played_on(cls, band)[1] for band in (LOW, MID, HIGH)]
    for first, second in ((LOW, MID), (LOW, HIGH), (MID, HIGH)):
        gap = float(np.abs(runs[first] - runs[second]).mean())
        assert gap > 5, (
            f"{BAND_NAMES[first]} and {BAND_NAMES[second]} look alike ({gap:.1f})"
        )
        assert not np.array_equal(runs[first], runs[second])


# What each of them does for each band

PC_LEDS = (STAGE == 2) | (STAGE == 3)
DESK_LEDS = (STAGE == 0) | (STAGE == 1)


def lit_height(frames: np.ndarray) -> float:
    """Where up the room an effect shows light, weighted by how bright it is."""
    # Not counting the faint light every LED has
    weight = np.clip(frames.max(axis=2) - 5, 0, None).sum(axis=0)
    return float((weight * ROOM.height).sum() / weight.sum())


def test_the_mosaic_changes_the_big_tiles_for_the_bass_and_few_small_ones_for_the_treble() -> (
    None
):
    for band, share in ((LOW, (0.95, 1.0)), (MID, (0.25, 0.55)), (HIGH, (0.2, 0.4))):
        effect = make(RoomMosaic, COUNT)
        before = [hue.copy() for hue in effect._hue]
        strike(effect, band)
        changed = [
            float((now != old).mean())
            for now, old in zip(effect._hue, before, strict=True)
        ]
        # Each band changes the colors of its own layer of tiles, and no other
        assert share[0] <= changed[band] <= share[1], BAND_NAMES[band]
        assert [c for layer, c in enumerate(changed) if layer != band] == [0.0, 0.0]
    # The layers are tiles of three sizes, the bass's the biggest
    sizes = [int(tile.max()) + 1 for tile in make(RoomMosaic, COUNT)._tile]
    assert sizes[LOW] < sizes[MID] < sizes[HIGH]


def test_the_chromatic_pulls_the_red_out_for_the_bass_and_the_blue_for_the_treble() -> (
    None
):
    def fringe(pixels: np.ndarray, channel: int) -> float:
        others = [c for c in range(3) if c != channel]
        return float(np.abs(pixels[:, channel] - pixels[:, others].mean(axis=1)).mean())

    bass = strike(plain(make(RoomChromatic, COUNT)), LOW)
    assert fringe(bass, 0) > fringe(bass, 2) + 3
    treble = strike(plain(make(RoomChromatic, COUNT)), HIGH)
    assert fringe(treble, 2) > fringe(treble, 0) + 0.3
    calm = frame(plain(make(RoomChromatic, COUNT)), SILENCE)
    assert fringe(calm, 0) == pytest.approx(0, abs=0.5)


def test_the_shuffle_swaps_devices_for_the_bass_rolls_one_for_the_mids_and_swaps_leds_for_the_treble() -> (
    None
):
    bass = make(RoomShuffle, COUNT)
    strike(bass, LOW)
    assert (bass._device != np.arange(6)).sum() == 2
    assert not bass._roll.any()
    mids = make(RoomShuffle, COUNT)
    strike(mids, MID)
    assert (mids._roll != 0).sum() == 1
    assert (mids._device == np.arange(6)).all()
    treble = make(RoomShuffle, COUNT)
    strike(treble, HIGH)
    assert 2 <= (treble._led != np.arange(COUNT)).sum() <= 16
    assert (treble._device == np.arange(6)).all()


def test_the_fuse_thumps_for_the_bass_crackles_for_the_mids_and_throws_sparks_for_the_treble() -> (
    None
):
    effect = make(RoomFuse, COUNT)
    strike(effect, LOW)
    assert effect._thump < 0.05
    assert not effect._flying.any()
    effect = make(RoomFuse, COUNT)
    effect.cycle = 3.0
    strike(effect, HIGH)
    assert effect._flying.sum() > 5
    # It goes off at the end of the fuse
    boom = make(RoomFuse, COUNT)
    boom.cycle = 8.1
    assert frame(boom, PLAYING).mean() > 50


def test_the_beat_repeat_loops_a_long_stretch_for_the_bass_and_a_stutter_for_the_treble() -> (
    None
):
    # The frames each band catches, and how many frames it loops them for
    loops = {LOW: (30, 60), MID: (12, 30), HIGH: (3, 15)}
    for band, (caught, held) in loops.items():
        effect = unglowed(make(RoomBeatRepeat, COUNT))
        strike(effect, band, quiet=40)
        looped = np.array([frame(effect, SILENCE).copy() for _ in range(40)])
        checked = min(held, 40) - caught - 1
        assert checked > 3
        assert np.array_equal(looped[:checked], looped[caught : caught + checked]), (
            BAND_NAMES[band]
        )


def test_the_sequencer_accents_each_band_in_its_own_way() -> None:
    effect = plain(make(RoomSequencer, COUNT))
    strike(effect, LOW)
    assert effect._ring < 0.05
    effect = plain(make(RoomSequencer, COUNT))
    strike(effect, MID)
    assert effect._sweep < 0.05
    effect = plain(make(RoomSequencer, COUNT))
    strike(effect, HIGH)
    assert 0.15 < float((effect._flecks > 0.3).mean()) < 0.45


def test_the_glitch_breaks_big_blocks_for_the_bass_medium_ones_for_the_mids_and_tiny_ones_for_the_treble() -> (
    None
):
    def broken(band: int) -> list:
        effect = plain(make(RoomGlitch, COUNT))
        for _ in range(20):
            frame(effect, SILENCE)
        before = list(effect._glitches)
        frame(effect, band_only(band))
        return [g for g in effect._glitches if not any(g is old for old in before)]

    runs = [(0, 134), (134, 150), (150, 198), (198, 222), (222, 262), (262, 412)]
    bass = [g for g in broken(LOW) if g.kind in ("freeze", "neon")]
    assert any((g.first, g.last) in runs for g in bass)
    mids = [g for g in broken(MID) if g.kind in ("split", "neon")]
    assert mids
    assert all(COUNT // 40 <= g.last - g.first <= COUNT // 10 for g in mids)
    treble = [g for g in broken(HIGH) if g.kind == "noise"]
    assert len(treble) >= 5
    assert all(g.last - g.first <= 8 for g in treble)
