"""Room Build Drop: the room climbing through a build-up, the gap, and the drop."""

from __future__ import annotations

import itertools

import numpy as np
import pytest
from numpy.typing import NDArray

from ledfx.effects.room_build_drop import RoomBuildDrop
from ledfx.effects.utils.structure import (
    BUILD,
    CALM,
    CUT,
    DROP,
    GROOVE,
    PAUSE,
    Structure,
)
from tests.test_custom_effects import FPS, FakeAudio, frame
from tests.test_room_effects import COUNT, ROOM, STAGE, WALL, make, plain

HEIGHT = ROOM.height


def groove(index: int) -> FakeAudio:
    return FakeAudio(
        beat=index % 30 == 0, lows=0.9 if index % 30 < 6 else 0.4, mids=0.5, highs=0.7
    )


BREAKDOWN = FakeAudio(lows=0.02, mids=0.4, highs=0.3)
SILENCE = FakeAudio(lows=0.0, mids=0.0, highs=0.0)


def climbing(seconds: float) -> FakeAudio:
    """The rest of the music rising, the bass still gone."""
    return FakeAudio(lows=0.02, mids=0.4 + 0.1 * seconds, highs=0.3 + 0.1 * seconds)


def kick(index: int) -> FakeAudio:
    return FakeAudio(beat=index % 30 == 0, lows=0.95, mids=0.7, highs=0.9)


def lit_height(pixels: NDArray[np.float64]) -> float:
    """How high up the room the lit part reaches: the height of the highest LED lit at
    least a quarter of white (treble glitter is far too rare to count)."""
    lit = pixels.max(axis=1) > 64
    return float(HEIGHT[lit].max()) if lit.any() else 0.0


def settled(**config: object) -> RoomBuildDrop:
    """An effect that has played eight seconds of groove."""
    effect = plain(make(RoomBuildDrop, COUNT, **config))
    for index in range(8 * FPS):
        frame(effect, groove(index))
    return effect


def hold(
    effect: RoomBuildDrop, seconds: float, audio: FakeAudio
) -> NDArray[np.float64]:
    pixels = frame(effect, audio)
    for _ in range(int(seconds * FPS) - 1):
        pixels = frame(effect, audio)
    return pixels


def build_up(effect: RoomBuildDrop, seconds: float) -> NDArray[np.float64]:
    pixels = frame(effect, BREAKDOWN)
    for index in range(int(seconds * FPS) - 1):
        pixels = frame(effect, climbing(index / FPS))
    return pixels


def test_the_groove_follows_the_music_over_the_whole_room() -> None:
    effect = settled()
    assert effect.structure.state == GROOVE
    pixels = frame(effect, groove(8 * FPS))
    assert 5 < pixels.mean() < 200
    for region in (STAGE == 0, STAGE == 2, STAGE == 4, WALL):
        assert pixels[region].max() > 30


def test_a_breakdown_lights_the_room_from_the_desk_up_as_the_tension_builds() -> None:
    effect = settled(strobe=False)
    early = hold(effect, 2.0, BREAKDOWN)
    assert effect.structure.state == PAUSE
    late = hold(effect, 5.0, BREAKDOWN)
    assert lit_height(late) > lit_height(early) + 0.2
    # The wall is the last to be lit, the mat and the keyboard the first
    assert early[WALL].max() < 30
    assert early[STAGE == 0].max() > 30
    # By the end the whole room is lit, the wall too
    top = hold(effect, 4.0, BREAKDOWN)
    assert effect.structure.tension == 1
    assert top[WALL].mean() > 60


def test_the_light_gets_brighter_as_it_climbs() -> None:
    effect = settled(strobe=False)
    early = hold(effect, 2.5, BREAKDOWN)
    late = hold(effect, 4.0, BREAKDOWN)
    # (the same part of the room, the desk, which was lit all along)
    desk = HEIGHT < 0.2
    assert late[desk].mean() > early[desk].mean()


def test_a_longer_build_climbs_slower() -> None:
    quick = settled(build_seconds=4.0, strobe=False)
    slow = settled(build_seconds=20.0, strobe=False)
    assert (
        lit_height(hold(quick, 4.0, BREAKDOWN))
        > lit_height(hold(slow, 4.0, BREAKDOWN)) + 0.3
    )


def test_the_end_of_a_build_strobes_and_the_strobe_can_be_turned_off() -> None:
    def flicker(strobe: bool) -> float:
        effect = settled(build_seconds=3.0, strobe=strobe)
        hold(effect, 5.0, BREAKDOWN)
        assert effect.structure.tension == 1
        seen = np.array(
            [frame(effect, BREAKDOWN)[HEIGHT < 0.2].mean() for _ in range(FPS)]
        )
        return float(seen.max() - seen.min())

    assert flicker(True) > 40
    assert flicker(False) < 10


def test_the_strobe_gets_faster_as_the_build_goes_on() -> None:
    def changes(skip: float) -> int:
        effect = settled(build_seconds=10.0)
        hold(effect, skip, BREAKDOWN)
        seen = [frame(effect, BREAKDOWN)[HEIGHT < 0.2].mean() > 100 for _ in range(FPS)]
        return sum(a != b for a, b in itertools.pairwise(seen))

    # Seven seconds in is 70% of the way, nine is 90%
    assert changes(9.0) > changes(7.0)


def test_the_gap_before_the_drop_cuts_everything_to_black() -> None:
    effect = settled()
    for index in range(6 * FPS):
        frame(effect, climbing(index / FPS))
    assert effect.structure.state == BUILD
    for _ in range(int(0.4 * FPS)):
        pixels = frame(effect, SILENCE)
    assert effect.structure.state == CUT
    assert pixels.max() == 0


def test_the_drop_whites_out_the_room_and_a_shock_leaves_the_pc() -> None:
    effect = settled()
    hold(effect, 5.0, BREAKDOWN)
    pixels = frame(effect, kick(0))
    assert effect.structure.state == DROP
    assert pixels.min() > 250
    # A moment later the shock has reached what is near the PC's middle, not the far keyboard
    later = hold(effect, 0.25, kick(1))
    near = effect._distance < 0.3
    far = effect._distance > 0.7
    assert later[near].mean() > later[far].mean()
    # And it settles back into the groove
    hold(effect, 2.5, groove(2))
    assert effect.structure.state == GROOVE


def test_the_speed_sends_the_shock_out_faster() -> None:
    def reached(speed: float) -> float:
        effect = settled(speed=speed)
        hold(effect, 5.0, BREAKDOWN)
        frame(effect, kick(0))
        later = hold(effect, 0.3, kick(1))
        return float(later.mean())

    # The shock has crossed more of the room, the white of the first flash long gone
    assert reached(3.0) != pytest.approx(reached(0.5), rel=0.05)


def test_the_groove_runs_a_wave_through_the_room_at_the_speed_set() -> None:
    def motion(speed: float) -> float:
        effect = settled(speed=speed)
        steady = FakeAudio(lows=0.6, mids=0.5, highs=0.5)
        frames = np.array([frame(effect, steady).copy() for _ in range(2 * FPS)])
        return float(np.abs(np.diff(frames, axis=0)).mean())

    assert motion(4.0) > 2 * motion(0.5)


def test_a_structure_heard_elsewhere_is_followed_and_not_listened_for() -> None:
    effect = plain(make(RoomBuildDrop, COUNT))
    shared = Structure()
    effect.borrow(shared)
    own = effect.structure
    assert own is shared
    # Told it is a drop, the room whites out whatever the music does
    shared.state, shared.since = DROP, 0.0
    pixels = frame(effect, BREAKDOWN)
    assert pixels.min() > 250
    # It does not feed what it hears to the structure it was lent
    assert shared.state == DROP
    shared.state = CALM
    frame(effect, kick(0))
    assert shared.state == CALM


def test_the_settings_reach_the_structure() -> None:
    effect = make(RoomBuildDrop, COUNT)
    assert effect.structure.sensitivity == 0.5
    effect.update_config({"sensitivity": 1.0, "build_seconds": 12.0})
    assert effect.structure.sensitivity == 1.0
    assert effect.structure.build_seconds == 12.0
    # ... but not one that was lent
    lent = Structure(sensitivity=0.2)
    effect.borrow(lent)
    effect.update_config({"sensitivity": 0.9})
    assert lent.sensitivity == 0.2


def test_it_is_dark_and_still_when_the_music_stops() -> None:
    effect = settled()
    quiet = np.array([frame(effect, SILENCE).copy() for _ in range(6 * FPS)])
    assert quiet[-3 * FPS :].max() < 0.08 * 255
