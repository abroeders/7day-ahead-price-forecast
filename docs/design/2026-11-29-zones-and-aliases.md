# Zones from the forecast module, and zone aliases (DE, LU)

Status: approved

Issues: #20 (zones read from the forecast module, adds BE), #21 (zone aliases: LU shares the DE market price).

## Goal

The integration has no hardcoded zone list. The setup form offers the zones the forecast module reports, so a new
zone (BE, DE, ...) needs no integration release. A zone without a price of its own (LU) is reported as an alias of
the zone whose market it shares (DE).

## Client contract

`GET /v1/zones` returns a list of zone details:

```json
[
  {"code": "NL", "name": "Netherlands", "timezone": "Europe/Amsterdam", "currency": "EUR"},
  {"code": "DE", "name": "Germany", "timezone": "Europe/Berlin", "currency": "EUR"},
  {"code": "LU", "name": "Luxembourg", "timezone": "Europe/Luxembourg", "currency": "EUR", "alias_of": "DE"}
]
```

- `alias_of` is optional. When present it is the `code` of another zone in the same list. The alias has no forecast
  of its own: the forecast is requested for the `alias_of` zone.
- A list without `alias_of` (older module) is valid: every zone is a regular zone.
- An `alias_of` that points to a code not in the list, or to another alias, is ignored (the entry is treated as
  a regular zone and a warning is logged); chains are not followed.
- `/v1/forecast?zone=<code>` is always called with the **resolved** code (`alias_of` when set, else `code`).

The server side of `alias_of` is tracked in the server repository; this integration only needs the field above.

## Integration

### Core (`core/`, no Home Assistant imports)

- `core/models.py`: new frozen dataclass `MarketZone(code, name, timezone, currency, alias_of=None)` with
  `forecast_zone` (property: `alias_of or code`) and `MarketZone.from_payload(...)` that validates types. The
  time-zone name is validated in the coordinator with `dt_util.async_get_time_zone` (loading a zone file blocks the
  event loop, so `core/` does not do it).
- `core/zones.py`: `parse_zones(payload) -> dict[str, MarketZone]` (skips malformed entries, resolves/validates
  aliases as described above) and `FALLBACK_ZONES = {"NL": MarketZone("NL", "Netherlands", "Europe/Amsterdam", "EUR")}`.

### Provider

- `ForecastProvider.zones() -> dict[str, MarketZone]` (new interface method, Strategy stays).
- `RemoteProvider.zones()` asks every server and merges the lists (first answer wins per code), because the servers
  may serve different zones while a new zone is rolled out; no usable list from any server raises `ForecastError`.
- `RemoteProvider.fetch()` fails over after a 404 too and raises `unknown zone` only when every server answered 404.

### Removed

`zones/` (`ZonePlugin`, `NetherlandsZone`, registry) is removed. `country` and `is_valid_price` are unused and go
with it. The price plausibility check is not replaced here (out of scope).

### Config flow

- User step: `provider.zones()`; on `ForecastError` use `FALLBACK_ZONES` and show a description placeholder/notice
  that the list could not be fetched.
- Option label: the zone name; for an alias `"<name> (same market as <name of alias_of>)"`, e.g.
  `Luxembourg (same market as Germany)`. Options sorted by name.
- `unique_id` stays the **selected** code, so a DE entry and an LU entry can coexist. The entry stores `zone`
  (the selected code) as before, so existing NL entries keep working unchanged.

### Coordinator

- Resolves the zone details at setup: `provider.zones()` (cached for the session, fallback NL when unreachable and
  the code is NL; otherwise `ConfigEntryNotReady`).
- Time zone for display and the day cut (`limited_to`) comes from the **selected** zone's `timezone`; the request
  goes out with `forecast_zone`.
- An invalid time-zone name gives a repair-free, clear error in the log and `ConfigEntryError`, no crash.
- Zone details are re-read on each hourly refresh at most once per day, so a zone removed by the module is noticed.

### Out of scope

Tariffs, taxes and grid fees per country (all-in price keeps configurable surcharges and VAT); other aliases than
those the module reports; per-zone settings beyond the module's fields.

## Tests

- `core`: `parse_zones` (regular, alias, dangling alias, alias chain, no alias info, malformed entry, invalid
  time zone).
- Provider: zones with failover (one server down, all down, invalid payload).
- Config flow: list from module, fallback with notice, DE and LU entries next to each other, duplicate rejected,
  existing NL entry loads unchanged.
- Coordinator: alias requests the target zone but uses the alias time zone; invalid time zone.

## Documentation

`docs/architecture.md` (class diagram: `MarketZone`, `parse_zones`, `ForecastProvider.zones`; remove `ZonePlugin`;
sequence for setup), `docs/configuration.md`, `docs/faq.md` (DE and LU share one market price; surcharges and VAT
are set per installation), the client contract, translations en + nl, screenshot of the zone form with DE and LU in
`docs/images/` (made-up demo data, mock server).

## Release

Two steps, one release each as `YEAR.MONTH.N`: #20 first (after the module serves zone details and BE), then #21
(after the module serves DE and `alias_of`).
