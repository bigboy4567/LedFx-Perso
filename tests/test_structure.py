"""What a song is doing: calm, groove, breakdown, build-up, the gap, the drop."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from ledfx.effects.utils.structure import (
    BUILD,
    CALM,
    CUT,
    DROP,
    DROP_TIME,
    GROOVE,
    PAUSE,
    PHASES,
    RISING_FOR,
    Structure,
)

FPS = 60
Level = tuple[float, float, float]


class Song:
    """A song played into a Structure, with the phases it went through and when."""

    def __init__(self, **settings: float) -> None:
        self.structure = Structure(**settings)
        self.time = 0.0
        self.changes: list[tuple[float, int]] = []
        self.frame = 0

    def play(self, seconds: float, levels: Callable[[float, int], Level]) -> int:
        """Play seconds of a part: levels(seconds into it, frame) gives the bass, the mids
        and highs, and the loudness. Returns the phase it ends in."""
        for index in range(int(seconds * FPS)):
            bass, rest, loud = levels(index / FPS, self.frame)
            self.structure.update(1 / FPS, bass, rest, loud)
            self.frame += 1
            self.time += 1 / FPS
            if self.structure.changed:
                self.changes.append((self.time, self.structure.state))
        return self.structure.state

    @property
    def phases(self) -> list[int]:
        return [state for _, state in self.changes]

    def when(self, state: int) -> float:
        return next(time for time, found in self.changes if found == state)


def quiet(t: float, i: int) -> Level:
    return (0.05, 0.08, 0.08)


def groove(t: float, i: int) -> Level:
    """A kick every half second over steady music."""
    return (0.9 if i % 30 < 6 else 0.4, 0.5, 0.7)


def breakdown(t: float, i: int) -> Level:
    """No bass, the rest of the music carrying on."""
    return (0.02, 0.4, 0.3)


def build(t: float, i: int) -> Level:
    """No bass, the rest of the music rising to twice what it was."""
    return (0.02, 0.4 + 0.1 * t, 0.3 + 0.1 * t)


def gap(t: float, i: int) -> Level:
    return (0.0, 0.0, 0.0)


def drop(t: float, i: int) -> Level:
    return (0.95 if i % 30 < 8 else 0.5, 0.7, 0.9)


def full_song() -> Song:
    song = Song()
    song.play(3, quiet)
    song.play(10, groove)
    song.play(5, breakdown)
    song.play(6, build)
    song.play(0.5, gap)
    song.play(4, drop)
    return song


def test_a_whole_song_goes_through_its_phases_in_order() -> None:
    song = full_song()
    assert song.phases == [DROP, GROOVE, PAUSE, BUILD, CUT, DROP, GROOVE]
    names = [PHASES[state] for state in song.phases]
    assert names == ["drop", "groove", "pause", "build", "cut", "drop", "groove"]


def test_the_phases_come_when_the_song_turns() -> None:
    song = full_song()
    # The groove starts at 3 s, out of the quiet: a drop that settles after its time
    assert song.when(DROP) == pytest.approx(3.0, abs=0.2)
    assert song.when(GROOVE) == pytest.approx(3.0 + DROP_TIME, abs=0.2)
    # The bass goes at 13 s; a breakdown is heard a second or so later
    assert song.when(PAUSE) == pytest.approx(13.0, abs=1.5)
    # The rest of the music starts to rise at 18 s, and a build-up is heard soon after
    assert 18.5 < song.when(BUILD) < 21.5
    # The gap is the half second of silence at 24 s, then the drop as the bass comes back
    assert song.when(CUT) == pytest.approx(24.0, abs=0.4)
    last_drop = [time for time, state in song.changes if state == DROP][-1]
    assert last_drop == pytest.approx(24.5, abs=0.2)


def test_a_quiet_start_stays_calm() -> None:
    song = Song()
    assert song.play(6, quiet) == CALM
    assert song.changes == []


def test_a_song_that_starts_loud_goes_straight_to_its_groove() -> None:
    song = Song()
    assert song.play(8, groove) == GROOVE
    assert DROP not in song.phases


def test_a_short_gap_in_the_bass_is_not_a_breakdown() -> None:
    song = Song()
    song.play(8, groove)
    # A bar of nothing but the rest, then the bass again: too short a gap for a breakdown
    song.play(0.6, breakdown)
    assert song.play(3, groove) == GROOVE
    assert PAUSE not in song.phases


def test_a_breakdown_is_not_heard_before_the_groove_was_settled() -> None:
    song = Song()
    song.play(2, groove)
    song.play(3, breakdown)
    assert PAUSE not in song.phases


def test_a_breakdown_with_nothing_rising_stays_a_breakdown() -> None:
    song = Song()
    song.play(8, groove)
    assert song.play(12, breakdown) == PAUSE
    assert BUILD not in song.phases


def test_a_build_up_is_heard_once_the_rest_of_the_music_keeps_rising() -> None:
    song = Song()
    song.play(8, groove)
    song.play(3, breakdown)
    start = song.time
    assert song.play(8, build) == BUILD
    # Not at once: the rise has to be seen, and to last
    assert song.when(BUILD) > start + RISING_FOR


def test_the_bass_coming_back_hard_after_a_breakdown_is_a_drop() -> None:
    song = Song()
    song.play(8, groove)
    song.play(5, breakdown)
    assert song.play(0.5, drop) == DROP
    assert song.play(DROP_TIME + 0.5, groove) == GROOVE


def test_the_bass_coming_back_at_once_is_a_gap_and_not_a_drop() -> None:
    song = Song()
    song.play(8, groove)
    song.play(1.2, breakdown)
    assert song.structure.state == PAUSE
    song.play(0.5, drop)
    assert DROP not in song.phases
    assert song.structure.state == GROOVE


def test_a_gap_of_silence_in_a_build_up_is_a_cut_and_the_bass_after_it_a_drop() -> None:
    song = Song()
    song.play(8, groove)
    song.play(4, breakdown)
    song.play(6, build)
    assert song.play(0.4, gap) == CUT
    assert song.play(0.4, drop) == DROP


def test_a_gap_after_a_breakdown_that_never_rose_is_a_cut_too() -> None:
    song = Song()
    song.play(8, groove)
    song.play(5, breakdown)
    assert song.play(0.4, gap) == CUT
    assert BUILD not in song.phases


def test_a_cut_that_goes_on_is_just_silence_and_the_song_goes_calm() -> None:
    song = Song()
    song.play(8, groove)
    song.play(5, breakdown)
    assert song.play(8, gap) == CALM
    assert song.phases[-2:] == [CUT, CALM]


def test_the_music_stopping_in_the_groove_goes_calm() -> None:
    song = Song()
    song.play(8, groove)
    assert song.play(4, gap) == CALM


def test_the_tension_builds_through_a_breakdown_and_starts_over_at_the_drop() -> None:
    song = Song(build_seconds=8.0)
    song.play(8, groove)
    assert song.structure.tension == 0
    song.play(2, breakdown)
    first = song.structure.tension
    song.play(3, breakdown)
    assert 0 < first < song.structure.tension < 1
    song.play(10, breakdown)
    assert song.structure.tension == 1
    song.play(0.3, drop)
    assert song.structure.state == DROP
    assert song.structure.tension == 0


def test_a_longer_build_takes_longer_to_fill() -> None:
    def tension(seconds: float) -> float:
        song = Song(build_seconds=seconds)
        song.play(8, groove)
        song.play(6, breakdown)
        return song.structure.tension

    assert tension(30.0) < tension(8.0)


def test_a_phase_is_flagged_as_changed_for_the_frame_it_starts_in_only() -> None:
    structure = Structure()
    flags = []
    for index in range(6 * FPS):
        structure.update(1 / FPS, *groove(0, index))
        flags.append(structure.changed)
    assert flags.count(True) == 1
    assert structure.since > 3


def test_a_higher_sensitivity_hears_a_drop_on_a_softer_kick() -> None:
    def soft_return(sensitivity: float) -> bool:
        song = Song(sensitivity=sensitivity)
        song.play(8, groove)
        song.play(3, breakdown)
        # The bass is back, but at 70% of its recent peak (which fades in a breakdown)
        song.play(0.5, lambda t, i: (0.48, 0.5, 0.7))
        return DROP in song.phases

    assert soft_return(1.0)
    assert not soft_return(0.0)


def test_the_settings_are_kept_in_range() -> None:
    structure = Structure(sensitivity=7.0, build_seconds=-3.0)
    assert structure.sensitivity == 1.0
    assert structure.build_seconds > 0
    structure.set(-1.0, 12.0)
    assert structure.sensitivity == 0.0
    assert structure.build_seconds == 12.0
    # A more sensitive structure takes less to hear each phase
    soft, keen = Structure(sensitivity=0.0), Structure(sensitivity=1.0)
    assert keen.kick_level < soft.kick_level
    assert keen.rise_ratio < soft.rise_ratio
    assert keen.break_level > soft.break_level
