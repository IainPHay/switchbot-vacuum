"""S20 voice volume."""
from __future__ import annotations

import math

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEVICE_TYPE_S20, DOMAIN
from .coordinator import SwitchBotS10Coordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry,
                            async_add_entities: AddEntitiesCallback) -> None:
    if entry.data.get("device_type") == DEVICE_TYPE_S20:
        async_add_entities([SwitchBotS20VoiceVolume(hass.data[DOMAIN][entry.entry_id])])


class SwitchBotS20VoiceVolume(CoordinatorEntity[SwitchBotS10Coordinator], NumberEntity):
    """Adjust the voice volume using the S20's observed 0-100 scale."""

    _attr_has_entity_name = True
    _attr_name = "Voice volume"
    _attr_icon = "mdi:volume-high"
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: SwitchBotS10Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_mac}_s20_voice_volume"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, coordinator.device_mac)})

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.data.get("voice_volume")
        return value if type(value) is int and 0 <= value <= 100 else None

    async def async_set_native_value(self, value: float) -> None:
        if type(value) not in (int, float) or not math.isfinite(value) or value != int(value):
            raise HomeAssistantError("Select a whole-number volume from 0 to 100")
        await self.coordinator.async_s20_set_volume(int(value))
