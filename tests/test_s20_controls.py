"""Regression coverage for S20 field preservation and verified write requests."""
from copy import deepcopy
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.components.vacuum import VacuumEntityFeature

from custom_components.switchbot_vacuum.s20 import update_mode, update_plan
from custom_components.switchbot_vacuum.select import SwitchBotS20Setting, async_setup_entry as setup_select
from custom_components.switchbot_vacuum.vacuum import SwitchBotS20Vacuum
from tests.test_s20 import s20_coordinator  # noqa: F401

MODE = {"type": "first_sweep_then_mop", "fan_level": 4, "water_level": 2, "times": 2}
PLANS = {"map-one": {"isOpen": True, "cleanPlan": [
    {"roomId": "ROOM_001", "mode": dict(MODE), "extra": "preserved"},
    {"roomId": "ROOM_002", "mode": {**MODE, "fan_level": 3}},
]}, "map-two": {"isOpen": False, "cleanPlan": [{"roomId": "ROOM_003", "mode": dict(MODE)}]}}


def test_single_setting_preserves_other_fields():
    current = {**MODE, "additional": {"keep": True}}
    assert update_mode(current, {"fan_level": 2}) == {**current, "fan_level": 2}
    assert current["fan_level"] == 4


@pytest.mark.parametrize("change", [{"water_level": 3}, {"times": True}, {"fan_level": 0},
                                   {"type": "unverified"}, {"other": 1}])
def test_unverified_or_invalid_settings_are_rejected(change):
    with pytest.raises(ValueError):
        update_mode(MODE, change)


def test_room_edit_preserves_other_map_metadata_and_order():
    original = deepcopy(PLANS)
    changed = update_plan(original, "map-one", room_id="ROOM_001", changes={"fan_level": 2})
    expected = deepcopy(PLANS)
    expected["map-one"]["cleanPlan"][0]["mode"]["fan_level"] = 2
    assert changed == expected
    assert original == PLANS


def test_reorder_preserves_room_modes_and_other_map():
    changed = update_plan(PLANS, "map-one", order=["ROOM_002", "ROOM_001"])
    assert changed["map-one"]["cleanPlan"] == list(reversed(PLANS["map-one"]["cleanPlan"]))
    assert changed["map-two"] == PLANS["map-two"]


@pytest.mark.parametrize("order", [["ROOM_001"], ["ROOM_001", "ROOM_001"], ["ROOM_002", "ROOM_099"]])
def test_partial_duplicate_and_unknown_room_orders_rejected(order):
    with pytest.raises(ValueError):
        update_plan(PLANS, "map-one", order=order)


@pytest.fixture
def controls(s20_coordinator):
    s20_coordinator.async_request_refresh = AsyncMock()
    s20_coordinator.async_send_command = AsyncMock(return_value={"resultCode": 100})
    return s20_coordinator


@pytest.mark.asyncio
@pytest.mark.parametrize("action,status,function_id,params", [
    ("pause", 9, 1009, {"0": "pause"}), ("start", 11, 1009, {"0": "resume"}),
    ("dock", 9, 1022, {}), ("dock", 11, 1022, {}),
    ("start", 2, 1001, {"0": "clean_all", "1": {"force_order": False, "mode": MODE}}),
])
async def test_control_requests_match_hardware_evidence(controls, action, status, function_id, params):
    controls.async_get_properties.return_value = {1003: True, 1010: status, 1053: MODE}
    await controls.async_s20_control(action)
    controls.async_send_command.assert_awaited_once_with(function_id, params)


@pytest.mark.asyncio
async def test_start_does_not_restart_an_active_clean(controls):
    controls.async_get_properties.return_value = {1003: True, 1010: 9, 1053: MODE}
    with pytest.raises(HomeAssistantError):
        await controls.async_s20_control("start")
    controls.async_send_command.assert_not_awaited()


@pytest.mark.asyncio
async def test_settings_update_reads_fresh_mode_and_verifies_it(controls):
    proposed = {**MODE, "fan_level": 2}
    controls.async_get_properties.side_effect = [{1053: MODE}, {1053: proposed}]
    await controls.async_s20_set_settings({"fan_level": 2})
    controls.async_send_command.assert_awaited_once_with(1043, {"0": proposed})


@pytest.mark.asyncio
async def test_rejected_setting_is_not_retried(controls):
    controls.async_get_properties.return_value = {1053: MODE}
    controls.async_send_command.return_value = {"resultCode": 161}
    with pytest.raises(HomeAssistantError):
        await controls.async_s20_set_settings({"fan_level": 2})
    assert controls.async_send_command.await_count == 1


@pytest.mark.asyncio
async def test_plan_save_includes_timestamp_and_verifies_entire_property(controls):
    initial = {1055: {"mapID": "map-one"}, 1038: deepcopy(PLANS)}
    proposed = update_plan(PLANS, "map-one", order=["ROOM_002", "ROOM_001"])
    controls.async_get_properties.side_effect = [initial, deepcopy(initial), {1038: proposed}]
    controls._combo_route_request = AsyncMock()
    with patch("custom_components.switchbot_vacuum.coordinator.time.time", return_value=1700000000.25):
        await controls.async_s20_set_plan("map-one", order=["ROOM_002", "ROOM_001"])
    controls._combo_route_request.assert_awaited_once_with("device/v1/shadow/set", {
        "timestamp": 1700000000250, "property": {"1038": proposed}}, expected=100)


@pytest.mark.asyncio
async def test_concurrent_app_change_aborts_plan_save(controls):
    initial = {1055: {"mapID": "map-one"}, 1038: deepcopy(PLANS)}
    newer = deepcopy(initial)
    newer[1038]["map-one"]["isOpen"] = False
    controls.async_get_properties.side_effect = [initial, newer]
    controls._combo_route_request = AsyncMock()
    with pytest.raises(HomeAssistantError, match="plan changed"):
        await controls.async_s20_set_plan("map-one", order=["ROOM_002", "ROOM_001"])
    controls._combo_route_request.assert_not_awaited()


@pytest.mark.asyncio
async def test_wrong_map_is_rejected_before_save(controls):
    controls.async_get_properties.return_value = {1055: {"mapID": "map-other"}, 1038: PLANS}
    controls._combo_route_request = AsyncMock()
    with pytest.raises(HomeAssistantError, match="map changed"):
        await controls.async_s20_set_plan("map-one", order=["ROOM_002", "ROOM_001"])
    controls._combo_route_request.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("field,option,options,value", [
    ("type", "Vac and Mop", {"Vacuum": "sweep", "Vac and Mop": "sweep_mop"}, "sweep_mop"),
    ("water_level", "Wet", {"Moist": 1, "Wet": 2}, 2),
    ("times", "2", {"1": 1, "2": 2}, 2),
])
async def test_select_changes_only_its_setting(controls, field, option, options, value):
    controls.async_s20_set_settings = AsyncMock()
    select = SwitchBotS20Setting(controls, field, "Setting", options)
    await select.async_select_option(option)
    controls.async_s20_set_settings.assert_awaited_once_with({field: value})


@pytest.mark.asyncio
async def test_room_name_resolution_and_field_preservation(controls):
    controls._rooms = {"ROOM_001": "Test room", "ROOM_002": "Other room"}
    controls.async_s20_set_plan = AsyncMock()
    entity = SwitchBotS20Vacuum(controls)
    await entity.async_set_s20_room_plan("map-one", "test ROOM", fan_level=2)
    controls.async_s20_set_plan.assert_awaited_once_with(
        "map-one", room_id="ROOM_001", changes={"fan_level": 2})


@pytest.mark.asyncio
async def test_ambiguous_room_name_does_not_write(controls):
    controls._rooms = {"ROOM_001": "Same room", "ROOM_002": "Same room"}
    controls.async_s20_set_plan = AsyncMock()
    with pytest.raises(HomeAssistantError, match="unique"):
        await SwitchBotS20Vacuum(controls).async_set_s20_room_plan("map-one", "Same room", times=2)
    controls.async_s20_set_plan.assert_not_awaited()


def test_s20_start_and_suction_never_require_public_credentials(controls):
    assert controls.entry.options == {}
    entity = SwitchBotS20Vacuum(controls)
    assert entity.supported_features & VacuumEntityFeature.START
    assert entity.supported_features & VacuumEntityFeature.FAN_SPEED


@pytest.mark.asyncio
@pytest.mark.parametrize("name,level", [("quiet", 1), ("standard", 2), ("strong", 3), ("max", 4)])
async def test_native_suction_preserves_two_passes_and_all_mode_fields(controls, name, level):
    current = {**MODE, "additional": {"preserved": True}}
    proposed = {**current, "fan_level": level}
    controls.async_get_properties.side_effect = [{1053: current}, {1053: proposed}]
    await SwitchBotS20Vacuum(controls).async_set_fan_speed(name)
    if level == current["fan_level"]:
        controls.async_send_command.assert_not_awaited()
    else:
        controls.async_send_command.assert_awaited_once_with(1043, {"0": proposed})


@pytest.mark.asyncio
async def test_s20_device_page_has_suction_and_passes(controls):
    hass, add = MagicMock(), MagicMock()
    hass.data = {"switchbot_vacuum": {controls.entry.entry_id: controls}}
    await setup_select(hass, controls.entry, add)
    entities = add.call_args.args[0]
    suction = next(entity for entity in entities if entity.name == "Suction")
    passes = next(entity for entity in entities if entity.name == "Cleaning passes")
    assert suction.options == ["Quiet", "Standard", "Strong", "Max"]
    assert passes.options == ["1", "2"]
    controls.async_s20_set_settings = AsyncMock()
    await suction.async_select_option("Strong")
    controls.async_s20_set_settings.assert_awaited_once_with({"fan_level": 3})
