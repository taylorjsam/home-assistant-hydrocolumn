"""Constants for the HydroColumn integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "hydrocolumn"
MANUFACTURER = "VerdureIQ"
MODEL = "HydroColumn-4"

CONF_BASE_URL = "base_url"
CONF_CA_CERT = "ca_certificate"
CONF_API_KEY = "api_key"
CONF_DEVICE_ID = "device_id"
CONF_SCAN_INTERVAL = "scan_interval_seconds"

DEFAULT_SCAN_INTERVAL_SECONDS = 60
SCAN_INTERVAL_OPTIONS = (15, 30, 60, 120, 300)
CONFIG_REFRESH_INTERVAL = timedelta(minutes=10)
USAGE_REFRESH_INTERVAL = timedelta(minutes=30)
REQUEST_TIMEOUT_SECONDS = 10

API_KEY_HEADER = "X-Hydro-Key"
REQUIRED_STATUS_FIELDS = {
    "device_id",
    "device_name",
    "build_id",
    "nutrient_dosing_enabled",
    "ph_dosing_enabled",
    "battery_backup_mode",
}
MINIMUM_FIRMWARE = "v0.1.264-b"

SOLUTION_ROLES = (
    ("micro", "Micro"),
    ("gro", "Gro"),
    ("bloom", "Bloom"),
    ("ph_down", "pH Down"),
    ("ph_up", "pH Up"),
)

SWITCH_FIELDS = (
    "battery_backup_mode",
    "nutrient_dosing_enabled",
    "ph_dosing_enabled",
)
