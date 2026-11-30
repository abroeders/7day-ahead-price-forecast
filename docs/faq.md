# FAQ and troubleshooting

**The sensor shows *unknown*.** No price covers the current quarter hour yet; wait for the first refresh. If the
service state sensor says `unavailable`, Home Assistant cannot reach the servers.

**Service state `stale`.** The forecast is older than 3 hours on every server. The last forecast stays visible but
should be treated as unreliable.

**My formula is rejected.** Check that it only uses `P`, numbers, `+ - * /`, parentheses, `min` and `max`, and that
it does not decrease when `P` increases. `-P` and `1 - P` are therefore invalid.

**How do I fetch less data?** Lower *Forecast days* of the base controller (**Reconfigure** on the integration
page, see [Configuration](configuration.md#forecast-days)). The integration then asks the forecast service for only
those days (`days` query parameter, 1 to 7). The price chart card cannot show more days than you set.

**How do I compare the forecast with the published prices?** Switch on *Show the previous forecast* in the card
editor ([Previous forecast](card.md#previous-forecast)): the card then draws the forecast that was made before the
day-ahead prices of today and tomorrow were published, next to the published prices. The same data is the `previous`
attribute of the forecast sensors ([Entities](entities.md)). It is only there when the forecast module sends it, and
only for the published hours of today and tomorrow.

**Which zones can I choose?** The zones the forecast module reports, see [Available zones](configuration.md#available-zones). If the module cannot be reached when you
add the base controller, only Netherlands is offered, with a notice. Germany and
Luxembourg share one market price but are separate zones; surcharges and VAT are set per installation in the
formula.

**How do I chart the forecast?** Use the [price chart card](card.md); it needs no extra setup.

**Which price does the forecast describe?** The bare day-ahead market price in EUR/kWh per quarter hour. Taxes,
surcharges and VAT come from your formula.

**How accurate is it?** On average 1.6 ct/kWh off for the first forecast day (the day right after the published
day-ahead prices) and 2.5 ct/kWh for the seventh, see
[Accuracy](accuracy.md) and the [accuracy sensors](entities.md#accuracy-sensors). The error grows with the
horizon: day 1 mostly follows the known price level, by day 7 the weather forecast dominates and the band is wide.

**Where does the forecast come from?** It is made by a model of the Lectoraat Smart Energy of MNEXT.
