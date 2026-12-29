"""An outage across a month boundary. Run: cd backend && python -m unittest"""

import unittest
from datetime import datetime

import api
import numpy as np
import pandas as pd
from services.meter_series import MeterSeries

BEGIN = datetime(2025, 3, 1)
# Every meter uses 1 kWh per hour, but salong is silent 27 April to 5 May.
OUTAGE = (datetime(2025, 4, 27), datetime(2025, 5, 5))


class FakeInflux:
    """Hourly meters, price 2 SEK/kWh."""

    def _readings(self, sensor: str) -> pd.Series:
        index = pd.date_range(BEGIN, "2025-07-01", freq="h")
        values = pd.Series(1000.0 + np.arange(1, len(index) + 1), index=index)
        if sensor == api.load_sensors_config()["salong"]:
            values = values[(index < OUTAGE[0]) | (index >= OUTAGE[1])]
        return values

    def query_specific_sensors(self, start_date, end_date, sensor_list) -> pd.DataFrame:
        df = pd.DataFrame(index=pd.date_range(start_date, end_date, freq="h"))
        for sensor in sensor_list:
            df[sensor] = self._readings(sensor)
        df[api.load_sensors_config()["electricity_price"]] = 2.0
        return df

    def query_points(self, sensor, start, end) -> tuple[np.ndarray, np.ndarray]:
        return np.array([start.timestamp()]), np.array([2.0])

    def query_meter(self, sensor, start, end, max_kw=25.0, **_: object) -> MeterSeries:
        values = self._readings(sensor)[start:end]
        # A bucket holds the last reading of its hour.
        return MeterSeries.from_points(
            api._to_epoch(values.index) + 3600, values.to_numpy(), max_kw
        )


class MonthOutageTest(unittest.TestCase):
    def setUp(self) -> None:
        api._month_cache.clear()
        self.addCleanup(api._month_cache.clear)

    def test_usage_is_split_over_the_boundary_and_priced(self) -> None:
        for month, hours, estimated in ((4, 720, 96), (5, 744, 96)):
            data = api._compute_month_data(2025, month, FakeInflux())
            salong = data["area_invoices"]["salong"]
            gardshus = data["area_invoices"]["gardshus"]
            self.assertAlmostEqual(salong["consumption_kwh"], hours, delta=1)
            self.assertAlmostEqual(
                salong["tibber"]["el_cost_ex_moms"],
                gardshus["tibber"]["el_cost_ex_moms"],
                delta=3,
            )
            cell = data["monthly_cells"]["salong"]
            self.assertAlmostEqual(cell["estimated_kwh"], estimated, delta=2)

    def test_meter_reading_continues_from_the_real_meter(self) -> None:
        april = api._compute_month_data(2025, 4, FakeInflux())["area_meter_readings"]
        self.assertAlmostEqual(april["salong"], april["gardshus"], delta=1)


class PricedInTheRightHourInflux(FakeInflux):
    """Every meter only runs 17:30-17:45. That quarter costs 9, the rest of the
    hour 5 and all other hours 1 SEK/kWh."""

    def query_points(self, sensor, start, end) -> tuple[np.ndarray, np.ndarray]:
        index = pd.date_range(start, end, freq="15min")
        price = np.where(index.hour == 17, np.where(index.minute == 30, 9.0, 5.0), 1.0)
        # The sensor changes a little after the quarter starts.
        return api._to_epoch(index) + 50, price

    def query_meter(self, sensor, start, end, max_kw=25.0, **_: object) -> MeterSeries:
        index = pd.date_range(start, end, freq="15min")
        used = (index.hour == 17) & (index.minute == 45)
        return MeterSeries.from_points(
            api._to_epoch(index), 1000 + np.cumsum(used * 3.0), max_kw
        )


class RightHourTest(unittest.TestCase):
    def setUp(self) -> None:
        api._month_cache.clear()
        self.addCleanup(api._month_cache.clear)

    def test_all_usage_is_placed_and_priced_when_it_happened(self) -> None:
        df = api._compute_month_data(2025, 5, PricedInTheRightHourInflux())["df"]
        for key, kwh in (("gardshus", 3), ("salong", 3), ("billaddning", 3),
                         ("varmepump", 6), ("total", 3)):
            with self.subTest(key):
                by_hour = df[f"{key}_consumption"].groupby(df.index.hour).sum()
                self.assertAlmostEqual(by_hour[17], 31 * kwh)
                self.assertAlmostEqual(by_hour.sum(), 31 * kwh)
                self.assertAlmostEqual(df[f"{key}_price"][df.index.hour == 17].mean(), 9)
                if key != "total":
                    self.assertAlmostEqual(df[f"{key}_cost"].sum(), 31 * kwh * 9)


if __name__ == "__main__":
    unittest.main()
