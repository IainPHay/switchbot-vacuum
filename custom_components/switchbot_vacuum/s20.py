"""Validated S20 settings and room-plan changes observed in the mobile app."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

MODES = {"Vacuum": "sweep", "Vac and Mop": "sweep_mop", "Vac then Mop": "first_sweep_then_mop"}
FANS = {"quiet": 1, "standard": 2, "strong": 3, "max": 4}
WATER = {"Moist": 1, "Wet": 2}
CARPET_BEHAVIOURS = {"Adapt to carpets": 0, "Avoid carpets": 1}
PROP_CARPET_MODE = 1060
PROP_CARPET_BEHAVIOUR = 1061
PROP_VOICE_VOLUME = 1039


def validate_carpet_property(property_id: int, value: Any) -> None:
    """Accept only the carpet values observed on the S20."""
    if property_id == PROP_CARPET_MODE and type(value) is bool:
        return
    if property_id == PROP_CARPET_BEHAVIOUR and type(value) is int and value in (0, 1):
        return
    raise ValueError("Choose a supported S20 carpet setting")


def update_mode(current: Any, changes: dict) -> dict:
    """Preserve unmodified mode fields and validate the observed S20 choices."""
    if not isinstance(current, dict) or set(changes) - {"type", "fan_level", "water_level", "times"}:
        raise ValueError("Invalid S20 cleaning settings")
    result = deepcopy(current)
    result.update(changes)
    if (result.get("type") not in MODES.values()
            or type(result.get("fan_level")) is not int or result["fan_level"] not in (1, 2, 3, 4)
            or type(result.get("water_level")) is not int or result["water_level"] not in (1, 2)
            or type(result.get("times")) is not int or result["times"] not in (1, 2)):
        raise ValueError("Unsupported S20 cleaning settings")
    return result


def update_plan(plans: Any, map_id: str, *, room_id: str | None = None,
                changes: dict | None = None, order: list[str] | None = None) -> dict:
    """Change one room or a complete room order, preserving all other maps."""
    if not isinstance(plans, dict) or not isinstance(plans.get(map_id), dict):
        raise ValueError("No saved plan for the selected map")
    result = deepcopy(plans)
    entries = result[map_id].get("cleanPlan")
    if not isinstance(entries, list) or not entries or any(
            not isinstance(e, dict) or not isinstance(e.get("roomId"), str) for e in entries):
        raise ValueError("Invalid S20 room plan")
    indexed = {e["roomId"]: e for e in entries}
    if len(indexed) != len(entries):
        raise ValueError("Duplicate room identifiers in the saved plan")
    if room_id is not None:
        if room_id not in indexed or not changes:
            raise ValueError("Select an existing room and at least one setting")
        indexed[room_id]["mode"] = update_mode(indexed[room_id].get("mode"), changes)
    if order is not None:
        if len(order) != len(indexed) or len(set(order)) != len(order) or set(order) != set(indexed):
            raise ValueError("Include every room exactly once in the cleaning order")
        result[map_id]["cleanPlan"] = [indexed[room] for room in order]
    return result
