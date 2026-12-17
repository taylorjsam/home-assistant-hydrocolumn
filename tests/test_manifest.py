"""Repository and manifest contract tests."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from custom_components.hydrocolumn.const import DOMAIN

ROOT = Path(__file__).parents[1]


def test_manifest_and_package_versions_match() -> None:
    """HACS and Home Assistant metadata agree on the prerelease version."""

    manifest = json.loads((ROOT / "custom_components" / DOMAIN / "manifest.json").read_text())
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    hacs = json.loads((ROOT / "hacs.json").read_text())
    build_log = (ROOT / "FIRMWARE_BUILDS.md").read_text()

    assert manifest["version"] == project["project"]["version"] == "0.1.0b7"
    assert "garden_plants" in manifest["categories"]
    assert [p["version"] for p in lock["package"] if p["name"] == project["project"]["name"]] == [
        manifest["version"]
    ]
    assert manifest["zeroconf"][0]["type"] == "_https._tcp.local."
    assert f"## {manifest['version']} - " in build_log
    assert manifest["iot_class"] == "local_polling"
    assert manifest["config_flow"] is True
    assert set(hacs) == {"name", "homeassistant", "render_readme"}
    assert hacs["homeassistant"] == "2026.6.0"


def test_integration_has_no_mqtt_dependency() -> None:
    """The integration communicates only through the controller HTTP API."""

    python_source = "\n".join(
        path.read_text() for path in (ROOT / "custom_components" / DOMAIN).glob("*.py")
    ).lower()
    assert "import mqtt" not in python_source
    assert "components.mqtt" not in python_source
