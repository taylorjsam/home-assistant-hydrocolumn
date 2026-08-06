"""Generate a ready-to-register HydroColumn Lovelace dashboard."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, SOLUTION_ROLES

CARD_STYLE = """ha-card {
  background: #253828;
  border: 1px solid #3A5C3A;
  border-radius: 12px;
  color: #C4DFC4;
  box-shadow: none;
}
ha-card .card-header, ha-card h1, ha-card h2, ha-card h3 {
  color: #8FC88A;
}
"""


def _styled(card: dict[str, Any]) -> dict[str, Any]:
    """Add optional card-mod styling without making it a hard dependency."""

    card["card_mod"] = {"style": CARD_STYLE}
    return card


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "controller"


def dashboard_filename(device_id: str, device_name: str) -> str:
    """Return a deterministic per-controller dashboard filename."""

    suffix = _slugify(device_id)[-8:]
    return f"{DOMAIN}_{_slugify(device_name)}_{suffix}.yaml"


def dashboard_registration_key(device_id: str, device_name: str) -> str:
    """Return a sidebar-safe key containing the required hyphen."""

    suffix = _slugify(device_id)[-8:]
    return f"{DOMAIN}-{_slugify(device_name).replace('_', '-')}-{suffix}"


def _entity(entities: dict[str, str], device_id: str, key: str) -> str | None:
    return entities.get(f"{device_id}_{key}")


def _tile(
    entity_id: str | None,
    name: str,
    *,
    confirmation: str | None = None,
) -> dict[str, Any] | None:
    if not entity_id:
        return None
    card: dict[str, Any] = {"type": "tile", "entity": entity_id, "name": name}
    if confirmation is not None:
        card["features"] = [{"type": "toggle"}]
        card["tap_action"] = {
            "action": "toggle",
            "confirmation": {"text": confirmation},
        }
    return _styled(card)


def _cards(*cards: dict[str, Any] | None) -> list[dict[str, Any]]:
    return [card for card in cards if card is not None]


def build_dashboard_config(
    device_id: str,
    device_name: str,
    entities: dict[str, str],
) -> dict[str, Any]:
    """Build a three-view dashboard from real registered entity IDs."""

    controller_status = _entity(entities, device_id, "controller_status")
    status_template = f"""# {device_name}
{{% set status = states({json.dumps(controller_status or "")}) %}}
{{% if status == 'fault' %}}
🔴 **Controller fault active.** Open the controller status entity for details.
{{% elif status == 'warning' %}}
🟠 **Controller warning active.** Review current alerts before dosing.
{{% elif status == 'battery_backup' %}}
🔋 **Battery Backup Mode is active.** Normal lighting and dosing are paused.
{{% else %}}
🟢 System monitoring is normal.
{{% endif %}}
"""
    overview_cards: list[dict[str, Any]] = [
        _styled({"type": "markdown", "content": status_template})
    ]

    metric_tiles = _cards(
        _tile(_entity(entities, device_id, "ec"), "EC"),
        _tile(_entity(entities, device_id, "ph"), "pH"),
        _tile(_entity(entities, device_id, "water_temperature"), "Water temperature"),
        _tile(_entity(entities, device_id, "air_temperature"), "Air temperature"),
        _tile(_entity(entities, device_id, "air_humidity"), "Air humidity"),
        _tile(_entity(entities, device_id, "chemistry_sample_fresh"), "Chemistry fresh"),
    )
    if metric_tiles:
        overview_cards.append(
            _styled({"type": "grid", "columns": 3, "square": False, "cards": metric_tiles})
        )

    reservoir_pct = _entity(entities, device_id, "reservoir_level")
    reservoir_group: list[dict[str, Any]] = []
    if reservoir_pct:
        reservoir_group.append(
            _styled(
                {
                    "type": "gauge",
                    "entity": reservoir_pct,
                    "name": "Reservoir",
                    "needle": True,
                    "min": 0,
                    "max": 100,
                    "severity": {"red": 0, "yellow": 25, "green": 30},
                }
            )
        )
    reservoir_group.extend(
        _cards(
            _tile(_entity(entities, device_id, "reservoir_volume"), "Reservoir volume"),
            _tile(_entity(entities, device_id, "flood"), "Flood sensor"),
            _tile(_entity(entities, device_id, "low_water"), "Low water"),
            _tile(_entity(entities, device_id, "water_level_sensor_fault"), "Level sensor"),
        )
    )
    if reservoir_group:
        overview_cards.append(
            _styled({"type": "grid", "columns": 2, "square": False, "cards": reservoir_group})
        )

    control_tiles = _cards(
        _tile(
            _entity(entities, device_id, "battery_backup_mode"),
            "Battery backup mode",
            confirmation=(
                "Change Battery Backup Mode? This changes lighting, dosing, and the "
                "circulation schedule."
            ),
        ),
        _tile(
            _entity(entities, device_id, "nutrient_dosing_enabled"),
            "Nutrient auto dosing",
            confirmation=(
                "Change nutrient automatic dosing? Enabling may run commissioned pumps "
                "after the controller completes its safety refresh."
            ),
        ),
        _tile(
            _entity(entities, device_id, "ph_dosing_enabled"),
            "pH auto dosing",
            confirmation=(
                "Change pH automatic dosing? Enabling may run commissioned correction "
                "pumps after the controller completes its safety refresh."
            ),
        ),
    )
    if control_tiles:
        overview_cards.append(
            _styled({"type": "grid", "columns": 3, "square": False, "cards": control_tiles})
        )

    output_tiles = _cards(
        _tile(
            _entity(entities, device_id, "grow_light_output_intent"),
            "Grow light output intent",
        ),
        _tile(
            _entity(entities, device_id, "circulation_output_intent"),
            "Circulation output intent",
        ),
        _tile(_entity(entities, device_id, "dosing_phase"), "Dosing phase"),
        _tile(
            _entity(entities, device_id, "automatic_dosing_hold_reason"),
            "Automatic dosing status",
        ),
    )
    if output_tiles:
        overview_cards.append(
            _styled({"type": "grid", "columns": 2, "square": False, "cards": output_tiles})
        )

    nutrient_cards: list[dict[str, Any]] = []
    bottle_gauges: list[dict[str, Any]] = []
    for role, label in SOLUTION_ROLES:
        percent = _entity(entities, device_id, f"solution_{role}_percentage")
        remaining = _entity(entities, device_id, f"solution_{role}_remaining")
        if percent:
            bottle_gauges.append(
                _styled(
                    {
                        "type": "gauge",
                        "entity": percent,
                        "name": label,
                        "needle": True,
                        "min": 0,
                        "max": 100,
                        "severity": {"red": 0, "yellow": 20, "green": 30},
                    }
                )
            )
        tile = _tile(remaining, f"{label} remaining")
        if tile:
            bottle_gauges.append(tile)
    if bottle_gauges:
        nutrient_cards.append(
            _styled({"type": "grid", "columns": 3, "square": False, "cards": bottle_gauges})
        )
    pump_entities = [
        entity_id
        for channel in range(1, 6)
        if (entity_id := _entity(entities, device_id, f"pump_{channel}_status"))
    ]
    if pump_entities:
        nutrient_cards.append(
            _styled(
                {
                    "type": "entities",
                    "title": "Dosing channels",
                    "entities": pump_entities,
                    "show_header_toggle": False,
                }
            )
        )

    history_cards: list[dict[str, Any]] = []
    trend_entities = [
        entity_id
        for key in (
            "ec",
            "ph",
            "water_temperature",
            "air_temperature",
            "air_humidity",
            "reservoir_level",
        )
        if (entity_id := _entity(entities, device_id, key))
    ]
    if trend_entities:
        history_cards.append(
            _styled(
                {
                    "type": "statistics-graph",
                    "title": "Seven-day environment",
                    "days_to_show": 7,
                    "chart_type": "line",
                    "stat_types": ["min", "mean", "max"],
                    "entities": trend_entities,
                }
            )
        )
    usage_entities = [
        entity_id
        for key in (
            "water_used_24h",
            "water_added_24h",
            "reservoir_refills_24h",
            "automatic_dose_total_24h",
            "automatic_dose_count_24h",
            "system_runtime_24h",
            "light_output_runtime_24h",
            "main_pump_runtime_24h",
        )
        if (entity_id := _entity(entities, device_id, key))
    ]
    usage_entities.extend(
        entity_id
        for role, _label in SOLUTION_ROLES
        if (entity_id := _entity(entities, device_id, f"solution_{role}_usage_24h"))
    )
    if usage_entities:
        history_cards.append(
            _styled(
                {
                    "type": "entities",
                    "title": "Last 24 hours",
                    "entities": usage_entities,
                    "show_header_toggle": False,
                }
            )
        )
    logbook_entities = [
        entity_id
        for key in (
            "active_fault",
            "battery_backup_mode",
            "nutrient_dosing_enabled",
            "ph_dosing_enabled",
            "grow_light_output_intent",
            "circulation_output_intent",
        )
        if (entity_id := _entity(entities, device_id, key))
    ]
    if logbook_entities:
        history_cards.append(
            _styled(
                {
                    "type": "logbook",
                    "title": "Operational logbook",
                    "hours_to_show": 24,
                    "entities": logbook_entities,
                }
            )
        )

    return {
        "title": device_name,
        "views": [
            {
                "title": "Overview",
                "path": "overview",
                "icon": "mdi:sprout",
                "cards": overview_cards,
            },
            {
                "title": "Nutrients",
                "path": "nutrients",
                "icon": "mdi:bottle-tonic-plus-outline",
                "cards": nutrient_cards,
            },
            {
                "title": "History & Usage",
                "path": "history",
                "icon": "mdi:chart-line",
                "cards": history_cards,
            },
        ],
    }


def build_dashboard_text(
    device_id: str,
    device_name: str,
    entities: dict[str, str],
) -> str:
    """Serialize the generated dashboard as safe, ordered YAML."""

    return yaml.safe_dump(
        build_dashboard_config(device_id, device_name, entities),
        sort_keys=False,
        allow_unicode=True,
        width=100,
    )


def entity_map(hass, device_id: str) -> dict[str, str]:
    """Resolve stable integration unique IDs to this install's entity IDs."""

    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_device(identifiers={(DOMAIN, device_id)})
    if device is None:
        raise HomeAssistantError("HydroColumn device is not available yet")
    return {
        entry.unique_id: entry.entity_id
        for entry in er.async_entries_for_device(entity_registry, device.id)
        if entry.disabled_by is None
        and entry.entity_id
        and (state := hass.states.get(entry.entity_id)) is not None
        and state.state != STATE_UNAVAILABLE
    }


def _write_dashboard(destination_dir: Path, destination: Path, text: str) -> None:
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")


async def async_export_dashboard(hass, device_id: str, device_name: str) -> Path:
    """Generate and write one controller dashboard off the event loop."""

    entities = entity_map(hass, device_id)
    text = build_dashboard_text(device_id, device_name, entities)
    destination_dir = Path(hass.config.path("dashboards"))
    destination = destination_dir / dashboard_filename(device_id, device_name)
    await hass.async_add_executor_job(
        _write_dashboard,
        destination_dir,
        destination,
        text,
    )
    return destination


def relative_dashboard_path(hass, destination: Path) -> str:
    """Return a configuration-directory-relative dashboard path."""

    try:
        return str(destination.relative_to(Path(hass.config.path())))
    except ValueError:
        return str(destination)


def registration_block(
    hass,
    device_id: str,
    device_name: str,
    destination: Path,
) -> str:
    """Return the exact current YAML dashboard registration block."""

    key = dashboard_registration_key(device_id, device_name)
    relative = relative_dashboard_path(hass, destination)
    return (
        "lovelace:\n"
        "  dashboards:\n"
        f"    {key}:\n"
        "      mode: yaml\n"
        f"      title: {json.dumps(device_name)}\n"
        "      icon: mdi:sprout\n"
        "      show_in_sidebar: true\n"
        f"      filename: {json.dumps(relative)}"
    )
