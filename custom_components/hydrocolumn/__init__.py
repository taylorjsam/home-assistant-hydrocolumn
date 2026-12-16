"""HydroColumn Home Assistant integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed

from .api import HydroColumnApiClient
from .const import CONF_API_KEY, CONF_BASE_URL, CONF_CA_CERT
from .coordinator import HydroColumnCoordinator
from .frontend import async_register_frontend
from .models import HydroColumnConfigEntry, HydroColumnRuntimeData
from .tls import InvalidCertificateError, parse_ca

PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH, Platform.BUTTON)


async def async_setup_entry(hass: HomeAssistant, entry: HydroColumnConfigEntry) -> bool:
    """Set up one HydroColumn controller from a config entry."""

    # Older entries must complete the one-time trust flow before any polling.
    if not entry.data.get(CONF_CA_CERT):
        raise ConfigEntryAuthFailed("Confirm the HydroColumn certificate to enable HTTPS")
    try:
        ca = parse_ca(entry.data[CONF_CA_CERT].encode())
    except InvalidCertificateError:
        raise ConfigEntryAuthFailed("Reconfigure the HydroColumn certificate") from None
    if ca.device_id != entry.unique_id:
        raise ConfigEntryAuthFailed("HydroColumn certificate belongs to a different device")

    client = await HydroColumnApiClient.async_create(
        hass, entry.data[CONF_BASE_URL], entry.data[CONF_API_KEY], ca
    )
    coordinator = HydroColumnCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = HydroColumnRuntimeData(client=client, coordinator=coordinator)
    await async_register_frontend(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HydroColumnConfigEntry) -> bool:
    """Unload one HydroColumn controller."""

    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
