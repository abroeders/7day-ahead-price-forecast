# Day-Ahead Price Forecast

[![Release](https://img.shields.io/github/v/release/abroeders/7day-ahead-price-forecast)](https://github.com/abroeders/7day-ahead-price-forecast/releases)

A Home Assistant integration that forecasts the day-ahead electricity price per quarter hour for the **7 days
after the last known price day**, with a **P10–P90 uncertainty band**, and a Lovelace chart card that shows it. The
forecast is made by a model of the Lectoraat Smart Energy of MNEXT. No account or API key is needed.

**Zones (countries):** the Netherlands (`NL`), Belgium (`BE`), Germany (`DE`), France (`FR`) and Luxembourg
(`LU`, the same market price as Germany) are available. See [Available zones](configuration.md#available-zones).

| Page | What |
|---|---|
| [Installation](installation.md), [Configuration](configuration.md), [Entities](entities.md), [FAQ](faq.md) | the Home Assistant integration |
| [Automations and templates](automations.md) | find the cheapest quarter hours and blocks, start devices at the cheapest moment |
| [Accuracy](accuracy.md) | how far the forecast is off, checked against the published prices |
| [Price chart card](card.md) | the Lovelace card: published prices, dashed forecast, P10–P90 band, optional previous forecast, hairline and day table |

Add the [price chart card](card.md) to a dashboard to see it:

![The price chart card](images/card.png)

## Support

If this project is useful to you, please consider buying me a coffee. Your support lets me keep developing it.
Thank you!

<a href="https://www.buymeacoffee.com/abroeders"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="50"></a>
