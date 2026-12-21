"""S20 carpet control validation and captured request regression tests."""
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.switchbot_vacuum.s20 import validate_carpet_property
from custom_components.switchbot_vacuum.select import SwitchBotS20CarpetBehaviour
from custom_components.switchbot_vacuum.switch import SwitchBotS20CarpetMode
from tests.test_s20 import s20_coordinator  # noqa: F401


@pytest.mark.parametrize("pid,value", [(1060, 0), (1060, None), (1061, False),
                                     (1061, "1"), (1061, 2), (1130, True)])
def test_reject_unverified_carpet_values(pid, value):
    with pytest.raises(ValueError):
        validate_carpet_property(pid, value)


@pytest.mark.asyncio
@pytest.mark.parametrize("pid,before,after", [(1060, True, False), (1060, False, True),
                                              (1061, 0, 1), (1061, 1, 0)])
async def test_timestamped_carpet_write_and_readback(s20_coordinator, pid, before, after):
    s20_coordinator.async_get_properties.side_effect = [{pid: before}, {pid: after}]
    s20_coordinator._combo_route_request = AsyncMock()
    s20_coordinator.async_request_refresh = AsyncMock()
    with patch("custom_components.switchbot_vacuum.coordinator.time.time", return_value=1700000000.25):
        await s20_coordinator.async_s20_set_carpet_setting(pid, after)
    s20_coordinator._combo_route_request.assert_awaited_once_with("device/v1/shadow/set", {
        "timestamp": 1700000000250, "property": {str(pid): after}}, expected=100)
    assert s20_coordinator.async_get_properties.await_count == 2


@pytest.mark.asyncio
async def test_unverified_save_does_not_resend(s20_coordinator):
    s20_coordinator.async_get_properties.return_value = {1061: False}
    s20_coordinator._combo_route_request = AsyncMock()
    s20_coordinator.async_request_refresh = AsyncMock()
    with patch("custom_components.switchbot_vacuum.coordinator.asyncio.sleep", new_callable=AsyncMock):
        with pytest.raises(HomeAssistantError, match="could not be verified"):
            await s20_coordinator.async_s20_set_carpet_setting(1061, 0)
    assert s20_coordinator._combo_route_request.await_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("raw_mode,raw_behaviour", [(1, False), (None, None), ("true", 2)])
async def test_invalid_or_missing_carpet_state_stays_unknown(s20_coordinator, raw_mode, raw_behaviour):
    s20_coordinator.async_get_properties.return_value = {1060: raw_mode, 1061: raw_behaviour}
    data = await s20_coordinator._async_update_data()
    assert data["carpet_mode"] is None
    assert data["carpet_behaviour"] is None


@pytest.mark.parametrize("value", [None, False, 2])
def test_selector_does_not_treat_missing_or_boolean_state_as_adapt(s20_coordinator, value):
    s20_coordinator.data = {"carpet_behaviour": value}
    assert SwitchBotS20CarpetBehaviour(s20_coordinator).current_option is None


@pytest.mark.asyncio
async def test_entities_use_verified_property_values(s20_coordinator):
    s20_coordinator.data = {"carpet_mode": True, "carpet_behaviour": 0}
    s20_coordinator.async_s20_set_carpet_setting = AsyncMock()
    switch = SwitchBotS20CarpetMode(s20_coordinator)
    selector = SwitchBotS20CarpetBehaviour(s20_coordinator)
    assert switch.is_on is True
    assert selector.current_option == "Adapt to carpets"
    await switch.async_turn_off()
    s20_coordinator.async_s20_set_carpet_setting.assert_awaited_once_with(1060, False)
    s20_coordinator.async_s20_set_carpet_setting.reset_mock()
    await selector.async_select_option("Avoid carpets")
    s20_coordinator.async_s20_set_carpet_setting.assert_awaited_once_with(1061, 1)
