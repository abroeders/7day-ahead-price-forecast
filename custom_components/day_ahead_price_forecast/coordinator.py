"""Coordinator: one forecast refresh per base controller, shared by its sub-controllers."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, tzinfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_FORECAST_DAYS,
    CONF_ZONE,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_SERVERS,
    DOMAIN,
    UPDATE_INTERVAL,
)
from .core.errors import ForecastError
from .core.models import Forecast, MarketZone
from .core.zones import FALLBACK_ZONES
from .providers.base import ForecastProvider
from .providers.remote import RemoteProvider

_LOGGER = logging.getLogger(__name__)

ZONES_MAX_AGE = timedelta(days=1)

type ForecastConfigEntry = ConfigEntry[ForecastCoordinator]


class ForecastCoordinator(DataUpdateCoordinator[Forecast]):
    """Fetches the bare market price forecast of one zone."""

    config_entry: ForecastConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ForecastConfigEntry,
        provider: ForecastProvider | None = None,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_ZONE]}",
            update_interval=UPDATE_INTERVAL,
        )
        self.zone: str = entry.data[CONF_ZONE]
        self.forecast_days: int = entry.data.get(CONF_FORECAST_DAYS, DEFAULT_FORECAST_DAYS)
        self._provider = provider or RemoteProvider(DEFAULT_SERVERS, self._http_get)
        self.zone_info: MarketZone | None = None
        self._tz: tzinfo = dt_util.UTC
        self._zones_read: datetime | None = None

    async def _http_get(self, url: str, timeout: float) -> tuple[int, bytes]:
        session = async_get_clientsession(self.hass)
        async with session.get(url) as response:
            return response.status, await response.read()

    @property
    def node(self) -> str | None:
        """Node that served the last successful refresh."""
        return getattr(self._provider, "last_node", None)

    async def _async_setup(self) -> None:
        try:
            zones = await self._provider.zones()
        except ForecastError as err:
            if self.zone not in FALLBACK_ZONES:
                raise ConfigEntryNotReady(f"cannot read the zones: {err}") from err
            _LOGGER.warning(
                "Cannot read the zones (%s); using the built-in zone %s", err, self.zone
            )
            zones = FALLBACK_ZONES
        else:
            self._zones_read = dt_util.utcnow()
        zone = zones.get(self.zone)
        if zone is None:
            raise ConfigEntryNotReady(f"zone {self.zone} is not offered by the forecast module")
        tz = await dt_util.async_get_time_zone(zone.timezone)
        if tz is None:
            _LOGGER.error("Zone %s has an invalid time zone: %r", self.zone, zone.timezone)
            raise ConfigEntryError(f"invalid time zone {zone.timezone!r} for zone {self.zone}")
        self.zone_info = zone
        self._tz = tz

    async def _refresh_zones(self) -> None:
        """Re-read the zone list at most once a day, so a removed zone is noticed."""
        now = dt_util.utcnow()
        if self._zones_read is None or now - self._zones_read < ZONES_MAX_AGE:
            return
        try:
            zones = await self._provider.zones()
        except ForecastError as err:
            _LOGGER.debug("Cannot re-read the zones: %s", err)
            return
        self._zones_read = now
        if self.zone not in zones:
            raise UpdateFailed(f"zone {self.zone} is no longer offered by the forecast module")
        self.zone_info = zones[self.zone]

    async def _async_update_data(self) -> Forecast:
        await self._refresh_zones()
        assert self.zone_info is not None
        try:
            forecast = await self._provider.fetch(self.zone_info.forecast_zone, self.forecast_days)
        except ForecastError as err:
            raise UpdateFailed(str(err)) from err
        # A server that ignores the days parameter still gives the same result.
        return forecast.limited_to(self.forecast_days, self._tz)
