"""Tests for stable entity identity, units, null handling, and controller controls."""

from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfVolume

from custom_components.hydrocolumn.binary_sensor import (
    BINARY_SENSOR_DESCRIPTIONS,
    HydroColumnBinarySensor,
)
from custom_components.hydrocolumn.sensor import (
    SENSOR_DESCRIPTIONS,
    HydroColumnPumpStatusSensor,
    HydroColumnSensor,
    HydroColumnSolutionSensor,
)
from custom_components.hydrocolumn.switch import (
    SWITCH_DESCRIPTIONS,
    HydroColumnSwitch,
)


def _coordinator(snapshot):
    coordinator = Mock()
    coordinator.data = snapshot
    coordinator.last_update_success = True
    coordinator.client.base_url = "http://controller.test"
    coordinator.async_add_listener.return_value = Mock()
    coordinator.async_set_boolean = AsyncMock()
    return coordinator


def _sensor_description(key: str):
    return next(description for description in SENSOR_DESCRIPTIONS if description.key == key)


def _binary_description(key: str):
    return next(description for description in BINARY_SENSOR_DESCRIPTIONS if description.key == key)


def test_primary_sensor_units_ids_and_device_metadata(snapshot) -> None:
    """Primary measurement entities use stable IDs and Recorder-friendly metadata."""

    coordinator = _coordinator(snapshot)
    ec = HydroColumnSensor(coordinator, _sensor_description("ec"))
    ph = HydroColumnSensor(coordinator, _sensor_description("ph"))
    reservoir = HydroColumnSensor(coordinator, _sensor_description("reservoir_volume"))

    assert ec.unique_id == "hydrocolumn-f61b44_ec"
    assert ec.device_class is SensorDeviceClass.CONDUCTIVITY
    assert ec.state_class is SensorStateClass.MEASUREMENT
    assert ph.device_class is SensorDeviceClass.PH
    assert reservoir.device_class is SensorDeviceClass.VOLUME_STORAGE
    assert reservoir.native_unit_of_measurement is UnitOfVolume.LITERS
    assert reservoir.device_info["manufacturer"] == "VerdureIQ"
    assert reservoir.device_info["sw_version"] == "v0.1.258-b"
    assert str(reservoir.device_info["configuration_url"]) == "http://controller.test"


def test_null_sensor_is_unavailable(snapshot) -> None:
    """A null live reading becomes unavailable instead of fabricated zero data."""

    snapshot.sensors["ph"] = None
    entity = HydroColumnSensor(_coordinator(snapshot), _sensor_description("ph"))
    assert entity.native_value is None
    assert entity.available is False


@pytest.mark.parametrize(
    ("state", "expected"),
    [
        ("running", "normal"),
        ("stalled", "fault"),
        ("unsupervised", "fault"),
        ("recovery", "fault"),
        ("stale", "warning"),
        ("maintenance", "warning"),
        ("starting", "warning"),
        ("unrecognized", "warning"),
    ],
)
def test_controller_status_reflects_supervision(snapshot, state, expected) -> None:
    snapshot.status["control_health"] = {"state": state}
    entity = HydroColumnSensor(_coordinator(snapshot), _sensor_description("controller_status"))
    assert entity.native_value == expected
    assert entity.extra_state_attributes["control_state"] == state


@pytest.mark.parametrize("health", [None, {}, "running", {"state": []}])
def test_malformed_control_health_is_not_normal(snapshot, health) -> None:
    snapshot.status["control_health"] = health
    entity = HydroColumnSensor(_coordinator(snapshot), _sensor_description("controller_status"))
    assert entity.native_value == "warning"


def test_controller_health_preserves_existing_priorities(snapshot) -> None:
    entity = HydroColumnSensor(_coordinator(snapshot), _sensor_description("controller_status"))
    assert entity.native_value == "normal"  # Older firmware without control_health.
    snapshot.status["battery_backup_mode"] = True
    assert entity.native_value == "battery_backup"
    snapshot.status["control_health"] = {"state": "running"}
    snapshot.sensors["alerts"] = ["low_water"]
    assert entity.native_value == "warning"
    snapshot.status["control_health"]["state"] = "stalled"
    assert entity.native_value == "fault"
    snapshot.status["control_health"]["state"] = "stale"
    snapshot.sensors["water_level_sensor_error"] = True
    assert entity.native_value == "fault"


def test_solution_ids_are_role_owned(snapshot) -> None:
    """Bottle accounting follows solution roles and pump status follows channels."""

    coordinator = _coordinator(snapshot)
    remaining = HydroColumnSolutionSensor(coordinator, "micro", "Micro", "remaining", 0)
    percentage = HydroColumnSolutionSensor(coordinator, "micro", "Micro", "percentage", 0)
    pump = HydroColumnPumpStatusSensor(coordinator, 1)

    assert remaining.unique_id == "hydrocolumn-f61b44_solution_micro_remaining"
    assert remaining.device_class is SensorDeviceClass.VOLUME_STORAGE
    assert remaining.native_unit_of_measurement is UnitOfVolume.MILLILITERS
    assert percentage.unique_id == "hydrocolumn-f61b44_solution_micro_percentage"
    assert percentage.native_unit_of_measurement == PERCENTAGE
    assert percentage.native_value == 90.0
    assert pump.unique_id == "hydrocolumn-f61b44_pump_1_status"
    assert pump.native_value == "idle"
    assert pump.extra_state_attributes["solution"] == "micro"
    assert "last_dose_ml" in pump.extra_state_attributes


def test_output_intent_wording_and_diagnostic_defaults(snapshot) -> None:
    """Physical overrides are not misrepresented and diagnostics start disabled."""

    coordinator = _coordinator(snapshot)
    light = HydroColumnBinarySensor(coordinator, _binary_description("grow_light_output_intent"))
    uptime = _sensor_description("uptime")

    assert light.name == "Grow light output intent"
    assert light.unique_id == "hydrocolumn-f61b44_grow_light_output_intent"
    assert uptime.entity_registry_enabled_default is False
    assert _binary_description("sensor_warmup").entity_registry_enabled_default is False


async def test_exactly_three_switches_and_partial_field_dispatch(snapshot) -> None:
    """Only the three approved control surfaces are exposed."""

    assert [description.key for description in SWITCH_DESCRIPTIONS] == [
        "battery_backup_mode",
        "nutrient_dosing_enabled",
        "ph_dosing_enabled",
    ]
    coordinator = _coordinator(snapshot)
    switch = HydroColumnSwitch(coordinator, SWITCH_DESCRIPTIONS[1])
    await switch.async_turn_on()
    coordinator.async_set_boolean.assert_awaited_once_with("nutrient_dosing_enabled", True)
