# Architecture

Code structure of the integration, as UML (Mermaid). The forecast itself is made by the forecast module of the
Lectoraat Smart Energie of MNEXT; the integration only reads it.

## Classes
```mermaid
classDiagram
  class ForecastProvider {
    <<interface>>
    +fetch(zone, days) Forecast
    +zones() dict~str, MarketZone~
  }
  class RemoteProvider {
    -servers: list~str~
    +fetch(zone, days) Forecast
    +zones() dict~str, MarketZone~
  }
  class Forecast {
    +points: list~PricePoint~
    +known: list~PricePoint~
    +previous: list~PricePoint~
    +accuracy: dict
    +limited_to(days, tz) Forecast
  }
  class PricePoint {
    +start
    +end
    +value
    +p10
    +p90
  }
  class Formula {
    +evaluate(p) float
    +is_monotonic() bool
  }
  class FormulaParser {
    <<function parse>>
    +parse(text) Formula
  }
  class FormulaError {
    +message
    +position
  }
  class PriceCalculator {
    -variants: list~FormulaVariant~
    +allow_negative: bool
    +apply(forecast) Forecast
  }
  class FormulaVariant {
    +valid_from
    +start_time
    +end_time
    +weekdays
    +formula
    +matches(start) bool
  }
  class ForecastCoordinator {
    <<base controller>>
    +zone: str
    +zone_info: MarketZone
    +forecast_days: int
    +node: str
    -provider: ForecastProvider
    +refresh()
  }
  class ForecastSensor {
    <<sub-controller, config subentry>>
    -calculator: PriceCalculator
    +native_value: current price
    +attributes: known, forecast
  }
  class ServiceStateSensor {
    +native_value: ok / stale / unavailable
  }
  class AccuracySensor {
    <<diagnostic>>
    +metric: mae / bias / coverage
    +native_value: mean over the days
    +attributes: per_day, hours
  }
  class DayAheadConfigFlow {
    +zone options from provider.zones()
    +fallback: FALLBACK_ZONES and notice
  }
  class ControllerSubentryFlow {
    +validates formula
  }
  class MarketZone {
    <<frozen dataclass>>
    +code
    +name
    +timezone
    +currency
    +alias_of: str or None
    +forecast_zone: str
    +from_payload(item) MarketZone
  }
  class parse_zones {
    <<function>>
    +parse_zones(payload) dict~str, MarketZone~
    +FALLBACK_ZONES: NL
  }
  ForecastProvider <|.. RemoteProvider
  ForecastProvider ..> MarketZone
  RemoteProvider ..> parse_zones
  parse_zones ..> MarketZone
  ForecastCoordinator ..> MarketZone
  DayAheadConfigFlow ..> ForecastProvider
  ForecastCoordinator --> ForecastProvider
  ForecastSensor --> ForecastCoordinator
  ServiceStateSensor --> ForecastCoordinator
  AccuracySensor --> ForecastCoordinator
  ControllerSubentryFlow ..> FormulaParser
  ForecastSensor --> FormulaVariant
  FormulaVariant --> FormulaParser
  FormulaParser ..> Formula
  FormulaParser ..> FormulaError
  PriceCalculator --> FormulaVariant
  ForecastSensor --> PriceCalculator
  ForecastProvider ..> Forecast
  AccuracySensor ..> Forecast
  Forecast --> PricePoint
```

## Refresh with failover
```mermaid
sequenceDiagram
  participant C as ForecastCoordinator
  participant Sensors as Forecast sensors
  participant P as RemoteProvider
  participant S1 as Server (picked at random)
  participant S2 as Other server
  C->>P: fetch(zone, forecast_days)
  P->>P: shuffle server list
  P->>S1: GET forecast (days=N)
  alt answers and is fresh
    S1-->>P: forecast
  else error, time-out, too old or 404 (zone not served there yet)
    P->>S2: GET forecast
    S2-->>P: forecast
  end
  P-->>C: Forecast
  C->>C: limited_to(forecast_days)
  C-->>Sensors: listeners notified
  Sensors->>Sensors: each forecast sensor applies its formula
```

## Setup and zone resolution
The zone list comes from the forecast module: `RemoteProvider.zones()` asks every server and merges the answers, so a
zone that only one server serves yet is still offered. An alias zone (for example LU, `alias_of` DE) has no forecast of its
own: the forecast is requested for the target zone, while the time zone of the selected zone is used.
```mermaid
sequenceDiagram
  participant U as User
  participant F as DayAheadConfigFlow
  participant C as ForecastCoordinator
  participant P as RemoteProvider
  U->>F: add base controller
  F->>P: zones()
  alt module answers
    P-->>F: zones (parse_zones)
  else all servers fail
    F->>F: FALLBACK_ZONES and a notice
  end
  F-->>U: zone form, unique_id = selected code
  Note over C: setup of the entry
  C->>P: zones()
  alt unreachable and zone is NL
    C->>C: FALLBACK_ZONES
  else unreachable, other zone, or zone unknown
    C-->>C: ConfigEntryNotReady
  end
  C->>C: time zone of the selected zone (invalid: ConfigEntryError)
  C->>P: fetch(zone_info.forecast_zone, days)
```
The zone list is re-read at most once a day during the refresh, so a zone removed by the module is noticed.

## Sub-controller lifecycle
A sub-controller is a config subentry of the base controller entry. The config flow offers *Add sub-controller*
(name, formula, "prices can be negative") followed by a menu to add variants (formula plus optional start date,
time range and weekdays) and finish; every formula is parsed when submitted and rejected when invalid or
decreasing. Variants are stored as JSON in the subentry and turned into `FormulaVariant` objects by the sensor. Changing a subentry reloads the entry, which rebuilds the sensors.

```mermaid
stateDiagram-v2
  [*] --> Form: add / reconfigure
  Form --> Form: invalid formula
  Form --> Stored: valid
  Stored --> Loaded: entry reload
  Loaded --> Stored: reconfigure
  Stored --> [*]: delete
```

## Lovelace card
The card is a plain JavaScript web component served by the integration. `async_setup` registers the static path
and loads the module in every dashboard; the card reads the forecast sensor's attributes and draws an SVG.
Pure chart logic lives in `chart-core.js` (tested with `node --test`).

```mermaid
classDiagram
  class DayAheadPriceForecastCard {
    +setConfig(config)
    +hass
    -draw()
    -onPointerMove(event)
    -onWheel(event)
    -onPointerDown(event)
    -drawBox(x0, x1)
  }
  class DayAheadPriceForecastCardEditor {
    ha-form: entity + forecast_days (max from the sensor) + show_previous_forecast
  }
  class ChartCore {
    <<module>>
    +cutForecast()
    +clampDays()
    +integrationDays()
    +yScale()
    +stepPath()
    +bandPolygon()
    +dayStats()
    +nearestPoint()
    +visibleSlice()
    +clampView()
    +zoomView()
    +panView()
    +xTicks()
  }
  DayAheadPriceForecastCard ..> ChartCore
  DayAheadPriceForecastCard --> DayAheadPriceForecastCardEditor : getConfigElement
```

```mermaid
sequenceDiagram
  participant HA as Home Assistant
  participant Card
  participant Core as chart-core
  participant U as User
  HA->>Card: hass (sensor changed)
  Card->>Core: toPoints, integrationDays, clampDays, cutForecast(forecast_days)
  Card->>Core: yScale, stepPath, bandPolygon, dayStats
  Card->>Card: draw SVG, table and, when show_previous_forecast is on, the previous forecast (line, band, legend)
  U->>Card: pointermove
  Card->>Core: nearestPoint(time)
  Card->>Card: move hairline, show tooltip
  U->>Card: Ctrl+wheel, pinch, Shift+drag or buttons
  Card->>Core: zoomView / panView, clampView
  U->>Card: drag a box (mouse)
  Card->>Card: drawBox while dragging
  Card->>Core: clampView(box start, box end)
  Card->>Core: visibleSlice, yScale, xTicks
  Card->>Card: redraw the window
```

## Design patterns
| Pattern | Where |
|---|---|
| Strategy | `ForecastProvider` |
| Interpreter | `FormulaParser` |
| Module (pure functions) | `chart-core.js`, the logic of the card |
| Facade | `ForecastCoordinator` (one refresh shared by all sub-controllers) |
| Chain of fallbacks | server list in `RemoteProvider`, shuffled per refresh (load spreading) |
