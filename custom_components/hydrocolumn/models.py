"""Data models for the HydroColumn integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntry


@dataclass(frozen=True, slots=True)
class HydroColumnSnapshot:
    """One coordinated snapshot of controller state."""

    sensors: dict[str, Any]
    status: dict[str, Any]
    config: dict[str, Any]
    usage: dict[str, Any]
    config_stale: bool = False
    usage_stale: bool = False


@dataclass(slots=True)
class HydroColumnRuntimeData:
    """Runtime objects stored on a config entry."""

    client: Any
    coordinator: Any


type HydroColumnConfigEntry = ConfigEntry[HydroColumnRuntimeData]


def value_at(data: dict[str, Any], *path: str) -> Any:
    """Return a nested value, or None when the response shape is incomplete."""

    current: Any = data
    for part in path:
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def list_value(data: dict[str, Any], key: str, index: int) -> Any:
    """Return a safely indexed list value."""

    values = data.get(key)
    if not isinstance(values, list) or index < 0 or index >= len(values):
        return None
    return values[index]


def solution_usage(data: dict[str, Any], role: str, field: str) -> Any:
    """Return one role-owned value from the 24-hour usage payload."""

    dosing = data.get("dosing")
    if not isinstance(dosing, dict):
        return None
    entries = dosing.get("by_solution")
    if not isinstance(entries, list):
        return None
    for entry in entries:
        if isinstance(entry, dict) and entry.get("solution") == role:
            return entry.get(field)
    return None
