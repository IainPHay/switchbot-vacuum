"""S20 voice-volume range, request and readback regression tests."""
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.switchbot_vacuum.number import SwitchBotS20VoiceVolume
from tests.test_s20 import s20_coordinator  # noqa: F401


@pytest.mark.asyncio
@pytest.mark.parametrize("volume", [-1, 101, True, None, "80", 71.5])
async def test_invalid_volume_is_rejected_before_network_access(s20_coordinator, volume):
    s20_coordinator._combo_route_request = AsyncMock()
    with pytest.raises(HomeAssistantError):
        await s20_coordinator.async_s20_set_volume(volume)
    s20_coordinator.async_get_properties.assert_not_awaited()
    s20_coordinator._combo_route_request.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("before,volume", [(80, 71), (71, 82), (82, 80)])
async def test_volume_request_matches_capture_and_only_updates_volume(s20_coordinator, before, volume):
    s20_coordinator.async_get_properties.side_effect = [{1039: before}, {1039: volume}]
    s20_coordinator._combo_route_request = AsyncMock()
    s20_coordinator.async_request_refresh = AsyncMock()
    with patch("custom_components.switchbot_vacuum.coordinator.time.time", return_value=1700000000.25):
        await s20_coordinator.async_s20_set_volume(volume)
    s20_coordinator._combo_route_request.assert_awaited_once_with("device/v1/shadow/set", {
        "timestamp": 1700000000250, "property": {"1039": volume}}, expected=100)
    assert s20_coordinator.async_get_properties.await_count == 2


@pytest.mark.parametrize("value", [None, True, "80", -1, 101])
def test_number_reports_invalid_volume_as_unknown(s20_coordinator, value):
    s20_coordinator.data = {"voice_volume": value}
    assert SwitchBotS20VoiceVolume(s20_coordinator).native_value is None


@pytest.mark.parametrize("value", [0, 71, 80, 82, 100])
def test_number_preserves_integer_scale_including_zero(s20_coordinator, value):
    s20_coordinator.data = {"voice_volume": value}
    assert SwitchBotS20VoiceVolume(s20_coordinator).native_value == value


@pytest.mark.asyncio
async def test_number_accepts_whole_float_from_ha_and_forwards_integer(s20_coordinator):
    s20_coordinator.async_s20_set_volume = AsyncMock()
    await SwitchBotS20VoiceVolume(s20_coordinator).async_set_native_value(71.0)
    s20_coordinator.async_s20_set_volume.assert_awaited_once_with(71)


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [True, 71.5, float("nan"), float("inf")])
async def test_number_does_not_round_invalid_input(s20_coordinator, value):
    s20_coordinator.async_s20_set_volume = AsyncMock()
    with pytest.raises(HomeAssistantError):
        await SwitchBotS20VoiceVolume(s20_coordinator).async_set_native_value(value)
    s20_coordinator.async_s20_set_volume.assert_not_awaited()
