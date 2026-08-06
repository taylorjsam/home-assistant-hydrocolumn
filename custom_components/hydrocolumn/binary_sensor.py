"""Binary sensor entities for HydroColumn."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HydroColumnEntity
from .models import HydroColumnConfigEntry, HydroColumnSnapshot

PARALLEL_UPDATES = 0

ValueFn = Callable[[HydroColumnSnapshot], bool | None]


@dataclass(frozen=True, kw_only=True)
class HydroColumnBinarySensorDescription(BinarySensorEntityDescription):
    """Describe a coordinator-backed HydroColumn binary sensor."""

    value_fn: ValueFn


def _sensor_bool(key: str) -> ValueFn:
    return lambda snapshot: bool(snapshot.sensors[key]) if key in snapshot.sensors else None


def _status_bool(key: str) -> ValueFn:
    return lambda snapshot: bool(snapshot.status[key]) if key in snapshot.status else None


BINARY_SENSOR_DESCRIPTIONS: tuple[HydroColumnBinarySensorDescription, ...] = (
    HydroColumnBinarySensorDescription(
        key="flood",
        name="Flood",
        icon="mdi:home-flood",
        device_class=BinarySensorDeviceClass.MOISTURE,
        value_fn=_sensor_bool("flood"),
    ),
    HydroColumnBinarySensorDescription(
        key="active_fault",
        name="Active fault",
        icon="mdi:alert-circle",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda snapshot: (
            str(snapshot.status.get("fault") or snapshot.sensors.get("fault") or "ok") != "ok"
            or bool(snapshot.sensors.get("water_level_sensor_error"))
        ),
    ),
    HydroColumnBinarySensorDescription(
        key="low_water",
        name="Low water",
        icon="mdi:water-alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=_sensor_bool("water_level_warning"),
    ),
    HydroColumnBinarySensorDescription(
        key="water_level_sensor_fault",
        name="Water level sensor fault",
        icon="mdi:water-off-outline",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=_sensor_bool("water_level_sensor_error"),
    ),
    HydroColumnBinarySensorDescription(
        key="chemistry_sample_fresh",
        name="Chemistry sample fresh",
        icon="mdi:test-tube",
        value_fn=_sensor_bool("chemistry_sample_fresh"),
    ),
    HydroColumnBinarySensorDescription(
        key="grow_light_output_intent",
        name="Grow light output intent",
        icon="mdi:lightbulb-on-outline",
        device_class=BinarySensorDeviceClass.LIGHT,
        value_fn=_status_bool("light_output_on"),
    ),
    HydroColumnBinarySensorDescription(
        key="circulation_output_intent",
        name="Circulation output intent",
        icon="mdi:pump",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=_status_bool("main_pump_output_on"),
    ),
    HydroColumnBinarySensorDescription(
        key="automatic_dosing_ready",
        name="Automatic dosing ready",
        icon="mdi:shield-check-outline",
        value_fn=_status_bool("automatic_ready"),
    ),
    HydroColumnBinarySensorDescription(
        key="water_level_warmup",
        name="Water level warmup",
        icon="mdi:timer-sand",
        device_class=BinarySensorDeviceClass.RUNNING,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_sensor_bool("water_level_warmup_active"),
    ),
    HydroColumnBinarySensorDescription(
        key="sensor_warmup",
        name="Sensor warmup",
        icon="mdi:timer-sand",
        device_class=BinarySensorDeviceClass.RUNNING,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=_sensor_bool("sensor_warmup_active"),
    ),
)


class HydroColumnBinarySensor(HydroColumnEntity, BinarySensorEntity):
    """A declarative HydroColumn binary sensor."""

    entity_description: HydroColumnBinarySensorDescription

    def __init__(self, coordinator, description: HydroColumnBinarySensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HydroColumnConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up HydroColumn binary sensors."""

    del hass
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        HydroColumnBinarySensor(coordinator, description)
        for description in BINARY_SENSOR_DESCRIPTIONS
    )
