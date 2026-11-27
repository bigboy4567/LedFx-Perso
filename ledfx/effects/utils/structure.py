"""What a song is doing, told from its bass and the rest of its music.

A song is not one thing: it plays a groove, drops its bass out for a breakdown, builds up
again with the rest of the music rising, goes quiet for an instant, then the bass slams back.
The Structure follows that, so that an effect can show a build-up as one, and an autopilot
can change what it shows when the song itself changes.

Each level is read against its own recent peak, so a quiet song and a loud one look alike.
"""

from collections import deque

import numpy as np

from ledfx.effects.utils.custom import PeakTracker

# What the song is doing: quiet, or settled into its groove (the bass in); the bass gone
# in a breakdown; the rest of the music rising to a drop (a build-up); the gap of silence
# right before it; and the bass coming back, which lasts a couple of seconds
CALM, GROOVE, PAUSE, BUILD, CUT, DROP = range(6)
PHASES = ("calm", "groove", "pause", "build", "cut", "drop")

# The bass is read against a peak that fades this fast (a breakdown has to look quiet next
# to the groove before it, and a kick loud again after it); the rest of the music and the
# loudness against the song's whole peak, so that a build-up shows as the rise it is. No peak
# is taken lower than the floor, so a quiet passage does not read as a loud one.
PEAK_FADE = 0.1
SONG_FADE = 0.03
LEVEL_FLOOR = 0.25
SMOOTHING = 0.2
# The bass is gone when it falls under this share of its recent peak, for this long, after
# at least this long of groove (so that its peak is known); the rest of the music has to
# carry on, at least this share of its own peak
BREAK_LEVEL = 0.25
BREAK_AFTER = 0.8
MIN_GROOVE = 4.0
MUSIC_LEVEL = 0.2
# The drop is the bass coming back at least this strongly, after at least this much
# breakdown or quiet
KICK_LEVEL = 0.7
MIN_BREAK = 1.0
# Nothing is playing under this share of the loudness peak, so the song has gone quiet
# after this long of it; under the other it is quiet (an intro): the bass slamming in after
# a quiet that lasted is a drop, in the middle of a song already loud it is not
SILENT_LEVEL = 0.1
QUIET_LEVEL = 0.4
CALM_AFTER = 2.0
# The room goes dark for the gap before a drop when the loudness falls under this (not
# smoothed: the gap is short) for this long; the music is back above the other level
CUT_LEVEL = 0.12
CUT_FOR = 0.12
WAKE_LEVEL = 0.5
CUT_MAX = 2.5
# The rest of the music is rising when it is this much louder than RISE_WINDOW seconds ago
# (as a share of it, and not unless it is at least RISE_FLOOR); a build-up has been heard
# after it kept rising for RISING_FOR seconds
RISE_WINDOW = 2.0
RISE_FLOOR = 0.05
RISE_EVERY = 0.1
RISING_FOR = 1.0
# A groove begins again after this long of bass, a drop is over after this long
GROOVE_AFTER = 1.0
DROP_TIME = 2.0
# A breakdown or a build-up that goes on this long, with no drop, is given up
PAUSE_MAX = 40.0
BUILD_MAX = 24.0
LOUD_FLOOR = 0.3


class Structure:
    """Follows a song's phases from its bass, its mids and highs, and its loudness.

    Call update() once a frame with the three raw levels (0 to 1, as the audio gives them).
    Then state is one of CALM, GROOVE, PAUSE, BUILD, CUT or DROP, since how long (seconds) it
    has been so, changed whether it turned so this very frame, and tension how far a
    breakdown has built (0 to 1) toward a drop.
    """

    def __init__(self, sensitivity: float = 0.5, build_seconds: float = 8.0) -> None:
        self.state = CALM
        self.since = 0.0
        self.changed = False
        self.tension = 0.0
        # The levels against their own peaks, smoothed, and the bass unsmoothed
        self.bass = 0.0
        self.rest = 0.0
        self.loud = 0.0
        self.hard = 0.0
        # The rest of the music as it comes (smoothed), to tell when it is rising
        self._rest_now = 0.0
        self.set(sensitivity, build_seconds)
        self._bass_peak = PeakTracker(1, fade=PEAK_FADE, floor=LEVEL_FLOOR)
        self._rest_peak = PeakTracker(1, fade=SONG_FADE, floor=LEVEL_FLOOR)
        self._loud_peak = PeakTracker(1, fade=SONG_FADE, floor=LOUD_FLOOR)
        self._present = 0.0
        self._quiet = 0.0
        self._silent = 0.0
        self._still = 0.0
        self._cutting = 0.0
        self._rising = 0.0
        self._break = 0.0
        self._sampled = 0.0
        self._past: deque[float] = deque(maxlen=int(RISE_WINDOW / RISE_EVERY) + 1)

    def set(self, sensitivity: float, build_seconds: float) -> None:
        """How readily the phases are heard (0 to 1: a higher one hears a drop on a softer
        kick, a build-up on a gentler rise and a breakdown on a smaller drop of the bass),
        and how long a breakdown takes to build all the way."""
        self.sensitivity = float(np.clip(sensitivity, 0.0, 1.0))
        self.build_seconds = max(float(build_seconds), 0.1)
        self.kick_level = 0.85 - 0.3 * self.sensitivity
        self.rise_ratio = max(0.05, 0.4 - 0.4 * self.sensitivity)
        self.break_level = 0.15 + 0.2 * self.sensitivity

    def _enter(self, state: int) -> None:
        self.state = state
        self.since = 0.0
        self.changed = True
        self._rising = 0.0
        if state in (CALM, GROOVE, DROP):
            self._break = 0.0
            self.tension = 0.0

    def update(self, dt: float, bass: float, rest: float, loud: float) -> int:
        """Take one frame's raw levels (the bass, the mids and highs, the loudness)."""
        self.changed = False
        self.since += dt
        self.hard = float(self._bass_peak.update(np.array([bass]), dt)[0])
        rest_level = float(self._rest_peak.update(np.array([rest]), dt)[0])
        loud_level = float(self._loud_peak.update(np.array([loud]), dt)[0])
        follow = min(1.0, dt / SMOOTHING)
        self._rest_now += (rest - self._rest_now) * follow
        self.bass += (self.hard - self.bass) * follow
        self.rest += (rest_level - self.rest) * follow
        self.loud += (loud_level - self.loud) * follow
        self._count(dt, loud_level)
        self._advance()
        return self.state

    def _count(self, dt: float, loud_now: float) -> None:
        present = self.bass >= self.break_level
        self._present = self._present + dt if present else 0.0
        self._quiet = 0.0 if present else self._quiet + dt
        self._silent = self._silent + dt if self.loud < SILENT_LEVEL else 0.0
        self._still = self._still + dt if self.loud < QUIET_LEVEL else 0.0
        self._cutting = self._cutting + dt if loud_now < CUT_LEVEL else 0.0
        # The rest of the music against where it was a moment ago
        self._sampled += dt
        if self._sampled >= RISE_EVERY:
            self._sampled = 0.0
            self._past.append(self._rest_now)
        before = self._past[0] if len(self._past) == self._past.maxlen else None
        rising = (
            before is not None
            and self._rest_now > RISE_FLOOR
            and self._rest_now > before * (1 + self.rise_ratio)
        )
        self._rising = self._rising + dt if rising else max(0.0, self._rising - 2 * dt)
        if self.state in (PAUSE, BUILD):
            self._break += dt
            self.tension = min(1.0, self._break / self.build_seconds)

    def _advance(self) -> None:
        state = self.state
        if state == GROOVE:
            if self._silent >= CALM_AFTER:
                self._enter(CALM)
            elif (
                self._quiet >= BREAK_AFTER
                and self.since >= MIN_GROOVE
                and self.rest >= MUSIC_LEVEL
            ):
                self._enter(PAUSE)
        elif state == PAUSE:
            if self.hard > self.kick_level and self._break >= MIN_BREAK:
                self._enter(DROP)
            elif self.hard > self.kick_level or self._present >= 3.0:
                # The bass is back without a breakdown long enough to build a drop
                self._enter(GROOVE)
            elif self._cutting >= CUT_FOR and self._break >= MIN_BREAK:
                self._enter(CUT)
            elif self._silent >= CALM_AFTER:
                self._enter(CALM)
            elif self._rising >= RISING_FOR:
                self._enter(BUILD)
            elif self.since > PAUSE_MAX:
                self._enter(GROOVE)
        elif state == BUILD:
            if self.hard > self.kick_level:
                self._enter(DROP)
            elif self._cutting >= CUT_FOR:
                self._enter(CUT)
            elif self._silent >= CALM_AFTER:
                self._enter(CALM)
            elif self.since > BUILD_MAX:
                self._enter(GROOVE)
        elif state == CUT:
            if self.hard > self.kick_level or self.loud > WAKE_LEVEL:
                self._enter(DROP if self.hard > self.kick_level else GROOVE)
            elif self.since > CUT_MAX:
                self._enter(CALM)
        elif state == DROP:
            if self.since >= DROP_TIME:
                self._enter(GROOVE)
        else:
            if self.hard > self.kick_level and self._still >= MIN_BREAK:
                # Out of a quiet that lasted, the bass slams in
                self._enter(DROP)
            elif self._rising >= RISING_FOR and self.since >= MIN_BREAK:
                self._enter(BUILD)
            elif self._present >= GROOVE_AFTER and self.loud >= 0.4:
                self._enter(GROOVE)
