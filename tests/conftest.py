"""Shared fixtures for HydroColumn tests."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from custom_components.hydrocolumn.models import HydroColumnSnapshot
from custom_components.hydrocolumn.tls import parse_ca


@pytest.fixture
def authority():
    """Create an ephemeral root like the firmware's mbedTLS certificate."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name(
        [
            x509.NameAttribute(
                x509.NameOID.COMMON_NAME, "hydrocolumn-f61b44.local HydroColumn Root CA"
            ),
            x509.NameAttribute(x509.NameOID.ORGANIZATION_NAME, "VerdureIQ"),
        ]
    )
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(False, False, False, False, False, True, True, None, None), critical=True
        )
        .sign(key, hashes.SHA256())
    )
    return certificate, key


@pytest.fixture
def ca(authority):
    return parse_ca(authority[0].public_bytes(serialization.Encoding.PEM))


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    """Allow the test Home Assistant instance to load this repository."""

    yield


@pytest.fixture
def status_payload() -> dict:
    """Return a representative required status payload."""

    return {
        "device_id": "hydrocolumn-f61b44",
        "device_name": "Kitchen HydroColumn",
        "build_id": "v0.1.258-b",
        "uptime_ms": 123000,
        "reset_reason": "power_on",
        "free_heap_bytes": 210000,
        "minimum_free_heap_bytes": 180000,
        "free_psram_bytes": 7000000,
        "ip_address": "192.0.2.10",
        "mdns_status": "ready",
        "fault": "ok",
        "dosing_phase": "idle",
        "automatic_ready": True,
        "automatic_hold_reason": "ready",
        "chemistry_sample_state": "complete",
        "nutrient_dosing_enabled": False,
        "ph_dosing_enabled": False,
        "battery_backup_mode": False,
        "light_output_on": True,
        "main_pump_output_on": False,
        "pumps": [
            {
                "channel": channel,
                "solution": role,
                "solution_label": label,
                "status": "idle",
                "last_dose_ts": 0,
                "last_dose_ml": None,
                "remaining_ml": 900.0,
                "used_ml": 100.0,
                "calibrated_ml_per_min": 40.0,
                "calibrated_pwm": 255,
            }
            for channel, (role, label) in enumerate(
                (
                    ("micro", "Micro"),
                    ("gro", "Gro"),
                    ("bloom", "Bloom"),
                    ("ph_down", "pH Down"),
                    ("ph_up", "pH Up"),
                ),
                start=1,
            )
        ],
    }


@pytest.fixture
def sensors_payload() -> dict:
    """Return representative live sensor data."""

    return {
        "build_id": "v0.1.258-b",
        "ec": 1.35,
        "ph": 6.2,
        "water_temp_c": 21.5,
        "air_temp_c": 24.0,
        "air_humidity_pct": 58.0,
        "water_level_liters": 88.0,
        "water_level_pct": 86.3,
        "water_level_adc": 2234,
        "water_level_warmup_active": False,
        "water_level_sensor_error": False,
        "water_level_warning": False,
        "sensor_warmup_active": False,
        "chemistry_sample_fresh": True,
        "flood": False,
        "fault": "ok",
        "alerts": [],
    }


@pytest.fixture
def config_payload() -> dict:
    """Return slow-changing solution state."""

    return {
        "solution_remaining_ml": [900.0, 800.0, 700.0, 600.0, 500.0],
        "bottle_volume_ml": [1000.0] * 5,
    }


@pytest.fixture
def usage_payload() -> dict:
    """Return a representative 24-hour rollup."""

    roles = ("micro", "gro", "bloom", "ph_down", "ph_up")
    return {
        "ok": True,
        "range": "24h",
        "water": {"used_liters": 4.5, "added_liters": 0.0, "refills": 0},
        "dosing": {
            "total_ml": 12.5,
            "dose_count": 3,
            "by_solution": [
                {"solution": role, "total_ml": float(index), "count": index}
                for index, role in enumerate(roles, start=1)
            ],
        },
        "runtime": {
            "system_seconds": 86400,
            "light_output_seconds": 43200,
            "main_pump_output_seconds": 3600,
        },
    }


@pytest.fixture
def snapshot(status_payload, sensors_payload, config_payload, usage_payload):
    """Return a full immutable coordinator snapshot."""

    return HydroColumnSnapshot(
        sensors=deepcopy(sensors_payload),
        status=deepcopy(status_payload),
        config=deepcopy(config_payload),
        usage=deepcopy(usage_payload),
    )
