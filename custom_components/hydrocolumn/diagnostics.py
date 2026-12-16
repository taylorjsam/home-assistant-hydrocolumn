"""Privacy-preserving diagnostics for HydroColumn."""

from __future__ import annotations

from dataclasses import asdict

from homeassistant.components.diagnostics import async_redact_data

from .const import CONF_API_KEY, CONF_BASE_URL, CONF_CA_CERT, CONF_DEVICE_ID, CONF_SCAN_INTERVAL
from .models import HydroColumnConfigEntry

TO_REDACT = {
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_CA_CERT,
    "tls_ca_sha256",
    "tls_certificate_sha256",
    CONF_DEVICE_ID,
    "device_id",
    "device_name",
    "ip_address",
    "mdns_advertised_ip",
    "wifi_ssid",
    "mqtt_host",
    "mqtt_user",
    "web_user",
    "ntp_server",
    "ota_access_client_id",
    "ota_manifest_url",
    "ota_manifest_url_effective",
    "location_city",
    "location_postal",
    "location_timezone",
    "sun_latitude",
    "sun_longitude",
}


async def async_get_config_entry_diagnostics(hass, entry: HydroColumnConfigEntry) -> dict:
    """Return a redacted coordinator snapshot without credentials or topology."""

    del hass
    coordinator = entry.runtime_data.coordinator
    snapshot = asdict(coordinator.data)
    return {
        "entry_data": async_redact_data(dict(entry.data), TO_REDACT),
        "entry_options": {CONF_SCAN_INTERVAL: int(entry.options.get(CONF_SCAN_INTERVAL, 60))},
        "last_update_success": coordinator.last_update_success,
        "snapshot": async_redact_data(snapshot, TO_REDACT),
    }
