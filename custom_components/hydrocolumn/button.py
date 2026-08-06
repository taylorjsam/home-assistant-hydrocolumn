"""Dashboard export button for HydroColumn."""

from __future__ import annotations

from homeassistant.components import persistent_notification
from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .dashboard import async_export_dashboard, registration_block, relative_dashboard_path
from .entity import HydroColumnEntity
from .models import HydroColumnConfigEntry

PARALLEL_UPDATES = 1


class HydroColumnExportDashboardButton(HydroColumnEntity, ButtonEntity):
    """Explicitly generate a populated Lovelace YAML dashboard."""

    _attr_name = "Export dashboard"
    _attr_icon = "mdi:view-dashboard-edit-outline"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "export_dashboard")
        self.hass = coordinator.hass

    async def async_press(self) -> None:
        """Export the current dashboard and show merge instructions."""

        status = self.coordinator.data.status
        device_id = str(status["device_id"])
        device_name = str(status.get("device_name") or "HydroColumn")
        destination = await async_export_dashboard(self.hass, device_id, device_name)
        persistent_notification.async_create(
            self.hass,
            (
                f"Exported `{relative_dashboard_path(self.hass, destination)}`.\n\n"
                "Home Assistant cannot safely register a YAML dashboard on your behalf. "
                "Merge the block below into `configuration.yaml`, preserving any existing "
                "`lovelace:` settings, then restart Home Assistant.\n\n"
                "```yaml\n"
                f"{registration_block(self.hass, device_id, device_name, destination)}"
                "\n```\n\n"
                "The dashboard uses built-in cards in Home Assistant's grouped sections "
                "layout. For HydroColumn's dark-forest palette, copy `hydrocolumn-theme.yaml` "
                "into `config/themes/` — the views set `theme: hydrocolumn` and apply it "
                "automatically. Optional `card-mod` styling is also embedded for card-mod users."
            ),
            title=f"{device_name} dashboard exported",
        )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HydroColumnConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the explicit dashboard export button."""

    del hass
    async_add_entities([HydroColumnExportDashboardButton(entry.runtime_data.coordinator)])
