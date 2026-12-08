# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow Home Assistant's scheme: `YEAR.MONTH.N`.

## [Unreleased]

### Added

- France (`FR`) is listed as an available zone, and `hacs.json` declares the supported countries.

### Changed

- The card writes dates and times in the format of the region of your browser, for example `maandag 30 november`
  and `23:00` in the Netherlands, instead of `Mon, Nov 30` and `11:00 PM`. An explicit 12 or 24 hour choice in your
  Home Assistant profile still wins.

## [2026.11.6] - 2026-11-30

### Added

- The sensors get a `previous` attribute with the last forecast made before the day-ahead prices of today and
  tomorrow were published (when the forecast module sends it), and the card can draw it next to the published
  prices (`show_previous_forecast`, off by default) (#26).

## [2026.11.5] - 2026-11-30

### Fixed

- The setup form offers the zones of all servers together instead of those of one random server, and a forecast
  request tries the next server after a 404, so a zone that is not yet served everywhere can still be chosen.

### Added

- The zones are read from the forecast module (`GET /v1/zones`) instead of a built-in list, so new zones need no
  integration update. The setup form falls back to Netherlands with a notice when the list cannot be fetched.
  Zones may carry an optional `alias_of` to share the forecast of another zone.
- Optional zone aliases: when the module marks a zone as sharing the market of another zone, the form adds
  *(same market as ...)* to its name; the alias keeps its own time zone.
- A badge with the latest release on the documentation home page and in the README; it updates itself with every
  release.

### Removed

- The built-in zone plugins (`zones` package).

## [2026.11.4] - 2026-11-28

### Changed

- Installation: the integration is in the Marketplace by default, so the steps no longer start with *Add from
  link*. HACS (default catalog, no custom repository) is described for Home Assistant 2026.3 to 2026.10.

### Added

- Base controller setting *Forecast days* (1 to 7, default 7), also in **Reconfigure**. The integration asks the
  forecast service for only that many days (`days` query parameter) and the forecast sensors have a
  `forecast_days` attribute. The Lovelace card cannot show more days than this setting.

## [2026.11.3] - 2026-11-27

### Added

- A test that runs the integration's lifecycle under `blockbuster`, so a blocking call in the event loop fails
  the build.
- SonarCloud analysis settings, a minimum test coverage of 94% in CI and weekly Dependabot updates of the
  GitHub Actions.
- Docs: a script that finds the cheapest block of consecutive hours in the coming days.

### Changed

- Installation: the steps describe the built-in Marketplace (*Add from link*, with a My Home Assistant button) for
  Home Assistant 2026.11 and later; the HACS steps stay for older versions.

## [2026.11.2] - 2026-11-27

### Added

- Card: drag a box over the chart with the mouse to zoom in on that time range. Panning with the mouse is now
  `Shift` + drag; touch is unchanged.

### Fixed

- Card editor: the number of forecast days was not shown in recent Home Assistant versions; the editor now uses
  the standard form component.
- Card: dragging the chart with the mouse or a finger did not pan, because the start of the drag moved along
  with the pointer.

## [2026.11.1] - 2026-11-27

### Added

- Lovelace price chart card, served by the integration: published prices as a solid line, the forecast as a
  dashed line with a P10–P90 band per quarter hour, a hairline with tooltip, a now marker, a per-day table and
  a configurable number of forecast days, and zoom and pan on the time axis to see the quarter-hour steps.
  The card is installed with the integration and needs no resource to be added by hand.
- Documentation: a page for the card, automation and template examples (cheapest quarter hours and blocks of
  several hours, with and without the band) and an accuracy page with the measured deviations against the
  published day-ahead prices.

### Changed

- The documentation site now covers the integration only. Forecast day 1 is explicitly the first day after the
  published day-ahead prices.
- The README has screenshots, a feature list and the accuracy figures.

## [2026.11.0] - 2026-11-27

### Added

- First release. Day-ahead electricity price forecast for the 7 days after the last known price day, per quarter
  hour with a P10–P90 band, read from the forecast service with automatic failover between two servers.
- Config flow with a base controller per zone (Netherlands) and sub-controllers that apply your own surcharges,
  VAT and formula variants to the bare market price.
- Forecast sensor (prices and band as attributes), service state sensor and accuracy sensors (mean absolute
  error, bias, band coverage) per controller.
