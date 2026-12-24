"""Config flow: tank size, the countries to compare with and the cars."""
from __future__ import annotations

from typing import Any
from uuid import uuid4

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ID, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_CARS, CONF_COUNTRIES, CONF_FUEL, CONF_TANK, DEFAULT_TANK, DOMAIN, FUELS
from .parser import COUNTRIES

_NEIGHBOURS = ["Austria", "Slovakia", "Romania", "Croatia", "Slovenia"]

_TANK = selector.NumberSelector(
    selector.NumberSelectorConfig(min=5, max=200, step=1, unit_of_measurement="l", mode=selector.NumberSelectorMode.BOX)
)


def _schema(d: dict[str, Any]) -> vol.Schema:
    options = [
        selector.SelectOptionDict(value=c, label=name)
        for c, name in sorted(COUNTRIES.items(), key=lambda i: i[1].replace("Í", "I").replace("É", "E"))
        if c != "Hungary"
    ]
    return vol.Schema(
        {
            vol.Required(CONF_TANK, default=d.get(CONF_TANK, DEFAULT_TANK)): _TANK,
            vol.Optional(CONF_COUNTRIES, default=d.get(CONF_COUNTRIES, _NEIGHBOURS)): selector.SelectSelector(
                selector.SelectSelectorConfig(options=options, multiple=True, mode=selector.SelectSelectorMode.DROPDOWN)
            ),
        }
    )


def _car_schema(d: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=d.get(CONF_NAME, vol.UNDEFINED)): selector.TextSelector(),
            vol.Required(CONF_FUEL, default=d.get(CONF_FUEL, "benzin")): selector.SelectSelector(
                selector.SelectSelectorConfig(options=list(FUELS), translation_key=CONF_FUEL)
            ),
            vol.Required(CONF_TANK, default=d.get(CONF_TANK, DEFAULT_TANK)): _TANK,
        }
    )


def _pick_schema(cars: list[dict[str, Any]], *, multiple: bool) -> vol.Schema:
    options = [selector.SelectOptionDict(value=c[CONF_ID], label=c[CONF_NAME]) for c in cars]
    return vol.Schema(
        {
            vol.Required(CONF_CARS): selector.SelectSelector(
                selector.SelectSelectorConfig(options=options, multiple=multiple, mode=selector.SelectSelectorMode.LIST)
            )
        }
    )


class FuelConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Üzemanyagár", data={}, options=user_input)
        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return FuelOptionsFlow()


class FuelOptionsFlow(OptionsFlow):
    """The general settings and the list of cars, each saved without touching the other."""

    _car: dict[str, Any] | None = None

    @property
    def _cars(self) -> list[dict[str, Any]]:
        return self.config_entry.options.get(CONF_CARS, [])

    def _save(self, changes: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **changes})

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init", menu_options=["settings", "add_car", *(["edit_car", "remove_car"] if self._cars else [])]
        )

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self._save(user_input)
        return self.async_show_form(step_id="settings", data_schema=_schema(dict(self.config_entry.options)))

    async def async_step_add_car(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self._car_form("add_car", {}, user_input)

    async def async_step_edit_car(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._car = next(c for c in self._cars if c[CONF_ID] == user_input[CONF_CARS])
        elif len(self._cars) == 1:
            self._car = self._cars[0]
        else:
            return self.async_show_form(step_id="edit_car", data_schema=_pick_schema(self._cars, multiple=False))
        return await self.async_step_car()

    async def async_step_car(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self._car_form("car", self._car, user_input)

    async def async_step_remove_car(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self._save({CONF_CARS: [c for c in self._cars if c[CONF_ID] not in user_input[CONF_CARS]]})
        return self.async_show_form(step_id="remove_car", data_schema=_pick_schema(self._cars, multiple=True))

    def _car_form(self, step: str, car: dict[str, Any], user_input: dict[str, Any] | None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            new = {**user_input, CONF_NAME: user_input[CONF_NAME].strip(), CONF_ID: car.get(CONF_ID) or uuid4().hex}
            taken = {c[CONF_NAME].casefold() for c in self._cars if c[CONF_ID] != new[CONF_ID]}
            if not new[CONF_NAME]:
                errors[CONF_NAME] = "name_missing"
            elif new[CONF_NAME].casefold() in taken:
                errors[CONF_NAME] = "name_taken"
            elif car:
                return self._save({CONF_CARS: [new if c[CONF_ID] == new[CONF_ID] else c for c in self._cars]})
            else:
                return self._save({CONF_CARS: [*self._cars, new]})
        return self.async_show_form(step_id=step, data_schema=_car_schema(user_input or car), errors=errors)
