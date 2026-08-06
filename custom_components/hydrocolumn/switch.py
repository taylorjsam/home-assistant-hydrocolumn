"""The three intentionally supported HydroColumn controls."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HydroColumnEntity
from .models import HydroColumnConfigEntry

PARALLEL_UPDATES = 1

SWITCH_DESCRIPTIONS: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(
        key="battery_backup_mode",
        name="Battery backup mode",
        icon="mdi:battery-heart-variant",
    ),
    SwitchEntityDescription(
        key="nutrient_dosing_enabled",
        name="Nutrient auto dosing",
        icon="mdi:flask-plus-outline",
    ),
    SwitchEntityDescription(
        key="ph_dosing_enabled",
        name="pH auto dosing",
        icon="mdi:ph",
    ),
)


class HydroColumnSwitch(HydroColumnEntity, SwitchEntity):
    """A persisted controller switch backed by a partial config update."""

    _attr_assumed_state = False
    entity_description: SwitchEntityDescription

    def __init__(self, coordinator, description: SwitchEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        value = self.coordinator.data.status.get(self.entity_description.key)
        return bool(value) if value is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        """Enable the selected controller mode."""

        del kwargs
        await self.coordinator.async_set_boolean(self.entity_description.key, True)

    async def async_turn_off(self, **kwargs) -> None:
        """Disable the selected controller mode."""

        del kwargs
        await self.coordinator.async_set_boolean(self.entity_description.key, False)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HydroColumnConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the three HydroColumn switches."""

    del hass
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        HydroColumnSwitch(coordinator, description) for description in SWITCH_DESCRIPTIONS
    )
