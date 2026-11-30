# Show the previous forecast next to the published prices

Status: approved

Issue: #26. Server side: the forecast module's own issue ("Add `previous` to /v1/forecast"), tracked in the server
repository.

## Goal

Let the user compare the forecast with what was actually published: for the hours that already have a day-ahead
price, the card can draw the last forecast made before that price was known.

## Client contract

`GET /v1/forecast` may contain an optional `previous` list:

```json
"previous": [
  {"start": "2026-11-30T00:00:00+01:00", "end": "2026-11-30T00:15:00+01:00", "value": 0.131, "p10": 0.098, "p90": 0.176}
]
```

- Same shape as a forecast point (`start`, `end`, `value`, `p10`, `p90`; the `h` field is not sent). Bare price
  in EUR/kWh.
- It covers the published hours of today and tomorrow (at most 192 points). The `schema` stays `1`.
- Absent, `null` or `[]` all mean "no previous forecast". A server that does not know the field keeps working,
  and a client that does not know it ignores it.
- `previous` is optional data: when it is malformed (not a list, bad point) the integration drops it, logs a
  debug message and keeps the rest of the forecast. It never makes a fetch fail or trigger a failover.
- The `days` parameter does not touch `previous`.

## Integration

### Core (`core/`)

- `core/models.py`: `Forecast.previous: tuple[PricePoint, ...] = ()`; `_parse` reads it with the same point
  parser as `forecast` (with `h` unset), inside a try/except that falls back to `()`. `limited_to` leaves it alone.
- `core/pricing.py`: `PriceCalculator.apply` also maps `previous` through `_point`, so surcharges, VAT and the
  formula variant of each hour apply exactly as for `known` and `points`.

### Sensor

- New attribute `previous` (list of point dicts, same `_dump` as `forecast`), only added when the list is not
  empty. Added to `_unrecorded_attributes` next to `known` and `forecast`.
- State, `_current()` and the statistics sensors do not use `previous`.

### Providers, coordinator

No change: `RemoteProvider` returns whatever `Forecast.from_dict` parses, the coordinator passes it on.

## Card

- Option `show_previous_forecast` (boolean, default `false`). The visual editor gets a switch in `ha-form`
  (`boolean` selector) with en/nl labels. Missing key = `false`, so existing dashboards are unchanged.
- Off, or no `previous` attribute: the card is drawn exactly as today (same SVG, no legend row, same y scale).
- On: `chart-core.js` gets `toPoints` reuse for `a.previous`, and the draw adds, behind the known line:
  - a dashed line (`stepPath`) in `--secondary-text-color`, so it differs from the primary-coloured forecast;
  - a P10-P90 band (`bandPolygon`) in the same colour at low opacity (0.10), drawn only for points that have
    `p10`/`p90`. The band has no separate option: it is part of "the previous forecast".
  - a legend row under the chart with three entries (published, forecast, previous forecast). The legend only
    exists in this mode; it is the only addition, so the off state stays pixel-identical.
- `yScale` takes `previous` into account when the option is on, so the line is never clipped. The tooltip shows
  the previous value for the hovered quarter hour when there is one. The per-day table is unchanged (it describes
  published prices and the forecast, not the comparison).
- Zoom/pan, `forecast_days` and `visibleSlice` apply to `previous` like to `known`.

## Translations and docs

- The integration has no new translation keys. The card has its own `LABELS` (en + nl): new `previous`
  ("previous forecast" / "eerdere verwachting") and `showPrevious` (editor switch label).
- `docs/entities.md` (attribute), `docs/card.md` (option, behaviour), `docs/architecture.md` (class diagram:
  `Forecast.previous`, `PriceCalculator`, `ChartCore`; sequence diagram of the card draw), README feature list.
- Screenshots (English, light theme, made-up data, mock server with a `previous` list): the editor with the new
  switch, the card with the option on (`docs/images/card-previous-forecast.png`,
  `docs/images/card-editor-previous.png`); the existing editor screenshot is refreshed.

## Tests

- `core`: parsing with/without `previous`, malformed `previous` dropped without error, pricing applied to
  `previous`, `limited_to` unchanged.
- Sensor: attribute present only with data, in `_unrecorded_attributes`, all-in values.
- Card (`node --test` on `chart-core.js`): y scale with `previous`, slice and cut behaviour.
- The mock server of the screenshot workflow gets a `previous` list.

## Out of scope

History longer than two days, a configurable number of days, local storage of forecasts in the integration,
server details.
