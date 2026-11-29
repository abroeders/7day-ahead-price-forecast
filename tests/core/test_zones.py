import pytest

from custom_components.day_ahead_price_forecast.core.errors import ForecastError
from custom_components.day_ahead_price_forecast.core.zones import FALLBACK_ZONES, parse_zones


def zone(code, tz="Europe/Amsterdam", **extra):
    return {"code": code, "name": code.title(), "timezone": tz, "currency": "EUR", **extra}


def test_regular_zones_without_alias_info():
    zones = parse_zones([zone("NL"), zone("DE", "Europe/Berlin")])
    assert set(zones) == {"NL", "DE"}
    assert zones["DE"].alias_of is None
    assert zones["DE"].forecast_zone == "DE"


def test_alias_requests_target():
    zones = parse_zones(
        [zone("DE", "Europe/Berlin"), zone("LU", "Europe/Luxembourg", alias_of="DE")]
    )
    assert zones["LU"].alias_of == "DE"
    assert zones["LU"].forecast_zone == "DE"
    assert zones["LU"].timezone == "Europe/Luxembourg"


def test_dangling_alias_is_ignored():
    zones = parse_zones([zone("LU", alias_of="DE")])
    assert zones["LU"].alias_of is None
    assert zones["LU"].forecast_zone == "LU"


def test_alias_chain_is_not_followed():
    zones = parse_zones([zone("DE"), zone("LU", alias_of="DE"), zone("XX", alias_of="LU")])
    assert zones["LU"].alias_of == "DE"
    assert zones["XX"].alias_of is None


def test_malformed_entries_are_skipped():
    zones = parse_zones([zone("NL"), "x", {"code": "BE"}, {**zone("FR"), "currency": 1}])
    assert set(zones) == {"NL"}


def test_not_a_list():
    with pytest.raises(ForecastError):
        parse_zones({"NL": zone("NL")})


def test_fallback_is_nl():
    assert FALLBACK_ZONES["NL"].timezone == "Europe/Amsterdam"
