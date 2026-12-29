# Changelog

All notable changes to HomeAnalytics will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.2] - 2026-12-29

### Changed

- **Faster updates** — Home Assistant downloads a finished image from GitHub instead of building the add-on itself. ([#4](https://github.com/johanzander/home-analytics/pull/4))

## [0.3.1] - 2026-12-29

### Fixed

- **The old page no longer stays after an update** — browsers could keep showing the previous version, for example without the "Jämförelse" menu. If you still see it, clear the browser's saved data for Home Assistant once. ([#3](https://github.com/johanzander/home-analytics/pull/3))

## [0.3.0] - 2026-12-29

**kWh and cost for past months change with this version**, mostly in months where logging was down.

After updating, check these sensors in the add-on configuration. Without `solar_production` and `grid_export`, Övrigt is wrong without any warning. Without the four `varmepump_…_varme` and `varmepump_…_varmvatten` sensors, the heat pump breakdown is hidden.

### Added

- **Jämförelse** — monthly kWh per area, year against year. ([#2](https://github.com/johanzander/home-analytics/pull/2))
- **Heat pump breakdown** — compressor and immersion heater, for heating and hot water. ([#2](https://github.com/johanzander/home-analytics/pull/2))
- **Estimated usage is shown** — in the monthly report, in Jämförelse and on the invoice screen, but not in the invoice PDF. ([#2](https://github.com/johanzander/home-analytics/pull/2))

### Fixed

- **Heat pump** — junk values and counter restarts no longer give absurd figures. ([#2](https://github.com/johanzander/home-analytics/pull/2))
- **Usage is priced in the right hour** — it was priced one hour late for every area. ([#2](https://github.com/johanzander/home-analytics/pull/2))
- **Quarterly electricity prices** — cost is calculated per quarter, not from the first quarter of each hour. ([#2](https://github.com/johanzander/home-analytics/pull/2))
- **Outages across a month boundary** — usage while logging was down is now included and priced in the monthly report and on invoices. ([#2](https://github.com/johanzander/home-analytics/pull/2))
- **EV charging** — usage is placed just before each reading, as the charger only reports while charging. ([#2](https://github.com/johanzander/home-analytics/pull/2))
- **Övrigt** — now takes solar and exported electricity into account. ([#2](https://github.com/johanzander/home-analytics/pull/2))

## [0.2.4] - 2026-09-09

### Changed

- **InfluxDB is queried with InfluxQL** — replaces the Flux API. ([#1](https://github.com/johanzander/home-analytics/pull/1))
- **32-bit systems are no longer supported** — `armhf`, `armv7` and `i386` were removed. ([#1](https://github.com/johanzander/home-analytics/pull/1))

### Fixed

- **The add-on builds again on current Home Assistant base images.** ([#1](https://github.com/johanzander/home-analytics/pull/1))

## [0.2.3] - 2026-03-01

### Fixed

- Usage reported late is spread out only after faulty readings have been removed.

## [0.2.2] - 2026-03-01

### Fixed

- Sudden faulty jumps are detected for all areas and for the total.

## [0.2.1] - 2026-03-01

### Fixed

- The report works when the total consumption sensor is missing, and a finished month is no longer shown as in progress.

## [0.2.0] - 2026-02-13

### Added

- **Invoices** — monthly breakdown per area, with PDF export and saved sender and recipient details.
- **Monthly report** — costs split into Tibber and E.ON, spot price and markup per area, and progress for the current month.
