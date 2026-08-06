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

DASHBOARD_THEME = "hydrocolumn"

CARD_STYLE = """ha-card {
  background: #253828;
  border: 1px solid #3A5C3A;
  border-radius: 14px;
  color: #C4DFC4;
  box-shadow: none;
}
ha-card .card-header,
ha-card h1, ha-card h2, ha-card h3 {
  color: #8FC88A;
  letter-spacing: 0.01em;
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
    color: str | None = None,
) -> dict[str, Any] | None:
    if not entity_id:
        return None
    card: dict[str, Any] = {"type": "tile", "entity": entity_id, "name": name}
    if color is not None:
        card["color"] = color
    if confirmation is not None:
        card["features"] = [{"type": "toggle"}]
        card["tap_action"] = {
            "action": "toggle",
            "confirmation": {"text": confirmation},
        }
    return _styled(card)


def _cards(*cards: dict[str, Any] | None) -> list[dict[str, Any]]:
    return [card for card in cards if card is not None]


def _heading(title: str, icon: str | None = None) -> dict[str, Any]:
    """A section title row (built-in heading card, no frontend dependency)."""

    card: dict[str, Any] = {"type": "heading", "heading": title}
    if icon:
        card["icon"] = icon
    return card


def _grid(cards: list[dict[str, Any]], columns: int) -> dict[str, Any]:
    """Arrange small cards in a fixed-column grid inside a section."""

    return {"type": "grid", "columns": columns, "square": False, "cards": cards}


def _panel(
    title: str,
    icon: str | None,
    *cards: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Group a heading with its content as one dashboard section.

    Returns ``None`` when every card resolved empty so the section is omitted.
    """

    content = _cards(*cards)
    if not content:
        return None
    return {"type": "grid", "cards": [_heading(title, icon), *content]}


def build_dashboard_config(
    device_id: str,
    device_name: str,
    entities: dict[str, str],
) -> dict[str, Any]:
    """Build a three-view, section-based dashboard from resolved entity IDs."""

    def field(key: str) -> str | None:
        return _entity(entities, device_id, key)

    # -- Overview -------------------------------------------------------------
    controller_status = field("controller_status")
    status_template = f"""{{% set status = states({json.dumps(controller_status or "")}) %}}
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
    metric_tiles = _cards(
        _tile(field("ec"), "EC", color="light-green"),
        _tile(field("ph"), "pH", color="teal"),
        _tile(field("water_temperature"), "Water temp", color="light-blue"),
        _tile(field("air_temperature"), "Air temp", color="orange"),
        _tile(field("air_humidity"), "Air humidity", color="cyan"),
        _tile(field("chemistry_sample_fresh"), "Chemistry", color="green"),
    )
    live_panel = _panel(
        "Live status",
        "mdi:leaf",
        _styled({"type": "markdown", "content": status_template}),
        _grid(metric_tiles, 2) if metric_tiles else None,
    )

    reservoir_gauge = None
    if reservoir_pct := field("reservoir_level"):
        reservoir_gauge = _styled(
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
    reservoir_tiles = _cards(
        _tile(field("reservoir_volume"), "Reservoir volume", color="light-blue"),
        _tile(field("flood"), "Flood sensor"),
        _tile(field("low_water"), "Low water"),
        _tile(field("water_level_sensor_fault"), "Level sensor"),
    )
    reservoir_panel = _panel(
        "Reservoir",
        "mdi:cup-water-outline",
        reservoir_gauge,
        _grid(reservoir_tiles, 2) if reservoir_tiles else None,
    )

    control_tiles = _cards(
        _tile(
            field("battery_backup_mode"),
            "Battery backup mode",
            confirmation=(
                "Change Battery Backup Mode? This changes lighting, dosing, and the "
                "circulation schedule."
            ),
        ),
        _tile(
            field("nutrient_dosing_enabled"),
            "Nutrient auto dosing",
            confirmation=(
                "Change nutrient automatic dosing? Enabling may run commissioned pumps "
                "after the controller completes its safety refresh."
            ),
        ),
        _tile(
            field("ph_dosing_enabled"),
            "pH auto dosing",
            confirmation=(
                "Change pH automatic dosing? Enabling may run commissioned correction "
                "pumps after the controller completes its safety refresh."
            ),
        ),
    )
    automation_panel = _panel(
        "Automation",
        "mdi:cog-outline",
        _grid(control_tiles, 1) if control_tiles else None,
    )

    output_tiles = _cards(
        _tile(field("grow_light_output_intent"), "Grow light", color="amber"),
        _tile(field("circulation_output_intent"), "Circulation", color="light-blue"),
        _tile(field("dosing_phase"), "Dosing phase"),
        _tile(field("automatic_dosing_hold_reason"), "Auto dosing"),
    )
    output_panel = _panel(
        "Outputs",
        "mdi:export",
        _grid(output_tiles, 2) if output_tiles else None,
    )

    overview_sections = _cards(
        live_panel, reservoir_panel, automation_panel, output_panel
    )

    # -- Nutrients ------------------------------------------------------------
    bottle_gauges: list[dict[str, Any]] = []
    remaining_rows: list[dict[str, str]] = []
    for role, label in SOLUTION_ROLES:
        if percent := field(f"solution_{role}_percentage"):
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
        if remaining := field(f"solution_{role}_remaining"):
            remaining_rows.append({"entity": remaining, "name": label})
    pump_rows = [
        {"entity": pump, "name": f"Pump {channel}"}
        for channel in range(1, 6)
        if (pump := field(f"pump_{channel}_status"))
    ]
    nutrient_sections = _cards(
        _panel(
            "Nutrient reserves",
            "mdi:bottle-tonic-plus-outline",
            _grid(bottle_gauges, 3) if bottle_gauges else None,
        ),
        _panel(
            "Remaining volume",
            "mdi:cup-water-outline",
            _styled(
                {
                    "type": "entities",
                    "entities": remaining_rows,
                    "show_header_toggle": False,
                }
            )
            if remaining_rows
            else None,
        ),
        _panel(
            "Dosing channels",
            "mdi:pump",
            _styled(
                {
                    "type": "entities",
                    "entities": pump_rows,
                    "show_header_toggle": False,
                }
            )
            if pump_rows
            else None,
        ),
    )

    # -- History & Usage ------------------------------------------------------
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
        if (entity_id := field(key))
    ]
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
        if (entity_id := field(key))
    ]
    usage_entities.extend(
        entity_id
        for role, _label in SOLUTION_ROLES
        if (entity_id := field(f"solution_{role}_usage_24h"))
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
        if (entity_id := field(key))
    ]
    history_sections = _cards(
        _panel(
            "Seven-day environment",
            "mdi:chart-line",
            _styled(
                {
                    "type": "statistics-graph",
                    "days_to_show": 7,
                    "chart_type": "line",
                    "stat_types": ["min", "mean", "max"],
                    "entities": trend_entities,
                }
            )
            if trend_entities
            else None,
        ),
        _panel(
            "Last 24 hours",
            "mdi:calendar-clock",
            _styled(
                {
                    "type": "entities",
                    "entities": usage_entities,
                    "show_header_toggle": False,
                }
            )
            if usage_entities
            else None,
        ),
        _panel(
            "Operational logbook",
            "mdi:clipboard-text-clock",
            _styled(
                {
                    "type": "logbook",
                    "hours_to_show": 24,
                    "entities": logbook_entities,
                }
            )
            if logbook_entities
            else None,
        ),
    )

    def _view(
        title: str,
        path: str,
        icon: str,
        sections: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "title": title,
            "path": path,
            "icon": icon,
            "type": "sections",
            "max_columns": 2,
            "theme": DASHBOARD_THEME,
            "sections": sections,
        }

    return {
        "title": device_name,
        "views": [
            _view("Overview", "overview", "mdi:sprout", overview_sections),
            _view(
                "Nutrients",
                "nutrients",
                "mdi:bottle-tonic-plus-outline",
                nutrient_sections,
            ),
            _view(
                "History & Usage",
                "history",
                "mdi:chart-line",
                history_sections,
            ),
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
