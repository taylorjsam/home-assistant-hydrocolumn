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

# Colorblind-validated series hues, reused by the bundled hydrocolumn-* cards so
# each metric keeps a stable identity colour on the dark forest surface.
COLOR_EC = "#46AE58"
COLOR_PH = "#1F9E8C"
COLOR_WATER = "#2E86C4"
COLOR_AIR = "#C6841F"
COLOR_HUMIDITY = "#2E86C4"
COLOR_RESERVOIR = "#3FA7DE"

# Nutrient bottle identity colours (role dot only; the bar fill is severity-based).
# These match the General Hydroponics Flora series colours the controller uses.
SOLUTION_COLORS = {
    "micro": "#8E24AA",  # FloraMicro
    "gro": "#43A047",  # FloraGro
    "bloom": "#FF4FA3",  # FloraBloom
    "ph_down": "#FF6D00",  # pH Down
    "ph_up": "#2979FF",  # pH Up
}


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
    return card


def _cards(*cards: dict[str, Any] | None) -> list[dict[str, Any]]:
    return [card for card in cards if card is not None]


def _entities_card(
    title: str | None,
    rows: list[tuple[str | None, str]],
) -> dict[str, Any] | None:
    entities = [{"entity": eid, "name": name} for eid, name in rows if eid]
    if not entities:
        return None
    card: dict[str, Any] = {
        "type": "entities",
        "entities": entities,
        "show_header_toggle": False,
    }
    if title:
        card["title"] = title
    return card


def _stat(
    entity_id: str | None,
    name: str,
    *,
    digits: int,
    color: str,
) -> dict[str, Any] | None:
    """A bundled hydrocolumn-stat card (big value, sparkline, 24h range)."""

    if not entity_id:
        return None
    return {
        "type": "custom:hydrocolumn-stat",
        "entity": entity_id,
        "name": name,
        "digits": digits,
        "color": color,
        "hours": 24,
    }


def _stats(
    metrics: list[tuple[str | None, str, int, str]],
    *,
    hours: int = 24,
) -> dict[str, Any] | None:
    """A responsive row of stat tiles that reflows to the available width."""

    resolved = [
        {"entity": eid, "name": name, "digits": digits, "color": color}
        for eid, name, digits, color in metrics
        if eid
    ]
    if not resolved:
        return None
    return {"type": "custom:hydrocolumn-stats", "metrics": resolved, "hours": hours}


def _chart(
    title: str,
    series: list[tuple[str | None, str, str]],
    *,
    hours: int = 24,
) -> dict[str, Any] | None:
    """A bundled hydrocolumn-chart card over one or more resolved entities."""

    resolved = [
        {"entity": eid, "name": name, "color": color}
        for eid, name, color in series
        if eid
    ]
    if not resolved:
        return None
    return {
        "type": "custom:hydrocolumn-chart",
        "title": title,
        "hours": hours,
        "series": resolved,
    }


def _bars(
    rows: list[tuple[str | None, str | None, str, str]],
    *,
    title: str | None = None,
    aux: str | None = None,
    low: int = 20,
    warn: int = 30,
) -> dict[str, Any] | None:
    """A bundled hydrocolumn-bars card (severity-coloured level bars)."""

    bars: list[dict[str, Any]] = []
    for value, secondary, name, color in rows:
        if not value:
            continue
        bar: dict[str, Any] = {"value": value, "name": name, "color": color}
        if secondary:
            bar["secondary"] = secondary
        bars.append(bar)
    if not bars:
        return None
    card: dict[str, Any] = {
        "type": "custom:hydrocolumn-bars",
        "low": low,
        "warn": warn,
        "bars": bars,
    }
    if title:
        card["title"] = title
    if aux:
        card["aux"] = aux
    return card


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


def _section(card: dict[str, Any] | None) -> dict[str, Any] | None:
    """Wrap a single self-titled card as its own dashboard section."""

    return {"type": "grid", "cards": [card]} if card else None


def build_dashboard_config(
    device_id: str,
    device_name: str,
    entities: dict[str, str],
) -> dict[str, Any]:
    """Build the two-view HydroColumn dashboard from resolved entity IDs.

    Every card is backed by a real registered entity. The ``hydrocolumn-*``
    cards are bundled with the integration (no third-party dependency); all
    other cards are Home Assistant built-ins.
    """

    def field(key: str) -> str | None:
        return _entity(entities, device_id, key)

    battery_confirm = (
        "Change Battery Backup Mode? This changes lighting, dosing, and the "
        "circulation schedule."
    )
    nutrient_confirm = (
        "Change nutrient automatic dosing? Enabling may run commissioned pumps "
        "after the controller completes its safety refresh."
    )
    ph_confirm = (
        "Change pH automatic dosing? Enabling may run commissioned correction "
        "pumps after the controller completes its safety refresh."
    )

    # ---- At a glance --------------------------------------------------------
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
    status_card = (
        {"type": "markdown", "content": status_template} if controller_status else None
    )

    stats_card = _stats(
        [
            (field("ec"), "EC", 2, COLOR_EC),
            (field("ph"), "pH", 2, COLOR_PH),
            (field("water_temperature"), "Water temp", 1, COLOR_WATER),
            (field("air_temperature"), "Air temp", 1, COLOR_AIR),
            (field("air_humidity"), "Humidity", 1, COLOR_HUMIDITY),
        ]
    )
    live_panel = _panel("Live status", "mdi:leaf", status_card, stats_card)

    reservoir_inner = _cards(
        _stat(field("reservoir_level"), "Reservoir level", digits=1, color=COLOR_RESERVOIR),
        _entities_card(
            None,
            [
                (field("reservoir_volume"), "Volume"),
                (field("reservoir_refills_24h"), "Refills (24h)"),
                (field("main_pump_runtime_24h"), "Circulation runtime (24h)"),
            ],
        ),
    )
    reservoir_panel = _panel(
        "Reservoir",
        "mdi:cup-water-outline",
        _grid(reservoir_inner, len(reservoir_inner)) if reservoir_inner else None,
    )

    bottle_rows = [
        (
            field(f"solution_{role}_percentage"),
            field(f"solution_{role}_remaining"),
            label,
            SOLUTION_COLORS.get(role, COLOR_EC),
        )
        for role, label in SOLUTION_ROLES
    ]
    nutrient_panel = _section(
        _bars(bottle_rows, title="Nutrient reserves", aux="low < 20%")
    )

    chip_tiles = _cards(
        _tile(field("grow_light_output_intent"), "Grow light", color="amber"),
        _tile(field("circulation_output_intent"), "Circulation", color="light-blue"),
        _tile(field("automatic_dosing_ready"), "Auto dosing", color="green"),
        _tile(field("chemistry_sample_fresh"), "Chemistry", color="teal"),
        _tile(field("battery_backup_mode"), "Battery backup", confirmation=battery_confirm),
        _tile(field("nutrient_dosing_enabled"), "Nutrient dosing", confirmation=nutrient_confirm),
        _tile(field("ph_dosing_enabled"), "pH dosing", confirmation=ph_confirm),
        _tile(field("flood"), "Flood"),
    )
    pump_rows = [(field(f"pump_{channel}_status"), f"Pump {channel}") for channel in range(1, 6)]
    status_panel = _panel(
        "System status",
        "mdi:gauge",
        _grid(chip_tiles, 4) if chip_tiles else None,
        _entities_card("Dosing pumps", pump_rows),
    )

    glance_sections = _cards(live_panel, reservoir_panel, nutrient_panel, status_panel)

    # ---- Details ------------------------------------------------------------
    detail_sections = _cards(
        _section(_chart("EC", [(field("ec"), "EC", COLOR_EC)])),
        _section(_chart("pH", [(field("ph"), "pH", COLOR_PH)])),
        _section(
            _chart(
                "Temperature",
                [
                    (field("air_temperature"), "Air", COLOR_AIR),
                    (field("water_temperature"), "Water", COLOR_WATER),
                ],
            )
        ),
        _section(_chart("Humidity", [(field("air_humidity"), "RH", COLOR_HUMIDITY)])),
        _section(
            _entities_card(
                "Last 24 hours",
                [
                    (field("automatic_dose_total_24h"), "Auto dose total"),
                    (field("automatic_dose_count_24h"), "Auto dose count"),
                    (field("solution_ph_up_usage_24h"), "pH Up dosed"),
                    (field("solution_ph_down_usage_24h"), "pH Down dosed"),
                    (field("water_used_24h"), "Water used"),
                    (field("water_added_24h"), "Water added"),
                    (field("reservoir_refills_24h"), "Reservoir refills"),
                    (field("system_runtime_24h"), "System runtime"),
                ],
            )
        ),
        _section(
            _entities_card(
                "Controller",
                [
                    (field("controller_status"), "Status"),
                    (field("chemistry_sample_state"), "Chemistry sample"),
                    (field("dosing_phase"), "Dosing phase"),
                    (field("automatic_dosing_ready"), "Auto dosing"),
                    (field("grow_light_output_intent"), "Grow light"),
                    (field("light_output_runtime_24h"), "Grow light runtime (24h)"),
                    (field("circulation_output_intent"), "Circulation"),
                    (field("main_pump_runtime_24h"), "Circulation runtime (24h)"),
                ],
            )
        ),
    )

    return {
        "title": device_name,
        "views": [
            {
                "title": "At a glance",
                "path": "at-a-glance",
                "icon": "mdi:view-dashboard-outline",
                "type": "sections",
                "max_columns": 2,
                "theme": DASHBOARD_THEME,
                "sections": glance_sections,
            },
            {
                "title": "Details",
                "path": "details",
                "icon": "mdi:chart-line",
                "type": "sections",
                "max_columns": 2,
                "theme": DASHBOARD_THEME,
                "sections": detail_sections,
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
