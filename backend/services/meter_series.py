"""
Clean cumulative meter readings.

Works on raw logged points rather than hourly samples. Some sensors (notably the
H60 heat pump gateway) log bogus values such as 359, 927 or 36352 for a few
seconds before the real reading returns, so sampling one point per hour can pick
up junk. Meters also restart from zero when equipment is reset or replaced.
"""

from dataclasses import dataclass

import numpy as np

# Allowance for integer counters and small timing differences.
_SLACK_KWH = 2.0
# A drop only counts as a real reset if readings lasting this long support it.
_RESET_PENALTY_HOURS = 12.0
# A sudden catch-up step (after an outage) must also be backed by lasting readings.
_CATCH_UP_PENALTY_HOURS = 1.0
# Number of earlier points considered as predecessor of each point.
_LOOKBACK = 300
# Consumption across a longer silence than this is spread evenly: an estimate.
_GAP_SECONDS = 24 * 3600.0


def _plausible_chain(t: np.ndarray, v: np.ndarray, max_kw: float) -> np.ndarray:
    """Return indices of the best supported physically possible run of readings.

    A step is possible if the meter rises no faster than max_kw, or restarts
    near zero. Support is how long readings lasted, not how many there are:
    junk is replaced within a minute, but can be as frequent as real readings
    while the meter stands still.
    """
    n = len(v)
    # The last reading has not proved itself yet, so it gets no weight.
    weight = np.append(np.minimum(np.diff(t) / 3600, 1.0), 0.0)
    score = weight.copy()
    prev = np.full(n, -1)
    # When the current value was first seen. A stale value re-logged after an
    # outage must not make the following catch-up step look impossible.
    since = t.copy()
    for j in range(1, n):
        a = max(0, j - _LOOKBACK)
        dv = v[j] - v[a:j]
        cap = max_kw * (t[j] - since[a:j]) / 3600 + _SLACK_KWH
        direct_cap = max_kw * (t[j] - t[a:j]) / 3600 + _SLACK_KWH
        rise = (dv >= 0) & (dv <= cap)
        cost = np.where(dv > direct_cap, _CATCH_UP_PENALTY_HOURS, 0.0)
        reset = (dv < 0) & (v[j] <= cap)
        s = np.where(rise, score[a:j] - cost, np.where(reset, score[a:j] - _RESET_PENALTY_HOURS, -1.0))
        k = j - 1 - int(np.argmax(s[::-1]))
        if s[k - a] > 0:
            score[j] = s[k - a] + weight[j]
            prev[j] = k
            if v[j] == v[k]:
                since[j] = since[k]
    chain = []
    j = int(np.argmax(score))
    # Accept the last reading if it follows directly from the chosen run.
    if j < n - 1 and 0 <= v[-1] - v[j] <= max_kw * (t[-1] - t[j]) / 3600 + _SLACK_KWH:
        chain.append(n - 1)
    while j >= 0:
        chain.append(j)
        j = int(prev[j])
    return np.array(chain[::-1])


def _drop_stale_repeats(t: np.ndarray, v: np.ndarray, max_kw: float) -> np.ndarray:
    """Mask out old values re-logged after an outage, just before the catch-up step."""
    keep = np.ones(len(v), dtype=bool)
    dv = np.diff(v)
    jumps = np.where(dv > max_kw * np.diff(t) / 3600 + _SLACK_KWH)[0]
    for end in jumps:
        start = end
        while start > 0 and v[start - 1] == v[end]:
            start -= 1
        if start < end:
            last_live = start + int(np.argmax(np.diff(t[start : end + 1])))
            keep[last_live + 1 : end + 1] = False
    return keep


def _step_starts(
    t: np.ndarray, total: np.ndarray, burst_kw: float
) -> tuple[np.ndarray, np.ndarray]:
    """Add the point where usage began for each step that follows a silence.

    For a meter that reports hourly but only while in use, a step after a
    silence was used just before the reading, not evenly since the last one.
    Steps too large for that come from an outage and are left as they are.
    """
    dt, dv = np.diff(t), np.diff(total)
    duration = np.maximum(3600.0, dv / burst_kw * 3600)
    add = (dv > 0) & (dv <= 2 * burst_kw) & (duration < dt)
    where = np.nonzero(add)[0] + 1
    return (
        np.insert(t, where, t[where] - duration[add]),
        np.insert(total, where, total[where - 1]),
    )


@dataclass
class MeterSeries:
    """Cleaned meter: timestamps (epoch seconds) and consumption since the first."""

    t: np.ndarray
    total: np.ndarray
    # Meter reading = total + offset (since the latest reset).
    offset: float = 0.0

    @classmethod
    def from_points(
        cls,
        t: np.ndarray,
        v: np.ndarray,
        max_kw: float = 25.0,
        burst_kw: float | None = None,
    ) -> "MeterSeries":
        """Clean logged points. burst_kw: see _step_starts."""
        t, v = np.asarray(t, dtype=float), np.asarray(v, dtype=float)
        if len(t) == 0:
            return cls(t, v)
        idx = _plausible_chain(t, v, max_kw)
        t, v = t[idx], v[idx]
        keep = _drop_stale_repeats(t, v, max_kw)
        t, v = t[keep], v[keep]
        dv = np.diff(v)
        # After a reset the new reading is what was used since the restart.
        steps = np.where(dv < 0, v[1:], dv)
        total = np.concatenate([[0.0], np.cumsum(steps)])
        offset = float(v[-1] - total[-1])
        if burst_kw is not None:
            t, total = _step_starts(t, total, burst_kw)
        return cls(t, total, offset)

    def at(self, times: np.ndarray) -> np.ndarray:
        """Accumulated kWh at the given times; NaN outside the logged period."""
        if len(self.t) == 0:
            return np.full(len(times), np.nan)
        return np.interp(times, self.t, self.total, left=np.nan, right=np.nan)

    def consumption(self, start: float, end: float) -> float | None:
        """kWh used in [start, end), or None if the period is not covered.

        A period still in progress is counted up to the last reading.
        """
        if len(self.t) == 0 or start < self.t[0] or start >= self.t[-1]:
            return None
        a, b = self.at(np.array([start, min(end, self.t[-1])]))
        return float(b - a)

    def _outage_at(self, time: float) -> int | None:
        """Index of the reading that ends the outage around time, if any."""
        i = int(np.searchsorted(self.t, time, side="right"))
        if i == 0 or i >= len(self.t):
            return None
        is_outage = (
            self.t[i] - self.t[i - 1] > _GAP_SECONDS
            and self.total[i] - self.total[i - 1] > _SLACK_KWH
        )
        return i if is_outage else None

    def is_estimated_at(self, time: float) -> bool:
        """True if time falls in an outage during which energy was used."""
        return self._outage_at(time) is not None

    def estimated_kwh(self, start: float, end: float) -> float:
        """How much of consumption(start, end) is an estimate.

        Only outages across the start or end count: usage during an outage
        inside the period is part of the measured sum.
        """
        outages = {self._outage_at(start), self._outage_at(end)} - {None}
        return sum(
            float(np.diff(self.at(np.array([max(start, self.t[i - 1]), min(end, self.t[i])])))[0])
            for i in outages
        )
