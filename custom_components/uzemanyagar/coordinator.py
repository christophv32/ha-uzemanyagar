"""Collects the prices, keeps the weekly history and tells about the changes."""
from __future__ import annotations

from datetime import date
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import FuelApi, FuelApiError
from .const import CONF_COUNTRIES, CONF_TANK, DEFAULT_TANK, DOMAIN, EVENT_CHANGE, FUELS, UPDATE_INTERVAL
from .parser import in_huf, month_name, neighbours, next_month, rate_for

_LOGGER = logging.getLogger(__name__)
_KEEP_WEEKS = 60


class FuelCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Data by fuel."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self._api = FuelApi(async_get_clientsession(hass))
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._saved: dict[str, Any] | None = None
        self.countries: list[str] = entry.options.get(CONF_COUNTRIES, [])
        self.tank: int = int(entry.options.get(CONF_TANK, DEFAULT_TANK))

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        if self._saved is None:
            self._saved = await self._store.async_load() or {}
        saved = self._saved
        saved.setdefault("weeks", {})
        errors = []
        try:
            day, eur = await self._api.bulletin()
            prices = in_huf(eur, rate_for(await self._api.rates(), day))
            self._new_week(day, prices)
            saved["prices"] = prices
        except FuelApiError as err:
            errors.append(str(err))
        try:
            saved["nav"] = {**saved.get("nav", {}), **await self._api.nav()}
        except FuelApiError as err:
            errors.append(str(err))
        for error in errors:
            _LOGGER.warning("Source not available, keeping the last data: %s", error)
        if not saved.get("prices") and not saved.get("nav"):
            raise UpdateFailed("; ".join(errors))
        self._new_nav_month()
        self._store.async_delay_save(lambda: saved, 1)
        return {fuel: self._fuel(fuel) for fuel in FUELS}

    def _new_week(self, day: date, prices: dict[str, dict[str, float]]) -> None:
        weeks, key = self._saved["weeks"], day.isoformat()
        before = max(weeks, default=None)
        weeks[key] = prices["Hungary"]
        for old in sorted(weeks)[:-_KEEP_WEEKS]:
            del weeks[old]
        if before and key > before:
            self._tell("heti", prices["Hungary"], weeks[before], key)

    def _new_nav_month(self) -> None:
        nav = self._saved.get("nav", {})
        today = dt_util.now().date()
        this, coming = today.strftime("%Y-%m"), next_month(today)
        if coming not in nav or self._saved.get("told") == coming:
            return
        self._saved["told"] = coming
        if this in nav:
            self._tell("nav", nav[coming], nav[this], coming)

    def _tell(self, kind: str, new: dict[str, float], old: dict[str, float], when: str) -> None:
        change = {f: round(new[f] - old[f], 1) for f in FUELS if f in new and f in old}
        parts = [f"{FUELS[f]} {_signed(c)} Ft" for f, c in change.items() if round(c)]
        self.hass.bus.async_fire(
            EVENT_CHANGE,
            {
                "tipus": kind,
                "ervenyes": when,
                "honap": month_name(when) if kind == "nav" else None,
                "arak": {f: new[f] for f in FUELS if f in new},
                "valtozas": change,
                "szoveg": ", ".join(parts) or "nem változott",
            },
        )

    def _fuel(self, fuel: str) -> dict[str, Any]:
        saved = self._saved
        weeks = {d: p[fuel] for d, p in sorted(saved["weeks"].items()) if fuel in p}
        nav = {m: p[fuel] for m, p in sorted(saved.get("nav", {}).items()) if fuel in p}
        today = dt_util.now().date()
        this, coming = today.strftime("%Y-%m"), next_month(today)
        days = list(weeks)
        price = weeks[days[-1]] if days else None
        # a gap in the bulletin (holidays) is not a weekly change
        steady = len(days) > 1 and (date.fromisoformat(days[-1]) - date.fromisoformat(days[-2])).days <= 15
        return {
            "ar": price,
            "datum": days[-1] if days else None,
            "valtozas": round(price - weeks[days[-2]], 1) if steady else None,
            "tele_tank": round(price * self.tank) if price else None,
            "tank": self.tank,
            "orszagok": neighbours(saved.get("prices", {}), fuel, self.countries),
            "hetek": [[d, p] for d, p in weeks.items()],
            "nav": nav.get(this),
            "nav_honap": month_name(this),
            "nav_kovetkezo": nav.get(coming),
            "nav_kovetkezo_honap": month_name(coming),
            "nav_valtozas": nav[coming] - nav[this] if coming in nav and this in nav else None,
            "nav_elozmeny": [[m, p] for m, p in nav.items()][-14:],
        }


def _signed(value: float) -> str:
    return f"{'+' if value > 0 else '−'}{abs(round(value))}"
