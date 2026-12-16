"""End-to-end setup smoke test for all HydroColumn platforms."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hydrocolumn.const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_CA_CERT,
    CONF_DEVICE_ID,
    DOMAIN,
)


async def test_verified_entry_setup_creates_entities(
    hass, ca, status_payload, sensors_payload, config_payload, usage_payload
) -> None:
    """A verified entry sets up every platform without web credentials."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hydrocolumn-f61b44",
        data={
            CONF_BASE_URL: "https://192.0.2.42",
            CONF_CA_CERT: ca.pem,
            CONF_API_KEY: "permanent-token",
            CONF_DEVICE_ID: "hydrocolumn-f61b44",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.hydrocolumn.api.HydroColumnApiClient.async_get_sensors",
            AsyncMock(return_value=sensors_payload),
        ),
        patch(
            "custom_components.hydrocolumn.api.HydroColumnApiClient.async_get_status",
            AsyncMock(return_value=status_payload),
        ),
        patch(
            "custom_components.hydrocolumn.api.HydroColumnApiClient.async_get_config",
            AsyncMock(return_value=config_payload),
        ),
        patch(
            "custom_components.hydrocolumn.api.HydroColumnApiClient.async_get_usage",
            AsyncMock(return_value=usage_payload),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    unique_ids = {
        registry_entry.unique_id
        for registry_entry in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert "hydrocolumn-f61b44_ec" in unique_ids
    assert "hydrocolumn-f61b44_flood" in unique_ids
    assert "hydrocolumn-f61b44_battery_backup_mode" in unique_ids
    assert "hydrocolumn-f61b44_nutrient_dosing_enabled" in unique_ids
    assert "hydrocolumn-f61b44_ph_dosing_enabled" in unique_ids
    assert "hydrocolumn-f61b44_export_dashboard" in unique_ids
    assert all("username" not in key and "password" not in key for key in entry.data)
