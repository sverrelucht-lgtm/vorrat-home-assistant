"""Sensors for the Vorrat integration."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTR_ITEMS, ATTR_TOTAL_QUANTITY, DOMAIN
from .coordinator import VorratCoordinator

type VorratConfigEntry = ConfigEntry[VorratCoordinator]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VorratConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Vorrat sensors."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([VorratProductsSensor(coordinator), VorratQuantitySensor(coordinator)])


class VorratBaseSensor(CoordinatorEntity[VorratCoordinator], SensorEntity):
    """Common properties for Vorrat sensors."""

    _attr_has_entity_name = False
    _attr_device_info = DeviceInfo(
        identifiers={(DOMAIN, "pantry")},
        name="Vorrat Speisekammer",
        manufacturer="Vorrat",
        configuration_url="https://github.com/sverrelucht-lgtm/vorrat-home-assistant",
    )

    @property
    def pantry_items(self) -> list[dict]:
        """Return the latest products."""
        if not self.coordinator.data:
            return []
        return self.coordinator.data["items"]

    @property
    def total_quantity(self) -> int:
        """Return total product quantity."""
        return sum(item["quantity"] for item in self.pantry_items)


class VorratProductsSensor(VorratBaseSensor):
    """Number of distinct pantry entries, with a list of products."""

    _attr_name = "Vorrat Produkte"
    _attr_unique_id = "vorrat_pantry_products"
    _attr_icon = "mdi:food-apple"

    @property
    def native_value(self) -> int:
        return len(self.pantry_items)

    @property
    def native_unit_of_measurement(self) -> str:
        return "Produkte"

    @property
    def extra_state_attributes(self) -> dict:
        return {
            ATTR_ITEMS: self.pantry_items,
            ATTR_TOTAL_QUANTITY: self.total_quantity,
        }


class VorratQuantitySensor(VorratBaseSensor):
    """Total number of items stored in the pantry."""

    _attr_name = "Vorrat Menge"
    _attr_unique_id = "vorrat_pantry_quantity"
    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "Stück"

    @property
    def native_value(self) -> int:
        return self.total_quantity
