"""Tests for initial read-only S20 support."""
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.components.vacuum import VacuumActivity, VacuumEntityFeature

from custom_components.switchbot_vacuum.const import (
    DEVICE_TYPE_S20,
    DEVICE_TYPE_TO_MODEL,
    PROP_BATTERY,
    PROP_CLEAN_MODE,
    PROP_ONLINE,
    PROP_WORK_STATUS,
    SUPPORTED_DEVICE_TYPES,
)
from custom_components.switchbot_vacuum.coordinator import SwitchBotS10Coordinator
from custom_components.switchbot_vacuum.s20_map import s20_map_location
from custom_components.switchbot_vacuum.vacuum import SwitchBotS20Vacuum
from tests.test_coordinator import _make_response, _patch_session


def test_coordinator_can_be_created_during_config_flow():
    """Discovery creates a coordinator before a config entry exists."""
    coordinator = SwitchBotS10Coordinator(MagicMock(), None)
    assert coordinator._rooms == {}


@pytest.fixture
def s20_coordinator():
    """Create a coordinator with no live network access."""
    entry = MagicMock()
    entry.data = {"device_type": DEVICE_TYPE_S20, "device_mac": "TEST"}
    entry.options = {}
    coordinator = SwitchBotS10Coordinator(MagicMock(), entry)
    coordinator._s20_next_map_refresh = float("inf")
    coordinator._ensure_token = AsyncMock()
    coordinator.async_get_properties = AsyncMock(return_value={
        PROP_ONLINE: True, PROP_BATTERY: 29, PROP_WORK_STATUS: 2,
        PROP_CLEAN_MODE: {"type": "sweep", "fan_level": 1},
    })
    return coordinator


@pytest.mark.asyncio
async def test_discovery_includes_s20_and_excludes_unrelated_devices(s20_coordinator):
    """Discover the observed S20 model without matching unrelated devices."""
    response = _make_response({"body": {"Items": [
        {"device_mac": "S20TEST", "device_name": "Test S20",
         "device_detail": {"device_type": DEVICE_TYPE_S20}},
        {"device_mac": "OTHER", "device_detail": {"device_type": "WoHand"}},
    ]}})
    s20_coordinator.wonderlab_endpoint = "https://example.test"
    with _patch_session(response):
        devices = await s20_coordinator.async_discover_devices()
    assert len(devices) == 1
    assert devices[0]["device_type"] == DEVICE_TYPE_S20
    assert devices[0]["device_mac"] == "S20TEST"


@pytest.mark.asyncio
async def test_s20_status_uses_verified_properties(s20_coordinator):
    """Read the S20 without triggering map or command operations."""
    data = await s20_coordinator._async_update_data()
    assert DEVICE_TYPE_S20 in SUPPORTED_DEVICE_TYPES
    assert DEVICE_TYPE_TO_MODEL[DEVICE_TYPE_S20] == "Floor Cleaning Robot S20"
    assert data["battery"] == 29
    assert data["work_status"] == 2
    assert data["clean_mode"]["type"] == "sweep"
    s20_coordinator.async_get_properties.assert_awaited_once_with(
        [PROP_ONLINE, PROP_BATTERY, PROP_WORK_STATUS, PROP_CLEAN_MODE, 1060, 1061, 1039]
    )
    await s20_coordinator.async_refresh_rooms()
    assert s20_coordinator.async_get_properties.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("battery", [None, -1, 101, "29", True])
async def test_invalid_s20_battery_is_unknown(s20_coordinator, battery):
    """Missing or invalid battery readings must not become zero."""
    s20_coordinator.async_get_properties.return_value = {PROP_BATTERY: battery}
    assert (await s20_coordinator._async_update_data())["battery"] is None


def test_s20_entity_features_and_observed_states(s20_coordinator):
    """Only hardware-observed S20 activity states are mapped."""
    s20_coordinator.device_mac = "TEST"
    s20_coordinator.device_name = "Test S20"
    s20_coordinator.data = {"work_status": 2, "clean_mode": {}}
    entity = SwitchBotS20Vacuum(s20_coordinator)
    assert entity.activity == VacuumActivity.DOCKED
    assert entity.supported_features & VacuumEntityFeature.START
    assert entity.supported_features & VacuumEntityFeature.PAUSE
    assert entity.supported_features & VacuumEntityFeature.RETURN_HOME
    assert not entity.supported_features & VacuumEntityFeature.STOP
    s20_coordinator.data["work_status"] = 9
    assert entity.activity == VacuumActivity.CLEANING
    s20_coordinator.data["work_status"] = 11
    assert entity.activity == VacuumActivity.PAUSED
    s20_coordinator.data["work_status"] = 15
    assert entity.activity == VacuumActivity.RETURNING
    s20_coordinator.data["work_status"] = 999
    assert entity.activity is None


def test_s20_map_metadata_validation():
    props = {1028: "test-bucket", 1031: "eu-central-1", 1055: {"resource": "maps/current"},
             1130: {"accessKeyId": "a", "secretAccessKey": "b", "sessionToken": "c"}}
    assert s20_map_location(props) == (
        "test-bucket", "maps/current", "eu-central-1",
        {"AccessKeyId": "a", "SecretAccessKey": "b", "SessionToken": "c"},
    )
    assert s20_map_location({}) is None
    for key, value in [(1028, "bad/bucket"), (1031, "https://bad"),
                       (1055, {"resource": "../bad"}), (1130, {})]:
        with pytest.raises(ValueError):
            s20_map_location({**props, key: value})


@pytest.mark.asyncio
async def test_s20_map_refresh_preserves_previous_map_on_failure(s20_coordinator):
    s20_coordinator._rooms = {"ROOM_001": "Kitchen"}
    s20_coordinator.combo_map_image = b"previous"
    s20_coordinator.async_get_properties.side_effect = TimeoutError()
    await s20_coordinator.async_refresh_s20_map()
    assert s20_coordinator._rooms == {"ROOM_001": "Kitchen"}
    assert s20_coordinator.combo_map_image == b"previous"


@pytest.mark.asyncio
async def test_s20_map_refresh_uses_shared_renderer(s20_coordinator):
    s20_coordinator.async_get_properties.return_value = {
        1028: "test-bucket", 1055: {"resource": "maps/current"},
        1130: {"accessKeyId": "a", "secretAccessKey": "b", "sessionToken": "c"},
    }
    s20_coordinator.hass.async_add_executor_job = AsyncMock(
        return_value=({"ROOM_001": "Kitchen"}, b"image", b"frame", "map")
    )
    s20_coordinator._combo_route_request = AsyncMock(return_value={
        "AccessKeyId": "fresh-a", "SecretAccessKey": "fresh-b", "SessionToken": "fresh-c",
        "awsRegion": "eu-central-1",
    })
    await s20_coordinator.async_refresh_s20_map()
    assert s20_coordinator._rooms == {"ROOM_001": "Kitchen"}
    assert s20_coordinator.combo_map_image == b"image"
    assert s20_coordinator._combo_map_id == "map"
    s20_coordinator._combo_route_request.assert_awaited_once_with(
        "sweeper/v1/task/getPolicy", expected=100)
    assert s20_coordinator.hass.async_add_executor_job.call_args.args[-1] == {
        "AccessKeyId": "fresh-a", "SecretAccessKey": "fresh-b", "SessionToken": "fresh-c",
    }
