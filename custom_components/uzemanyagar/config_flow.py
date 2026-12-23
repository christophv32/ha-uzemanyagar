"""Config flow: tank size and the countries to compare with."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_COUNTRIES, CONF_TANK, DEFAULT_TANK, DOMAIN
from .parser import COUNTRIES

_NEIGHBOURS = ["Austria", "Slovakia", "Romania", "Croatia", "Slovenia"]


def _schema(d: dict[str, Any]) -> vol.Schema:
    options = [
        selector.SelectOptionDict(value=c, label=name)
        for c, name in sorted(COUNTRIES.items(), key=lambda i: i[1].replace("Í", "I").replace("É", "E"))
        if c != "Hungary"
    ]
    return vol.Schema(
        {
            vol.Required(CONF_TANK, default=d.get(CONF_TANK, DEFAULT_TANK)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=200, step=1, unit_of_measurement="l", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(CONF_COUNTRIES, default=d.get(CONF_COUNTRIES, _NEIGHBOURS)): selector.SelectSelector(
                selector.SelectSelectorConfig(options=options, multiple=True, mode=selector.SelectSelectorMode.DROPDOWN)
            ),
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
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(step_id="init", data_schema=_schema(dict(self.config_entry.options)))
