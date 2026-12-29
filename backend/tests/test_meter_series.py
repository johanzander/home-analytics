"""Tests for cleaning cumulative meters. Run: cd backend && python -m unittest"""

import unittest

import numpy as np
from services.meter_series import MeterSeries

H = 3600.0


def series(points: list[tuple[float, float]], max_kw: float = 15.0) -> MeterSeries:
    t, v = zip(*points, strict=True)
    return MeterSeries.from_points(np.array(t) * H, np.array(v), max_kw)


class MeterSeriesTest(unittest.TestCase):
    def test_brief_junk_values_are_ignored(self) -> None:
        pts = [(h, 5000.0 + h) for h in range(48)]
        pts += [(h + 0.5, junk) for h, junk in zip(range(0, 48, 5), [927, 359, 36352] * 4, strict=False)]
        s = series(sorted(pts))
        self.assertAlmostEqual(s.consumption(0, 47 * H), 47)

    def test_junk_higher_than_real_value_after_reset(self) -> None:
        pts = [(h, 100.0 + h) for h in range(100)]
        pts += [(h + 0.5, 927.0) for h in range(0, 100, 4)]
        s = series(sorted(pts))
        self.assertAlmostEqual(s.consumption(0, 99 * H), 99)

    def test_idle_meter_with_as_many_junk_as_real_points(self) -> None:
        # An idle meter is only re-logged after each junk value.
        pts = [(0, 479.0)]
        for h in range(5, 1000, 5):
            pts += [(h, 909.0 + h // 50), (h + 0.01, 479.0)]
        s = series(pts)
        self.assertAlmostEqual(s.consumption(0, 990 * H), 0)

    def test_junk_at_the_end_after_idle_period(self) -> None:
        pts = [(h, 500.0 + h) for h in range(50)]
        pts += [(80, 909.0), (80.01, 549.0), (80.5, 909.0)]
        s = series(pts)
        self.assertAlmostEqual(s.consumption(0, 90 * H), 49)

    def test_counter_reset_keeps_consumption_on_both_sides(self) -> None:
        pts = [(h, 117000.0 + h) for h in range(50)]
        pts += [(50 + h, float(h)) for h in range(50)]
        s = series(pts)
        self.assertAlmostEqual(s.consumption(0, 99 * H), 49 + 49)

    def test_outage_is_spread_over_the_gap_and_flagged(self) -> None:
        # Restored (stale) state is logged just before the real value after an outage.
        pts = [(h, 1000.0 + h) for h in range(40)]
        pts += [(1039, 1039.0), (1039.01, 1539.0)]
        pts += [(1040 + h, 1540.0 + h) for h in range(40)]
        s = series(pts)
        self.assertAlmostEqual(s.consumption(39 * H, 539 * H), 250, delta=1)
        self.assertTrue(s.is_estimated_at(539 * H))
        self.assertFalse(s.is_estimated_at(20 * H))

    def test_estimated_kwh_only_counts_outages_across_a_boundary(self) -> None:
        # 1 kWh per hour, silent between hour 40 and 140.
        s = series([(h, 100.0 + h) for h in [*range(41), *range(140, 200)]])
        self.assertAlmostEqual(s.estimated_kwh(0, 100 * H), 60)
        self.assertAlmostEqual(s.estimated_kwh(100 * H, 190 * H), 40)
        # Whole period inside the outage, counted once.
        self.assertAlmostEqual(s.estimated_kwh(60 * H, 90 * H), 30)
        # Outage entirely inside the period: the sum is still measured.
        self.assertAlmostEqual(s.estimated_kwh(0, 190 * H), 0)

    def test_outside_data_is_none(self) -> None:
        s = series([(h, 10.0 + h) for h in range(10)])
        self.assertIsNone(s.consumption(20 * H, 30 * H))
        self.assertAlmostEqual(s.consumption(5 * H, 30 * H), 4)
        self.assertIsNone(s.consumption(-10 * H, 5 * H))

    def test_meter_reporting_only_in_use_counts_step_as_just_used(self) -> None:
        # Idle for days, then hourly readings while charging.
        pts = [(0, 100.0), (50, 104.0), (51, 113.0), (52, 113.0)]
        t, v = np.array(pts).T
        s = MeterSeries.from_points(t * H, v, 25.0, burst_kw=11.0)
        self.assertAlmostEqual(s.consumption(0, 49 * H), 0)
        self.assertAlmostEqual(s.consumption(49 * H, 50 * H), 4)
        self.assertFalse(s.is_estimated_at(20 * H))

    def test_burst_meter_after_long_outage_is_still_an_estimate(self) -> None:
        t, v = np.array([(0, 100.0), (120, 146.0), (121, 146.0)]).T
        s = MeterSeries.from_points(t * H, v, 25.0, burst_kw=11.0)
        self.assertAlmostEqual(s.consumption(0, 60 * H), 23)
        self.assertTrue(s.is_estimated_at(60 * H))

    def test_empty(self) -> None:
        s = MeterSeries.from_points(np.array([]), np.array([]))
        self.assertIsNone(s.consumption(0, H))


if __name__ == "__main__":
    unittest.main()
