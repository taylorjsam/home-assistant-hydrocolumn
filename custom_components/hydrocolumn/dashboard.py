"""Generate a ready-to-register HydroColumn Lovelace dashboard."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, SOLUTION_ROLES

DASHBOARD_THEME = "hydrocolumn"
MAIN_CARD_SPACING = 8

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


def _controller_slug(device_id: str) -> str:
    """Return a path-safe controller slug without duplicating the domain."""

    slug = _slugify(device_id)
    prefix = f"{DOMAIN}_"
    return slug.removeprefix(prefix) or "controller"


def dashboard_filename(device_id: str, device_name: str) -> str:
    """Return a deterministic per-controller dashboard filename."""

    del device_name
    return f"{DOMAIN}_{_controller_slug(device_id)}.yaml"


def dashboard_registration_key(device_id: str, device_name: str) -> str:
    """Return a sidebar-safe key containing the required hyphen."""

    del device_name
    return f"{DOMAIN}-{_controller_slug(device_id).replace('_', '-')}"


def _entity(entities: dict[str, str], device_id: str, key: str) -> str | None:
    return entities.get(f"{device_id}_{key}")


def _switch_item(
    entity_id: str | None,
    name: str,
    *,
    icon: str,
    confirmation: str,
    color: str,
) -> dict[str, Any] | None:
    if not entity_id:
        return None
    return {
        "entity": entity_id,
        "name": name,
        "icon": icon,
        "color": color,
        "tap_action": {
            "action": "toggle",
            "confirmation": {"text": confirmation},
        },
    }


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
        "type": "custom:hydrocolumn-entities",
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


def _history_graph(
    title: str,
    series: list[tuple[str | None, str]],
    *,
    hours: int = 24,
) -> dict[str, Any] | None:
    """A styled wrapper around HA's native history graph and interactions."""

    entities = [{"entity": eid, "color": color} for eid, color in series if eid]
    if not entities:
        return None
    return {
        "type": "custom:hydrocolumn-history",
        "title": title,
        "hours_to_show": hours,
        "entities": entities,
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


def _pumps(rows: list[tuple[str | None, str]]) -> dict[str, Any] | None:
    """A bundled HydroColumn pump-status list."""

    entities = [{"entity": eid, "name": name} for eid, name in rows if eid]
    if not entities:
        return None
    return {
        "type": "custom:hydrocolumn-pumps",
        "title": "Dosing pumps",
        "entities": entities,
    }


def _system_item(
    entity_id: str | None,
    name: str,
    icon: str,
    on_label: str,
    off_label: str,
    color: str,
    *,
    alert: bool = False,
) -> dict[str, Any] | None:
    """Describe one entity in the bundled system-summary card."""

    if not entity_id:
        return None
    return {
        "entity": entity_id,
        "name": name,
        "icon": icon,
        "on_label": on_label,
        "off_label": off_label,
        "color": color,
        "alert": alert,
    }


def _system_summary(items: list[dict[str, Any] | None]) -> dict[str, Any] | None:
    """Build the compact bundled system-summary card."""

    resolved = [item for item in items if item is not None]
    if not resolved:
        return None
    return {"type": "custom:hydrocolumn-system", "entities": resolved}


def _switches(items: list[dict[str, Any] | None]) -> dict[str, Any] | None:
    """Build the bundled three-control switch card."""

    resolved = [item for item in items if item is not None]
    if not resolved:
        return None
    return {"type": "custom:hydrocolumn-switches", "entities": resolved}


def _heading(title: str, icon: str | None = None) -> dict[str, Any]:
    """A section title row (built-in heading card, no frontend dependency)."""

    card: dict[str, Any] = {"type": "heading", "heading": title}
    if icon:
        card["icon"] = icon
    return card


def _section(card: dict[str, Any] | None) -> dict[str, Any] | None:
    """Wrap a single self-titled card as its own dashboard section."""

    return {"type": "grid", "cards": [card]} if card else None


def _vertical_stack(*cards: dict[str, Any] | None) -> dict[str, Any] | None:
    """Keep one responsive dashboard column in a built-in vertical stack."""

    content = _cards(*cards)
    if not content:
        return None
    for card in content[:-1]:
        if str(card.get("type", "")).startswith("custom:hydrocolumn-"):
            card["spacing_after"] = MAIN_CARD_SPACING
    return {
        "type": "vertical-stack",
        "cards": content,
        "grid_options": {"columns": 12, "rows": "auto"},
    }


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
    status_card = (
        {
            "type": "custom:hydrocolumn-status",
            "entity": controller_status,
            "flood_entity": field("flood"),
        }
        if controller_status
        else None
    )

    stats_card = _stats(
        [
            (field("ec"), "EC", 2, COLOR_EC),
            (field("ph"), "pH", 2, COLOR_PH),
            (field("water_temperature"), "Water temp", 1, COLOR_WATER),
            (field("air_temperature"), "Air temp", 1, COLOR_AIR),
            (field("air_humidity"), "Humidity", 1, COLOR_HUMIDITY),
            (field("reservoir_level"), "Reservoir", 1, COLOR_RESERVOIR),
        ]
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
    nutrient_card = _bars(bottle_rows, title="Nutrient reserves", aux="low < 20%")

    system_card = _system_summary(
        [
            _system_item(
                field("grow_light_output_intent"),
                "Lights",
                "mdi:lightbulb-on-outline",
                "Light on",
                "No light",
                "#E6B23C",
            ),
            _system_item(
                field("circulation_output_intent"),
                "Pump",
                "mdi:pump",
                "Running",
                "Not running",
                COLOR_WATER,
            ),
            _system_item(
                field("automatic_dosing_ready"),
                "Dosing",
                "mdi:shield-check-outline",
                "Ready",
                "Not ready",
                COLOR_EC,
            ),
        ]
    )
    switch_card = _switches(
        [
            _switch_item(
                field("battery_backup_mode"),
                "Battery backup",
                icon="mdi:battery-heart-variant",
                confirmation=battery_confirm,
                color="#8AA890",
            ),
            _switch_item(
                field("nutrient_dosing_enabled"),
                "Nutrient dosing",
                icon="mdi:flask-plus-outline",
                confirmation=nutrient_confirm,
                color=COLOR_AIR,
            ),
            _switch_item(
                field("ph_dosing_enabled"),
                "pH dosing",
                icon="mdi:ph",
                confirmation=ph_confirm,
                color=COLOR_AIR,
            ),
        ]
    )
    pump_rows = [(field(f"pump_{channel}_status"), f"Pump {channel}") for channel in range(1, 6)]
    live_and_system_stack = _vertical_stack(
        status_card,
        stats_card,
        system_card,
        switch_card,
    )
    reserves_and_pumps_stack = _vertical_stack(nutrient_card, _pumps(pump_rows))

    # One two-column-spanning section avoids the Z-grid's shared row heights.
    # Each 12-column vertical stack occupies one desktop column; Home Assistant
    # collapses the spanning section and stacks both cards on narrow screens.
    glance_stacks = _cards(live_and_system_stack, reserves_and_pumps_stack)
    if len(glance_stacks) == 1:
        glance_stacks[0]["grid_options"]["columns"] = "full"
    glance_sections = (
        [{"type": "grid", "column_span": 2, "cards": glance_stacks}]
        if glance_stacks
        else []
    )

    # ---- Details ------------------------------------------------------------
    detail_sections = _cards(
        _section(_history_graph("EC", [(field("ec"), COLOR_EC)])),
        _section(_history_graph("pH", [(field("ph"), COLOR_PH)])),
        _section(
            _history_graph(
                "Temperature",
                [
                    (field("air_temperature"), COLOR_AIR),
                    (field("water_temperature"), COLOR_WATER),
                ],
            )
        ),
        _section(
            _history_graph("Humidity", [(field("air_humidity"), COLOR_HUMIDITY)])
        ),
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
        if entry.disabled_by is None and entry.entity_id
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
