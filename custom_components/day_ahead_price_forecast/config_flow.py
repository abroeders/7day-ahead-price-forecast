"""Config flow: base controller per zone; sub-controllers as config subentries."""

from __future__ import annotations

import logging
from datetime import date, time
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    DateSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)

from .const import (
    CONF_ALLOW_NEGATIVE,
    CONF_FORECAST_DAYS,
    CONF_FORMULA,
    CONF_VARIANTS,
    CONF_ZONE,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_FORMULA,
    DEFAULT_SERVERS,
    DOMAIN,
    MAX_FORECAST_DAYS,
    SUBENTRY_CONTROLLER,
)
from .core.errors import ForecastError, FormulaError
from .core.formula import parse
from .core.models import MarketZone
from .core.variants import FormulaVariant
from .core.zones import FALLBACK_ZONES
from .providers.remote import RemoteProvider

_LOGGER = logging.getLogger(__name__)

ZONES_FAILED_NOTICE = {
    "en": "\n\n**The zone list could not be fetched from the forecast module; "
    "only the built-in zones are shown.**",
    "nl": "\n\n**De zonelijst kon niet bij de prijsverwachtingsmodule worden opgehaald; "
    "alleen de ingebouwde zones worden getoond.**",
}
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _days_selector() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(min=1, max=MAX_FORECAST_DAYS, step=1, mode=NumberSelectorMode.BOX)
    )


def _zone_options(zones: dict[str, MarketZone]) -> list[SelectOptionDict]:
    options = []
    for zone in sorted(zones.values(), key=lambda z: z.name.casefold()):
        label = zone.name
        if zone.alias_of:
            label = f"{zone.name} (same market as {zones[zone.alias_of].name})"
        options.append(SelectOptionDict(value=zone.code, label=label))
    return options


class DayAheadConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._zones: dict[str, MarketZone] = {}
        self._zones_failed = False

    async def _http_get(self, url: str, timeout: float) -> tuple[int, bytes]:
        session = async_get_clientsession(self.hass)
        async with session.get(url) as response:
            return response.status, await response.read()

    def _notice(self) -> str:
        return ZONES_FAILED_NOTICE.get(self.hass.config.language, ZONES_FAILED_NOTICE["en"])

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self._zones:
            try:
                self._zones = await RemoteProvider(DEFAULT_SERVERS, self._http_get).zones()
            except ForecastError as err:
                _LOGGER.warning("Cannot read the zones, using the built-in list: %s", err)
                self._zones = FALLBACK_ZONES
                self._zones_failed = True
        if user_input is not None and user_input[CONF_ZONE] in self._zones:
            await self.async_set_unique_id(user_input[CONF_ZONE])
            self._abort_if_unique_id_configured()
            zone = self._zones[user_input[CONF_ZONE]]
            data = {**user_input, CONF_FORECAST_DAYS: int(user_input[CONF_FORECAST_DAYS])}
            return self.async_create_entry(title=zone.name, data=data)
        schema = vol.Schema(
            {
                vol.Required(CONF_ZONE): SelectSelector(
                    SelectSelectorConfig(options=_zone_options(self._zones))
                ),
                vol.Required(CONF_FORECAST_DAYS, default=DEFAULT_FORECAST_DAYS): _days_selector(),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            description_placeholders={"zones_notice": self._notice() if self._zones_failed else ""},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry, data_updates={CONF_FORECAST_DAYS: int(user_input[CONF_FORECAST_DAYS])}
            )
        current = entry.data.get(CONF_FORECAST_DAYS, DEFAULT_FORECAST_DAYS)
        schema = vol.Schema({vol.Required(CONF_FORECAST_DAYS, default=current): _days_selector()})
        return self.async_show_form(step_id="reconfigure", data_schema=schema)

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_CONTROLLER: ControllerSubentryFlow}


def variant_from_dict(item: dict[str, Any]) -> FormulaVariant:
    """Build a FormulaVariant from its stored (JSON) form."""
    weekdays = item.get("weekdays")
    return FormulaVariant(
        formula=item[CONF_FORMULA],
        valid_from=date.fromisoformat(item["valid_from"]) if item.get("valid_from") else None,
        start_time=time.fromisoformat(item["start_time"]) if item.get("start_time") else None,
        end_time=time.fromisoformat(item["end_time"]) if item.get("end_time") else None,
        weekdays=frozenset(WEEKDAYS.index(d) for d in weekdays) if weekdays else None,
    )


class ControllerSubentryFlow(ConfigSubentryFlow):
    """Add or reconfigure a sub-controller: formula, negative-price switch and variants."""

    def __init__(self) -> None:
        self._name = ""
        self._data: dict[str, Any] = {}
        self._reconfigure = False

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        return await self._main("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        if not self._reconfigure:
            self._reconfigure = True
            sub = self._get_reconfigure_subentry()
            self._name = sub.title
            self._data = {
                CONF_FORMULA: sub.data[CONF_FORMULA],
                CONF_ALLOW_NEGATIVE: sub.data[CONF_ALLOW_NEGATIVE],
                CONF_VARIANTS: list(sub.data.get(CONF_VARIANTS, [])),
            }
        return await self._main("reconfigure", user_input)

    async def _main(self, step_id: str, user_input: dict[str, Any] | None) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                parse(user_input[CONF_FORMULA])
            except FormulaError:
                errors[CONF_FORMULA] = "invalid_formula"
            else:
                self._name = user_input["name"].strip()
                self._data[CONF_FORMULA] = user_input[CONF_FORMULA].strip()
                self._data[CONF_ALLOW_NEGATIVE] = user_input[CONF_ALLOW_NEGATIVE]
                self._data.setdefault(CONF_VARIANTS, [])
                return await self.async_step_variants()
        values = user_input or {
            "name": self._name,
            CONF_FORMULA: self._data.get(CONF_FORMULA, DEFAULT_FORMULA),
            CONF_ALLOW_NEGATIVE: self._data.get(CONF_ALLOW_NEGATIVE, True),
        }
        schema = vol.Schema(
            {
                vol.Required("name", default=values["name"]): TextSelector(),
                vol.Required(CONF_FORMULA, default=values[CONF_FORMULA]): TextSelector(),
                vol.Required(CONF_ALLOW_NEGATIVE, default=values[CONF_ALLOW_NEGATIVE]): (
                    BooleanSelector()
                ),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)

    async def async_step_variants(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        options = ["add_variant", "done"]
        if self._data[CONF_VARIANTS]:
            options.insert(1, "clear_variants")
        return self.async_show_menu(
            step_id="variants",
            menu_options=options,
            description_placeholders={"count": str(len(self._data[CONF_VARIANTS]))},
        )

    async def async_step_clear_variants(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        self._data[CONF_VARIANTS] = []
        return await self.async_step_variants()

    async def async_step_add_variant(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            item = {k: v for k, v in user_input.items() if v not in (None, "", [])}
            try:
                parse(item[CONF_FORMULA])
            except FormulaError:
                errors[CONF_FORMULA] = "invalid_formula"
            if ("start_time" in item) != ("end_time" in item):
                errors["start_time"] = "time_range"
            if not errors:
                self._data[CONF_VARIANTS].append(item)
                return await self.async_step_variants()
        schema = vol.Schema(
            {
                vol.Required(CONF_FORMULA): TextSelector(),
                vol.Optional("valid_from"): DateSelector(),
                vol.Optional("start_time"): TimeSelector(),
                vol.Optional("end_time"): TimeSelector(),
                vol.Optional("weekdays"): SelectSelector(
                    SelectSelectorConfig(
                        options=WEEKDAYS,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,  # keeps Monday..Sunday order
                        translation_key="weekday",
                    )
                ),
            }
        )
        return self.async_show_form(step_id="add_variant", data_schema=schema, errors=errors)

    async def async_step_done(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        if self._reconfigure:
            return self.async_update_and_abort(
                self._get_entry(),
                self._get_reconfigure_subentry(),
                title=self._name,
                data=self._data,
            )
        return self.async_create_entry(title=self._name, data=self._data)
