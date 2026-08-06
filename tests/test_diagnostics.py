"""Tests for diagnostics privacy boundaries."""

from __future__ import annotations

import json
from types import SimpleNamespace

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hydrocolumn.const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_DEVICE_ID,
    DOMAIN,
)
from custom_components.hydrocolumn.diagnostics import async_get_config_entry_diagnostics


async def test_diagnostics_redact_credentials_and_network_details(hass, snapshot) -> None:
    """Downloadable diagnostics contain neither token nor controller topology."""

    snapshot.status["location_city"] = "Sensitive City"
    snapshot.config["wifi_ssid"] = "Secret Network"
    snapshot.config["mqtt_host"] = "broker.internal"
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hydrocolumn-f61b44",
        data={
            CONF_BASE_URL: "http://192.0.2.10",
            CONF_API_KEY: "super-secret-token",
            CONF_DEVICE_ID: "hydrocolumn-f61b44",
        },
    )
    entry.runtime_data = SimpleNamespace(
        coordinator=SimpleNamespace(data=snapshot, last_update_success=True)
    )
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    serialized = json.dumps(diagnostics)

    assert "super-secret-token" not in serialized
    assert "http://192.0.2.10" not in serialized
    assert "hydrocolumn-f61b44" not in serialized
    assert "Sensitive City" not in serialized
    assert "Secret Network" not in serialized
    assert "broker.internal" not in serialized
    assert '"**REDACTED**"' in serialized
