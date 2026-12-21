"""S20 carpet mode control."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEVICE_TYPE_S20, DOMAIN
from .coordinator import SwitchBotS10Coordinator
from .s20 import PROP_CARPET_MODE


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    if entry.data.get("device_type") == DEVICE_TYPE_S20:
        async_add_entities([SwitchBotS20CarpetMode(hass.data[DOMAIN][entry.entry_id])])


class SwitchBotS20CarpetMode(CoordinatorEntity[SwitchBotS10Coordinator], SwitchEntity):
    """Enable the S20's carpet mode without starting cleaning."""

    _attr_has_entity_name = True
    _attr_name = "Carpet mode"
    _attr_icon = "mdi:rug"

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_mac}_s20_carpet_mode"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.device_mac)})

    @property
    def is_on(self) -> bool | None:
        value = self.coordinator.data.get("carpet_mode")
        return value if type(value) is bool else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_s20_set_carpet_setting(PROP_CARPET_MODE, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_s20_set_carpet_setting(PROP_CARPET_MODE, False)
