"""Parsing of the zone list of the forecast module."""

from __future__ import annotations

import logging
from typing import Any

from .errors import ForecastError
from .models import MarketZone

_LOGGER = logging.getLogger(__name__)

FALLBACK_ZONES: dict[str, MarketZone] = {
    "NL": MarketZone("NL", "Netherlands", "Europe/Amsterdam", "EUR")
}


def parse_zones(payload: Any) -> dict[str, MarketZone]:
    """Parse a /v1/zones payload; malformed entries and invalid aliases are skipped or ignored."""
    if not isinstance(payload, list):
        raise ForecastError("zones is not a JSON list")
    parsed: dict[str, MarketZone] = {}
    for item in payload:
        try:
            zone = MarketZone.from_payload(item)
        except ForecastError as err:
            _LOGGER.warning("Ignoring zone %r: %s", item, err)
            continue
        parsed.setdefault(zone.code, zone)
    zones: dict[str, MarketZone] = {}
    for code, zone in parsed.items():
        target = parsed.get(zone.alias_of) if zone.alias_of else None
        if zone.alias_of and (target is None or target.alias_of or zone.alias_of == code):
            _LOGGER.warning("Zone %s: ignoring alias_of %r", code, zone.alias_of)
            zone = MarketZone(code, zone.name, zone.timezone, zone.currency)
        zones[code] = zone
    return zones
