"""Shared entity model for HydroColumn."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from yarl import URL

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import HydroColumnCoordinator


class HydroColumnEntity(CoordinatorEntity[HydroColumnCoordinator]):
    """Base entity attached to one HydroColumn controller."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HydroColumnCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{self.device_id}_{key}"

    @property
    def device_id(self) -> str:
        """Return the controller-owned immutable identifier."""

        return str(self.coordinator.data.status["device_id"])

    @property
    def device_info(self) -> DeviceInfo:
        """Return current device-registry metadata."""

        status = self.coordinator.data.status
        return DeviceInfo(
            identifiers={(DOMAIN, self.device_id)},
            name=str(status.get("device_name") or "HydroColumn"),
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=str(status.get("build_id") or "unknown"),
            configuration_url=URL(self.coordinator.client.base_url),
        )
