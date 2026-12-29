"""Tests for monthly sums. Run: cd backend && python -m unittest"""

import unittest
from datetime import datetime

import numpy as np
from api import _monthly_consumption, _report_estimate
from services.meter_series import MeterSeries

NOW = datetime(2025, 12, 1)
START = datetime(2025, 3, 25).timestamp()


def meter(kwh_per_hour: float, skip: range = range(0)) -> MeterSeries:
    hours = np.array([h for h in range(24 * 60) if h not in skip], dtype=float)
    return MeterSeries.from_points(START + hours * 3600, 100 + hours * kwh_per_hour)


class MonthlyConsumptionTest(unittest.TestCase):
    def test_remainder_includes_solar_and_excludes_export(self) -> None:
        # House uses bought 1 + solar 2 - sold 0.5 = 2.5 kWh/h, areas use 2.
        cell = _monthly_consumption(
            [meter(1), meter(2)], 2025, 4, NOW, subtract=[meter(0.5), meter(2)]
        )
        self.assertAlmostEqual(cell["kwh"], 720 * 0.5, delta=1)
        self.assertEqual(cell["estimated_kwh"], 0)

    def test_estimate_never_exceeds_the_remainder(self) -> None:
        # Silent around 1 April (hour 168).
        cell = _monthly_consumption(
            [meter(2)], 2025, 4, NOW, subtract=[meter(1.9, skip=range(100, 400))]
        )
        self.assertAlmostEqual(cell["kwh"], 72, delta=1)
        self.assertEqual(cell["estimated_kwh"], cell["kwh"])

    def test_missing_meter_gives_no_remainder(self) -> None:
        empty = MeterSeries.from_points(np.array([]), np.array([]))
        self.assertIsNone(_monthly_consumption([meter(1)], 2025, 4, NOW, subtract=[empty]))

    def test_report_estimate_separates_included_from_missing(self) -> None:
        cell = {"kwh": 506.0, "estimated_kwh": 120.0, "ongoing": False}
        self.assertEqual(
            _report_estimate(cell, 386.0), {"estimated_kwh": 0.0, "missing_kwh": 120.0}
        )
        self.assertEqual(
            _report_estimate(cell, 506.0), {"estimated_kwh": 120.0, "missing_kwh": 0.0}
        )
        self.assertEqual(
            _report_estimate(cell, 476.0), {"estimated_kwh": 90.0, "missing_kwh": 30.0}
        )

    def test_report_estimate_ignores_small_differences_without_outage(self) -> None:
        cell = {"kwh": 300.0, "estimated_kwh": 0.0, "ongoing": False}
        self.assertEqual(
            _report_estimate(cell, 297.0), {"estimated_kwh": 0.0, "missing_kwh": 0.0}
        )


if __name__ == "__main__":
    unittest.main()
