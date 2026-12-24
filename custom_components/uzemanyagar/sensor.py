"""Weekly average prices, the monthly prices of NAV and the price of a full tank by car."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ID, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONF_CARS, CONF_FUEL, CONF_TANK, DOMAIN, FUELS
from .coordinator import FuelCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: FuelCoordinator = entry.runtime_data
    cars = [CarSensor(coordinator, entry, car) for car in entry.options.get(CONF_CARS, [])]
    # the sensors of the removed cars go too
    registry, keep = er.async_get(hass), {car.unique_id for car in cars}
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.unique_id.startswith(f"{entry.entry_id}_auto_") and entity.unique_id not in keep:
            registry.async_remove(entity.entity_id)
    async_add_entities([*(cls(coordinator, entry, fuel) for fuel in FUELS for cls in (PriceSensor, NavSensor)), *cars])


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


class CarSensor(_FuelSensor):
    """What a full tank costs for one car."""

    _attr_icon = "mdi:car"
    _attr_native_unit_of_measurement = "Ft"

    def __init__(self, coordinator: FuelCoordinator, entry: ConfigEntry, car: dict[str, Any]) -> None:
        super().__init__(coordinator, entry, car[CONF_FUEL])
        self.tank = int(car[CONF_TANK])
        self._attr_unique_id = f"{entry.entry_id}_auto_{car[CONF_ID]}"
        self._attr_translation_key = "auto"  # the card finds the cars by this
        self._attr_name = car[CONF_NAME]

    @property
    def native_value(self) -> int | None:
        price = self.reading["ar"]
        return round(price * self.tank) if price else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        r = self.reading
        return {"auto": self._attr_name, "uzemanyag": self.fuel, "tank": self.tank, "literar": r["ar"], "datum": r["datum"]}
