"""Room Autopilot: it hears what the song is doing and changes what the room shows."""

from __future__ import annotations

import itertools
import logging

import numpy as np
import pytest
from numpy.typing import NDArray

from ledfx.effects import Effect
from ledfx.effects.room_autopilot import (
    AUTO,
    AUTO_POOLS,
    CHOSEN,
    EFFECTS,
    GRADIENTS,
    NOT_PLAYED,
    RoomAutopilot,
)
from ledfx.effects.room_build_drop import RoomBuildDrop
from ledfx.effects.room_sections import RoomSections
from ledfx.effects.room_shards import RoomShards
from ledfx.effects.utils.room import RoomEffect
from ledfx.effects.utils.structure import BUILD, CALM, DROP, GROOVE, PAUSE, PHASES
from tests.test_custom_effects import FPS, FakeAudio, frame
from tests.test_room_effects import COUNT, make

SILENCE = FakeAudio(lows=0.0, mids=0.0, highs=0.0)
BAR = 2 * FPS


def quiet(i: int) -> FakeAudio:
    return FakeAudio(lows=0.05, mids=0.08, highs=0.08)


def groove(i: int) -> FakeAudio:
    return FakeAudio(
        beat=i % 30 == 0, lows=0.9 if i % 30 < 6 else 0.4, mids=0.5, highs=0.7
    )


def breakdown(i: int) -> FakeAudio:
    return FakeAudio(lows=0.02, mids=0.4, highs=0.3)


def climb(i: int) -> FakeAudio:
    t = i / FPS
    return FakeAudio(lows=0.02, mids=0.4 + 0.1 * t, highs=0.3 + 0.1 * t)


def gap(i: int) -> FakeAudio:
    return SILENCE


def drop(i: int) -> FakeAudio:
    return FakeAudio(
        beat=i % 30 == 0, lows=0.95 if i % 30 < 8 else 0.5, mids=0.7, highs=0.9
    )


SONG = [(3, quiet), (10, groove), (5, breakdown), (6, climb), (0.5, gap), (8, drop)]


class Played:
    """What an Autopilot did over a song: the effect playing and the phase of the song, and
    the frame each changed on."""

    def __init__(self, effect: RoomAutopilot) -> None:
        self.effect = effect
        self.frame = 0
        self.plays: list[tuple[int, str, int]] = []
        self.pixels: list[NDArray[np.float64]] = []

    def play(self, seconds: float, audio) -> None:
        for index in range(int(seconds * FPS)):
            before = (self.effect._child_name, self.effect._bar)
            self.pixels.append(frame(self.effect, audio(self.frame)).copy())
            if self.effect._child_name != before[0]:
                self.plays.append(
                    (self.frame, self.effect._child_name, self.effect.structure.state)
                )
                self.bar_moved = self.effect._bar != before[1]
            self.frame += 1

    def names(self) -> list[str]:
        return [name for _, name, _ in self.plays]


def song(**config: object) -> Played:
    played = Played(make(RoomAutopilot, COUNT, **config))
    for seconds, audio in SONG:
        played.play(seconds, audio)
    return played


def test_the_autopilot_plays_the_other_room_effects() -> None:
    rooms = {
        cls.NAME: cls
        for cls in Effect.registry().values()
        if getattr(cls, "ROOM", False)
        and cls.__module__.rsplit(".", 1)[-1] not in NOT_PLAYED
    }
    assert EFFECTS == rooms
    assert len(EFFECTS) == 37
    assert RoomAutopilot.NAME not in EFFECTS


def test_each_phase_has_a_setting_and_a_set_to_play_from() -> None:
    fields = RoomAutopilot.config_model().model_fields
    assert set(CHOSEN) == {CALM, GROOVE, PAUSE, BUILD, DROP}
    for name in CHOSEN.values():
        assert fields[name].default == AUTO
    for phase, names in AUTO_POOLS.items():
        assert names, PHASES[phase]
        assert len(set(names)) == len(names)
        assert set(names) <= set(EFFECTS), set(names) - set(EFFECTS)
    # A choice is Auto or the name of an effect, nothing else
    with pytest.raises(ValueError):
        RoomAutopilot.config_model().model_validate({"drop_effect": "Room Nothing"})
    assert RoomAutopilot.config_model().model_validate({"drop_effect": "Room Shards"})


def test_each_phase_of_a_song_plays_something_from_its_own_set() -> None:
    played = song()
    assert len(played.plays) >= 6
    for _, name, state in played.plays:
        phase = BUILD if state not in AUTO_POOLS else state
        assert name in AUTO_POOLS[phase], f"{name} for {PHASES[state]}"
    # The build-up gets its own effect, the drop another
    phases = [state for _, _, state in played.plays]
    assert {CALM, DROP, GROOVE, PAUSE, BUILD} <= set(phases)


def test_a_change_waits_for_the_end_of_the_bar_and_a_drop_does_not() -> None:
    effect = make(RoomAutopilot, COUNT)
    played = Played(effect)
    played.play(3, quiet)
    played.play(10, groove)
    # The groove is heard a couple of seconds into it, and what plays changes on a bar
    # line of the music (a beat, every 30 frames, four of them to a bar), not when it is heard
    heard = 3 * FPS + 2 * FPS
    switch = next(frame_ for frame_, _, state in played.plays if state == GROOVE)
    assert switch > heard
    assert played.bar_moved
    played.play(5, breakdown)
    played.play(6, climb)
    played.play(0.5, gap)
    before = len(played.plays)
    played.play(0.5, drop)
    assert played.plays[before][2] == DROP
    # It came in the very frame the song dropped, not at the end of a bar
    dropped = (3 + 10 + 5 + 6 + 0.5) * FPS
    assert played.plays[before][0] - dropped < 0.2 * FPS


def test_the_drop_flashes_white_and_the_gap_before_it_is_black() -> None:
    # (whatever plays for the build-up: the autopilot itself puts out the lights)
    played = song(build_effect="Room Chromatic")
    cut_start = int((3 + 10 + 5 + 6.0) * FPS)
    gap_frames = np.array(played.pixels[cut_start + 15 : cut_start + 25])
    assert gap_frames.max() == 0
    drop_frame = next(
        f for f, _, state in played.plays if state == DROP and f > cut_start
    )
    assert played.pixels[drop_frame].min() > 200
    # The flash fades: what plays shows its own colors again, less white in them
    whiteness = [
        played.pixels[f].min(axis=1).mean() for f in (drop_frame, drop_frame + 30)
    ]
    assert whiteness[1] < whiteness[0] - 40


def test_the_blackout_can_be_turned_off() -> None:
    cut_start = int((3 + 10 + 5 + 6.0) * FPS)
    played = song(build_effect="Room Chromatic", blackout=False)
    assert played.pixels[cut_start + 20].max() > 0


@pytest.mark.parametrize("phase", [CALM, GROOVE, PAUSE, BUILD, DROP])
def test_an_effect_chosen_for_a_phase_is_played_in_it_every_time(phase: int) -> None:
    played = song(**{CHOSEN[phase]: "Room Shards"})
    assert played.plays
    for _, name, state in played.plays:
        if state == phase or (phase == BUILD and state == BUILD):
            assert name == "Room Shards"


def test_the_effects_of_a_long_groove_change_every_few_bars_and_never_repeat() -> None:
    effect = make(RoomAutopilot, COUNT, change_every=2)
    played = Played(effect)
    played.play(3, quiet)
    played.play(40, groove)
    groove_plays = [(f, name) for f, name, state in played.plays if state == GROOVE]
    # Each change comes two bars (four seconds) after the last, give or take a bar
    gaps = [b - a for (a, _), (b, _) in itertools.pairwise(groove_plays)]
    assert len(groove_plays) >= 6
    assert all(3 * FPS <= gap <= 6 * FPS for gap in gaps), gaps
    names = [name for _, name in groove_plays]
    assert all(a != b for a, b in itertools.pairwise(names))
    assert len(set(names)) >= 5


def test_a_groove_stays_as_it_is_when_it_is_not_asked_to_change() -> None:
    effect = make(RoomAutopilot, COUNT, change_every=0)
    played = Played(effect)
    played.play(3, quiet)
    played.play(40, groove)
    assert len([1 for _, _, state in played.plays if state == GROOVE]) == 1


def run_changes(
    monkeypatch: pytest.MonkeyPatch, count: int = 12, **config: object
) -> list[RoomEffect]:
    """The effects an Autopilot starts through a groove that changes every bar."""
    started: list[RoomEffect] = []
    spawn = RoomAutopilot._spawn

    def recording(self: RoomAutopilot, name: str, fresh: bool) -> RoomEffect:
        child = spawn(self, name, fresh)
        started.append(child)
        return child

    monkeypatch.setattr(RoomAutopilot, "_spawn", recording)
    effect = make(RoomAutopilot, COUNT, change_every=1, **config)
    for index in range(count * 2 * FPS):
        frame(effect, groove(index))
    return started


def test_every_change_brings_a_new_gradient_unless_it_is_told_not_to(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mine = "linear-gradient(90deg, rgb(255, 0, 0) 0%, rgb(0, 0, 255) 100%)"
    changing = run_changes(monkeypatch, gradient=mine)
    gradients = {str(child.config.gradient) for child in changing}
    assert str(changing[0].config.gradient) == mine
    assert len(gradients) >= 5
    assert gradients <= {mine, *GRADIENTS.values()}
    monkeypatch.undo()
    keeping = run_changes(monkeypatch, gradient=mine, new_gradient=False)
    assert {str(child.config.gradient) for child in keeping} == {mine}


def test_every_change_cuts_the_room_another_way_unless_it_is_told_not_to(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def cuts(**config: object) -> list[tuple[object, object, object]]:
        monkeypatch.undo()
        # Sections played over and over, so that each change is a new cut of the same effect
        children = run_changes(monkeypatch, groove_effect="Room Sections", **config)
        return [
            (child.config.sections, child.config.layout, child.config.move)
            for child in children
            if isinstance(child, RoomSections)
        ]

    changing = cuts()
    assert len(set(changing)) >= 4
    for sections, _, move in changing:
        assert 2 <= sections <= 12
        assert move != "Never"
    # Told not to, each is cut as it is made
    defaults = RoomSections.config_model().model_validate({})
    assert set(cuts(new_cut=False)) == {
        (defaults.sections, defaults.layout, defaults.move)
    }


def test_the_speed_is_handed_to_what_plays_and_follows_the_setting() -> None:
    effect = make(RoomAutopilot, COUNT, speed=2.5)
    for index in range(3 * FPS):
        frame(effect, groove(index))
    assert effect._child is not None
    assert effect._child.config.speed == 2.5
    effect.update_config({"speed": 0.6})
    assert effect._child.config.speed == 0.6


def test_a_gradient_set_while_playing_reaches_what_plays_when_changes_are_off() -> None:
    effect = make(RoomAutopilot, COUNT, new_gradient=False)
    for index in range(2 * FPS):
        frame(effect, groove(index))
    blue = "linear-gradient(90deg, rgb(0, 0, 255) 0%, rgb(0, 0, 255) 100%)"
    effect.update_config({"gradient": blue})
    assert effect._child is not None
    assert str(effect._child.config.gradient) == blue
    # ... and it keeps on drawing with it
    assert np.isfinite(frame(effect, groove(2 * FPS))).all()


def test_choosing_an_effect_for_what_is_playing_swaps_it_at_once() -> None:
    effect = make(RoomAutopilot, COUNT)
    for index in range(2 * FPS):
        frame(effect, quiet(index))
    assert effect.structure.state == CALM
    effect.update_config({"calm_effect": "Room Shards"})
    assert isinstance(effect._child, RoomShards)
    # Another phase's setting changes nothing until that phase comes
    effect.update_config({"drop_effect": "Room Sections"})
    assert isinstance(effect._child, RoomShards)


def test_an_effect_gives_way_to_the_next_over_the_fade() -> None:
    effect = make(RoomAutopilot, COUNT, fade=1.0, change_every=1)
    for index in range(3 * FPS):
        frame(effect, groove(index))
    fades = 0
    for index in range(10 * FPS):
        frame(effect, groove(3 * FPS + index))
        fades += effect._previous is not None
    # Each change takes a second to give way: a good part of the frames are mid-change
    assert fades > 2 * FPS
    instant = make(RoomAutopilot, COUNT, fade=0.0, change_every=1)
    seen = 0
    for index in range(13 * FPS):
        frame(instant, groove(index))
        seen += instant._previous is not None
    assert seen == 0


def test_the_effects_it_plays_are_started_on_the_beat_and_with_the_music() -> None:
    effect = make(RoomAutopilot, COUNT, change_every=1)
    for index in range(8 * FPS):
        frame(effect, groove(index))
    child = effect._child
    assert child is not None
    # The child was handed what the autopilot had learned, so it is on the same beat clock
    assert child.cycle == pytest.approx(effect.cycle, abs=0.6)
    assert child._beat_gap == pytest.approx(effect._beat_gap, rel=0.1)
    assert np.allclose(child.levels, effect.levels, atol=0.3)


def test_adopting_another_effects_music_copies_it_and_does_not_share_it() -> None:
    teacher = make(RoomBuildDrop, COUNT)
    for index in range(4 * FPS):
        frame(teacher, groove(index))
    pupil = make(RoomBuildDrop, COUNT)
    pupil.adopt(teacher)
    assert pupil.cycle == teacher.cycle
    assert pupil.alive == teacher.alive
    assert np.array_equal(pupil.mood, teacher.mood)
    pupil.mood[0] = 9
    assert teacher.mood[0] != 9
    assert pupil.song is not teacher.song
    assert pupil._band_peaks is not teacher._band_peaks


def test_what_plays_for_a_build_up_follows_the_autopilots_own_structure() -> None:
    effect = make(RoomAutopilot, COUNT, build_effect="Room Build Drop", fade=0.0)
    played = Played(effect)
    for seconds, audio in SONG[:4]:
        played.play(seconds, audio)
    child = effect._child
    assert isinstance(child, RoomBuildDrop)
    assert child.structure is effect.structure
    assert child._borrowed


def test_it_stays_put_and_dim_without_music() -> None:
    effect = make(RoomAutopilot, COUNT)
    played = Played(effect)
    played.play(6, groove)
    played.play(4, lambda i: SILENCE)
    before = len(played.plays)
    quiet_frames = []
    for _ in range(4 * FPS):
        quiet_frames.append(frame(effect, SILENCE).copy())
    assert len(played.plays) == before
    assert np.array(quiet_frames).max() < 0.08 * 255
    assert np.abs(np.diff(np.array(quiet_frames), axis=0)).mean() < 0.5


def test_a_seeded_autopilot_plays_the_same_show_every_time() -> None:
    def show() -> NDArray[np.float64]:
        return np.array(song().pixels)

    assert np.array_equal(show(), show())


@pytest.mark.parametrize("name", sorted(EFFECTS))
@pytest.mark.parametrize("count", [1, 7, 412])
def test_every_effect_it_can_play_draws_valid_frames_under_it(
    name: str, count: int
) -> None:
    effect = make(RoomAutopilot, count, groove_effect=name, calm_effect=name)
    for index in range(40):
        pixels = frame(effect, groove(index))
        assert pixels.shape == (count, 3)
        assert np.isfinite(pixels).all()
        assert 0 <= pixels.min() and pixels.max() <= 255
    assert effect._child_name == name


def test_an_effect_that_fails_is_dropped_for_another_and_the_show_goes_on(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    effect = make(RoomAutopilot, COUNT, calm_effect="Room Shards")

    def broken(self: RoomShards, dt: float) -> NDArray[np.float64]:
        raise RuntimeError("boom")

    monkeypatch.setattr(RoomShards, "draw", broken)
    with caplog.at_level(logging.ERROR):
        pixels = frame(effect, quiet(0))
    assert pixels.shape == (COUNT, 3)
    assert "boom" in caplog.text or "failed" in caplog.text
    # It went on to play something: the next frames are drawn by the effect set for the phase
    assert effect._failed == 1


def test_it_plays_its_own_name_and_phase() -> None:
    effect = make(RoomAutopilot, COUNT, calm_effect="Room Shards")
    frame(effect, quiet(0))
    assert effect.playing == "Room Shards (calm)"


def test_what_follows_is_never_the_effect_already_playing() -> None:
    effect = make(RoomAutopilot, COUNT)
    # The groove is about to play, in its turn, the very effect that played for the drop
    pool = [name for name in AUTO_POOLS[GROOVE] if name in EFFECTS]
    effect._orders[GROOVE] = list(range(len(pool)))
    effect._turn[GROOVE] = 3
    effect._child_name = pool[3]
    assert effect._pick(GROOVE) != pool[3]
    # ... and an effect chosen by name is played even when it is the one playing
    chosen = make(RoomAutopilot, COUNT, groove_effect="Room Shards")
    chosen._child_name = "Room Shards"
    assert chosen._pick(GROOVE) == "Room Shards"
