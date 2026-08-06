"""Tests for low-load polling and control refresh behavior."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hydrocolumn.api import (
    HydroColumnConnectionError,
    HydroColumnRequestError,
)
from custom_components.hydrocolumn.const import CONF_SCAN_INTERVAL, DOMAIN
from custom_components.hydrocolumn.coordinator import HydroColumnCoordinator


class FakeClient:
    """Predictable controller API for coordinator tests."""

    base_url = "http://controller.test"

    def __init__(self, sensors, status, config, usage) -> None:
        self.sensors = sensors
        self.status = status
        self.config = config
        self.usage = usage
        self.calls: list[str] = []
        self.config_error = False
        self.set_calls: list[tuple[str, bool]] = []
        self.set_error = False

    async def async_get_sensors(self):
        self.calls.append("sensors")
        return self.sensors

    async def async_get_status(self):
        self.calls.append("status")
        return self.status

    async def async_get_config(self):
        self.calls.append("config")
        if self.config_error:
            raise HydroColumnConnectionError("busy")
        return self.config

    async def async_get_usage(self):
        self.calls.append("usage")
        return self.usage

    async def async_set_boolean(self, field, enabled):
        self.set_calls.append((field, enabled))
        if self.set_error:
            raise HydroColumnRequestError(409, "controller safety lock")
        return {"ok": True}


@pytest.mark.asyncio
async def test_tiered_polling(
    hass, status_payload, sensors_payload, config_payload, usage_payload
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="hydrocolumn-f61b44", options={})
    client = FakeClient(sensors_payload, status_payload, config_payload, usage_payload)
    coordinator = HydroColumnCoordinator(hass, entry, client)
    assert coordinator.update_interval.total_seconds() == 60

    first = await coordinator._async_update_data()
    coordinator.data = first
    assert client.calls == ["sensors", "status", "config", "usage"]

    client.calls.clear()
    second = await coordinator._async_update_data()
    assert client.calls == ["sensors", "status"]
    assert second.config == config_payload
    assert second.usage == usage_payload


@pytest.mark.asyncio
async def test_option_changes_live_interval(
    hass, status_payload, sensors_payload, config_payload, usage_payload
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hydrocolumn-f61b44",
        options={CONF_SCAN_INTERVAL: "300"},
    )
    coordinator = HydroColumnCoordinator(
        hass,
        entry,
        FakeClient(sensors_payload, status_payload, config_payload, usage_payload),
    )
    assert coordinator.update_interval.total_seconds() == 300


@pytest.mark.asyncio
async def test_optional_config_failure_retains_cache(
    hass, status_payload, sensors_payload, config_payload, usage_payload
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="hydrocolumn-f61b44")
    client = FakeClient(sensors_payload, status_payload, config_payload, usage_payload)
    coordinator = HydroColumnCoordinator(hass, entry, client)
    coordinator.data = await coordinator._async_update_data()
    coordinator._next_config_refresh = 0
    coordinator._next_usage_refresh = float("inf")
    client.config_error = True

    refreshed = await coordinator._async_update_data()
    assert refreshed.config == config_payload
    assert refreshed.config_stale is True
    assert refreshed.usage_stale is False


@pytest.mark.asyncio
async def test_switch_write_triggers_verified_refresh(
    hass, status_payload, sensors_payload, config_payload, usage_payload
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="hydrocolumn-f61b44")
    client = FakeClient(sensors_payload, status_payload, config_payload, usage_payload)
    coordinator = HydroColumnCoordinator(hass, entry, client)
    coordinator.async_refresh = AsyncMock()

    await coordinator.async_set_boolean("ph_dosing_enabled", True)
    assert client.set_calls == [("ph_dosing_enabled", True)]
    coordinator.async_refresh.assert_awaited_once()


@pytest.mark.asyncio
async def test_rejected_switch_does_not_refresh(
    hass, status_payload, sensors_payload, config_payload, usage_payload
) -> None:
    """A rejected enable operation leaves coordinator state untouched."""

    entry = MockConfigEntry(domain=DOMAIN, unique_id="hydrocolumn-f61b44")
    client = FakeClient(sensors_payload, status_payload, config_payload, usage_payload)
    client.set_error = True
    coordinator = HydroColumnCoordinator(hass, entry, client)
    coordinator.async_refresh = AsyncMock()

    with pytest.raises(HomeAssistantError, match="controller safety lock"):
        await coordinator.async_set_boolean("nutrient_dosing_enabled", True)
    assert client.set_calls == [("nutrient_dosing_enabled", True)]
    coordinator.async_refresh.assert_not_awaited()
