"""Weekly average prices and the monthly prices of NAV."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN, FUELS
from .coordinator import FuelCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: FuelCoordinator = entry.runtime_data
    async_add_entities(cls(coordinator, entry, fuel) for fuel in FUELS for cls in (PriceSensor, NavSensor))


class _FuelSensor(CoordinatorEntity[FuelCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    _attr_native_unit_of_measurement = "Ft/l"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _prefix = ""

    def __init__(self, coordinator: FuelCoordinator, entry: ConfigEntry, fuel: str) -> None:
        super().__init__(coordinator)
        self.fuel = fuel
        self._attr_unique_id = f"{entry.entry_id}_{self._prefix}{fuel}"
        self._attr_translation_key = f"{self._prefix}{fuel}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}, name=entry.title, entry_type=DeviceEntryType.SERVICE
        )

    @property
    def reading(self) -> dict[str, Any]:
        return self.coordinator.data[self.fuel]


class PriceSensor(_FuelSensor):
    """Hungarian average at the pump, by the bulletin of the European Commission."""

    _attr_icon = "mdi:gas-station"
    _unrecorded_attributes = frozenset({"orszagok", "hetek"})

    @property
    def native_value(self) -> float | None:
        return self.reading["ar"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self.reading
        return {"uzemanyag": self.fuel} | {k: r[k] for k in ("datum", "valtozas", "tele_tank", "tank", "orszagok", "hetek")}


class NavSensor(_FuelSensor):
    """The price that can be used for the accounting of car use this month."""

    _attr_icon = "mdi:calculator-variant-outline"
    _prefix = "nav_"
    _unrecorded_attributes = frozenset({"elozmeny"})

    @property
    def native_value(self) -> int | None:
        return self.reading["nav"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self.reading
        return {
            "uzemanyag": self.fuel,
            "honap": r["nav_honap"],
            "kovetkezo": r["nav_kovetkezo"],
            "kovetkezo_honap": r["nav_kovetkezo_honap"],
            "valtozas": r["nav_valtozas"],
            "elozmeny": r["nav_elozmeny"],
        }
