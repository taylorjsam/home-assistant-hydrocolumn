"""Sensor entities for HydroColumn."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolume,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .const import SOLUTION_ROLES
from .entity import HydroColumnEntity
from .models import (
    HydroColumnConfigEntry,
    HydroColumnSnapshot,
    list_value,
    solution_usage,
    value_at,
)

PARALLEL_UPDATES = 0

ValueFn = Callable[[HydroColumnSnapshot], StateType]
AttributesFn = Callable[[HydroColumnSnapshot], Mapping[str, Any]]


@dataclass(frozen=True, kw_only=True)
class HydroColumnSensorDescription(SensorEntityDescription):
    """Describe a coordinator-backed HydroColumn sensor."""

    value_fn: ValueFn
    attributes_fn: AttributesFn | None = None


def _sensor_value(key: str) -> ValueFn:
    return lambda snapshot: snapshot.sensors.get(key)


def _status_value(key: str) -> ValueFn:
    return lambda snapshot: snapshot.status.get(key)


def _usage_value(section: str, key: str) -> ValueFn:
    return lambda snapshot: value_at(snapshot.usage, section, key)


def _control_state(snapshot: HydroColumnSnapshot) -> str | None:
    """Distinguish legacy firmware from an incomplete supervision report."""
    if "control_health" not in snapshot.status:
        return None
    state = value_at(snapshot.status, "control_health", "state")
    return state if isinstance(state, str) and state else "unknown"


def _controller_status(snapshot: HydroColumnSnapshot) -> str:
    fault = str(snapshot.status.get("fault") or snapshot.sensors.get("fault") or "ok")
    if fault != "ok" or bool(snapshot.sensors.get("water_level_sensor_error")):
        return "fault"
    control_state = _control_state(snapshot)
    if control_state in {"stalled", "unsupervised", "recovery"}:
        return "fault"
    if control_state not in {None, "running"}:
        return "warning"
    alerts = snapshot.sensors.get("alerts")
    if isinstance(alerts, list) and alerts:
        return "warning"
    if bool(snapshot.status.get("battery_backup_mode")):
        return "battery_backup"
    return "normal"


def _controller_attributes(snapshot: HydroColumnSnapshot) -> Mapping[str, Any]:
    alerts = snapshot.sensors.get("alerts")
    return {
        "fault": snapshot.status.get("fault"),
        "control_state": _control_state(snapshot),
        "active_alerts": alerts if isinstance(alerts, list) else [],
        "config_stale": snapshot.config_stale,
        "usage_stale": snapshot.usage_stale,
    }


SENSOR_DESCRIPTIONS: tuple[HydroColumnSensorDescription, ...] = (
    HydroColumnSensorDescription(
        key="ec",
        name="EC",
        icon="mdi:flash",
        device_class=SensorDeviceClass.CONDUCTIVITY,
        native_unit_of_measurement="mS/cm",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=_sensor_value("ec"),
    ),
    HydroColumnSensorDescription(
        key="ph",
        name="pH",
        icon="mdi:ph",
        device_class=SensorDeviceClass.PH,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=_sensor_value("ph"),
    ),
    HydroColumnSensorDescription(
        key="water_temperature",
        name="Water temperature",
        icon="mdi:thermometer-water",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=_sensor_value("water_temp_c"),
    ),
    HydroColumnSensorDescription(
        key="air_temperature",
        name="Air temperature",
        icon="mdi:thermometer",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=_sensor_value("air_temp_c"),
    ),
    HydroColumnSensorDescription(
        key="air_humidity",
        name="Air humidity",
        icon="mdi:water-percent",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=_sensor_value("air_humidity_pct"),
    ),
    HydroColumnSensorDescription(
        key="reservoir_volume",
        name="Reservoir volume",
        icon="mdi:storage-tank",
        device_class=SensorDeviceClass.VOLUME_STORAGE,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=_sensor_value("water_level_liters"),
    ),
    HydroColumnSensorDescription(
        key="reservoir_level",
        name="Reservoir level",
        icon="mdi:cup-water",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=_sensor_value("water_level_pct"),
    ),
    HydroColumnSensorDescription(
        key="controller_status",
        name="Controller status",
        icon="mdi:sprout",
        value_fn=_controller_status,
        attributes_fn=_controller_attributes,
    ),
    HydroColumnSensorDescription(
        key="dosing_phase",
        name="Dosing phase",
        icon="mdi:flask-outline",
        value_fn=_status_value("dosing_phase"),
    ),
    HydroColumnSensorDescription(
        key="automatic_dosing_hold_reason",
        name="Automatic dosing hold reason",
        icon="mdi:shield-alert-outline",
        value_fn=_status_value("automatic_hold_reason"),
    ),
    HydroColumnSensorDescription(
        key="chemistry_sample_state",
        name="Chemistry sample state",
        icon="mdi:test-tube",
        value_fn=_status_value("chemistry_sample_state"),
    ),
    HydroColumnSensorDescription(
        key="water_used_24h",
        name="Water used (24 h)",
        icon="mdi:water-minus",
        device_class=SensorDeviceClass.VOLUME,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        suggested_display_precision=2,
        value_fn=_usage_value("water", "used_liters"),
    ),
    HydroColumnSensorDescription(
        key="water_added_24h",
        name="Water added (24 h)",
        icon="mdi:water-plus",
        device_class=SensorDeviceClass.VOLUME,
        native_unit_of_measurement=UnitOfVolume.LITERS,
        suggested_display_precision=2,
        value_fn=_usage_value("water", "added_liters"),
    ),
    HydroColumnSensorDescription(
        key="reservoir_refills_24h",
        name="Reservoir refills (24 h)",
        icon="mdi:counter",
        value_fn=_usage_value("water", "refills"),
    ),
    HydroColumnSensorDescription(
        key="automatic_dose_total_24h",
        name="Automatic dose total (24 h)",
        icon="mdi:flask-plus-outline",
        native_unit_of_measurement=UnitOfVolume.MILLILITERS,
        suggested_display_precision=2,
        value_fn=_usage_value("dosing", "total_ml"),
    ),
    HydroColumnSensorDescription(
        key="automatic_dose_count_24h",
        name="Automatic dose count (24 h)",
        icon="mdi:counter",
        value_fn=_usage_value("dosing", "dose_count"),
    ),
    HydroColumnSensorDescription(
        key="system_runtime_24h",
        name="System runtime (24 h)",
        icon="mdi:timer-outline",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=_usage_value("runtime", "system_seconds"),
    ),
    HydroColumnSensorDescription(
        key="light_output_runtime_24h",
        name="Grow light output runtime (24 h)",
        icon="mdi:lightbulb-on-outline",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=_usage_value("runtime", "light_output_seconds"),
    ),
    HydroColumnSensorDescription(
        key="main_pump_runtime_24h",
        name="Circulation output runtime (24 h)",
        icon="mdi:pump",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=_usage_value("runtime", "main_pump_output_seconds"),
    ),
    HydroColumnSensorDescription(
        key="uptime",
        name="Uptime",
        icon="mdi:timer-sand",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda snapshot: (
            int(snapshot.status["uptime_ms"]) / 1000
            if snapshot.status.get("uptime_ms") is not None
            else None
        ),
    ),
    HydroColumnSensorDescription(
        key="build_id",
        name="Firmware build",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_status_value("build_id"),
    ),
    HydroColumnSensorDescription(
        key="reset_reason",
        name="Reset reason",
        icon="mdi:restart-alert",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_status_value("reset_reason"),
    ),
    HydroColumnSensorDescription(
        key="free_heap",
        name="Free heap",
        icon="mdi:memory",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement="B",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_status_value("free_heap_bytes"),
    ),
    HydroColumnSensorDescription(
        key="minimum_free_heap",
        name="Minimum free heap",
        icon="mdi:memory-arrow-down",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement="B",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_status_value("minimum_free_heap_bytes"),
    ),
    HydroColumnSensorDescription(
        key="free_psram",
        name="Free PSRAM",
        icon="mdi:memory",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement="B",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_status_value("free_psram_bytes"),
    ),
    HydroColumnSensorDescription(
        key="ip_address",
        name="IP address",
        icon="mdi:ip-network-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_status_value("ip_address"),
    ),
    HydroColumnSensorDescription(
        key="mdns_status",
        name="mDNS status",
        icon="mdi:lan-connect",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_status_value("mdns_status"),
    ),
    HydroColumnSensorDescription(
        key="water_level_adc",
        name="Water level ADC",
        icon="mdi:sine-wave",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_sensor_value("water_level_adc"),
    ),
)


class HydroColumnSensor(HydroColumnEntity, SensorEntity):
    """A declarative HydroColumn sensor."""

    entity_description: HydroColumnSensorDescription

    def __init__(
        self,
        coordinator,
        description: HydroColumnSensorDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> StateType:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None


class HydroColumnSolutionSensor(HydroColumnEntity, SensorEntity):
    """A solution-role-owned remaining, percentage, or usage sensor."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, role: str, label: str, kind: str, index: int) -> None:
        super().__init__(coordinator, f"solution_{role}_{kind}")
        self._role = role
        self._index = index
        self._kind = kind
        if kind == "remaining":
            self._attr_name = f"{label} remaining"
            self._attr_icon = "mdi:bottle-tonic-outline"
            self._attr_device_class = SensorDeviceClass.VOLUME_STORAGE
            self._attr_native_unit_of_measurement = UnitOfVolume.MILLILITERS
            self._attr_suggested_display_precision = 1
        elif kind == "percentage":
            self._attr_name = f"{label} remaining percentage"
            self._attr_icon = "mdi:bottle-tonic"
            self._attr_native_unit_of_measurement = PERCENTAGE
            self._attr_suggested_display_precision = 1
        else:
            self._attr_name = f"{label} automatic dose (24 h)"
            self._attr_icon = "mdi:flask-plus-outline"
            self._attr_native_unit_of_measurement = UnitOfVolume.MILLILITERS
            self._attr_state_class = None
            self._attr_suggested_display_precision = 2

    @property
    def native_value(self) -> StateType:
        snapshot = self.coordinator.data
        if self._kind == "usage_24h":
            return solution_usage(snapshot.usage, self._role, "total_ml")
        remaining = list_value(snapshot.config, "solution_remaining_ml", self._index)
        if self._kind == "remaining":
            return remaining
        bottle = list_value(snapshot.config, "bottle_volume_ml", self._index)
        try:
            if remaining is None or bottle is None or float(bottle) <= 0:
                return None
            return max(0.0, min(100.0, float(remaining) / float(bottle) * 100.0))
        except TypeError, ValueError:
            return None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None


class HydroColumnPumpStatusSensor(HydroColumnEntity, SensorEntity):
    """Channel-owned pump status with infrequent operating context."""

    def __init__(self, coordinator, channel: int) -> None:
        super().__init__(coordinator, f"pump_{channel}_status")
        self._channel = channel
        self._attr_name = f"Pump {channel} status"
        self._attr_icon = "mdi:pump"

    def _pump(self) -> dict[str, Any] | None:
        pumps = self.coordinator.data.status.get("pumps")
        if not isinstance(pumps, list) or self._channel > len(pumps):
            return None
        pump = pumps[self._channel - 1]
        return pump if isinstance(pump, dict) else None

    @property
    def native_value(self) -> StateType:
        pump = self._pump()
        return pump.get("status") if pump is not None else None

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        pump = self._pump()
        if pump is None:
            return None
        return {
            key: pump.get(key)
            for key in (
                "channel",
                "solution",
                "solution_label",
                "last_dose_ts",
                "last_dose_ml",
                "remaining_ml",
                "used_ml",
                "calibrated_ml_per_min",
                "calibrated_pwm",
            )
        }

    @property
    def available(self) -> bool:
        return super().available and self._pump() is not None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HydroColumnConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up HydroColumn sensors."""

    del hass
    coordinator = entry.runtime_data.coordinator
    entities: list[SensorEntity] = [
        HydroColumnSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS
    ]
    for index, (role, label) in enumerate(SOLUTION_ROLES):
        entities.extend(
            (
                HydroColumnSolutionSensor(coordinator, role, label, "remaining", index),
                HydroColumnSolutionSensor(coordinator, role, label, "percentage", index),
                HydroColumnSolutionSensor(coordinator, role, label, "usage_24h", index),
            )
        )
    entities.extend(HydroColumnPumpStatusSensor(coordinator, channel) for channel in range(1, 6))
    async_add_entities(entities)
