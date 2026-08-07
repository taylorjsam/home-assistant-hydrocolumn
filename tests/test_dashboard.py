"""Tests for deterministic, registry-resolved dashboard generation."""

from __future__ import annotations

import yaml
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hydrocolumn.const import DOMAIN, SOLUTION_ROLES
from custom_components.hydrocolumn.dashboard import (
    build_dashboard_text,
    dashboard_filename,
    dashboard_registration_key,
    entity_map,
    registration_block,
)


def _entity_map(device_id: str) -> dict[str, str]:
    keys = {
        "controller_status",
        "ec",
        "ph",
        "water_temperature",
        "air_temperature",
        "air_humidity",
        "chemistry_sample_fresh",
        "reservoir_level",
        "reservoir_volume",
        "flood",
        "low_water",
        "water_level_sensor_fault",
        "battery_backup_mode",
        "nutrient_dosing_enabled",
        "ph_dosing_enabled",
        "grow_light_output_intent",
        "circulation_output_intent",
        "dosing_phase",
        "automatic_dosing_ready",
        "automatic_dosing_hold_reason",
        "chemistry_sample_state",
        "water_used_24h",
        "water_added_24h",
        "reservoir_refills_24h",
        "automatic_dose_total_24h",
        "automatic_dose_count_24h",
        "system_runtime_24h",
        "light_output_runtime_24h",
        "main_pump_runtime_24h",
        "active_fault",
    }
    keys.update(f"pump_{channel}_status" for channel in range(1, 6))
    for role, _label in SOLUTION_ROLES:
        keys.update(
            {
                f"solution_{role}_remaining",
                f"solution_{role}_percentage",
                f"solution_{role}_usage_24h",
            }
        )
    return {
        f"{device_id}_{key}": f"sensor.renamed_{index}" for index, key in enumerate(sorted(keys))
    }


def _walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def test_dashboard_uses_resolved_renamed_entities_and_valid_yaml() -> None:
    """The export contains actual registry entity IDs, no template placeholders."""

    device_id = "hydrocolumn-f61b44"
    entities = _entity_map(device_id)
    text = build_dashboard_text(device_id, "Kitchen: HydroColumn #1", entities)
    dashboard = yaml.safe_load(text)

    assert dashboard["title"] == "Kitchen: HydroColumn #1"
    assert [view["title"] for view in dashboard["views"]] == ["At a glance", "Details"]
    assert all(view["type"] == "sections" for view in dashboard["views"])
    assert all(view["theme"] == "hydrocolumn" for view in dashboard["views"])
    at_a_glance = dashboard["views"][0]
    headings = [
        node["heading"]
        for node in _walk(at_a_glance)
        if isinstance(node, dict) and node.get("type") == "heading"
    ]
    assert headings == []
    assert "REPLACE" not in text
    assert f"{device_id}_" not in text
    assert "sensor.renamed_" in text

    # The only custom cards are the ones the integration bundles itself; there is
    # no third-party (HACS) frontend dependency.
    custom_types = [
        node["type"]
        for node in _walk(dashboard)
        if isinstance(node, dict) and str(node.get("type", "")).startswith("custom:")
    ]
    assert custom_types
    assert all(card_type.startswith("custom:hydrocolumn-") for card_type in custom_types)
    assert "custom:hydrocolumn-status" in custom_types
    assert "custom:hydrocolumn-system" in custom_types
    assert "custom:hydrocolumn-switches" in custom_types
    assert "custom:hydrocolumn-pumps" in custom_types
    assert "custom:hydrocolumn-history" in custom_types
    assert "custom:hydrocolumn-entities" in custom_types

    # One spanning section contains two independent vertical stacks. This avoids
    # the Sections Z-grid synchronizing their row heights on desktop while still
    # collapsing cleanly to one column on mobile.
    assert len(at_a_glance["sections"]) == 1
    glance_section = at_a_glance["sections"][0]
    assert glance_section["column_span"] == 2
    assert [card["type"] for card in glance_section["cards"]] == [
        "vertical-stack",
        "vertical-stack",
    ]
    assert all(
        card["grid_options"] == {"columns": 12, "rows": "auto"}
        for card in glance_section["cards"]
    )
    left_column_types = [card["type"] for card in glance_section["cards"][0]["cards"]]
    assert left_column_types == [
        "custom:hydrocolumn-status",
        "custom:hydrocolumn-stats",
        "custom:hydrocolumn-system",
        "custom:hydrocolumn-switches",
    ]
    assert [
        card.get("spacing_after") for card in glance_section["cards"][0]["cards"]
    ] == [8, 8, 8, None]
    system_card = glance_section["cards"][0]["cards"][2]
    assert [item["name"] for item in system_card["entities"]] == [
        "Lights",
        "Pump",
        "Dosing",
    ]
    health_card = glance_section["cards"][0]["cards"][0]
    assert health_card["flood_entity"] == entities[f"{device_id}_flood"]
    assert entities[f"{device_id}_chemistry_sample_fresh"] not in yaml.safe_dump(at_a_glance)
    switch_card = glance_section["cards"][0]["cards"][3]
    assert len(switch_card["entities"]) == 3
    right_column_types = [card["type"] for card in glance_section["cards"][1]["cards"]]
    assert right_column_types == ["custom:hydrocolumn-bars", "custom:hydrocolumn-pumps"]
    assert [
        card.get("spacing_after") for card in glance_section["cards"][1]["cards"]
    ] == [8, None]

    # Details cards share the forest surface while the graph wrapper delegates
    # rendering and interactions to Home Assistant's native history graph.
    detail_cards = [section["cards"][0] for section in dashboard["views"][1]["sections"]]
    assert [card["type"] for card in detail_cards] == [
        "custom:hydrocolumn-history",
        "custom:hydrocolumn-history",
        "custom:hydrocolumn-history",
        "custom:hydrocolumn-history",
        "custom:hydrocolumn-entities",
        "custom:hydrocolumn-entities",
    ]
    assert detail_cards[0]["entities"] == [
        {"entity": entities[f"{device_id}_ec"], "color": "#46AE58"}
    ]
    assert [series["color"] for series in detail_cards[2]["entities"]] == [
        "#C6841F",
        "#2E86C4",
    ]

    confirmations = [
        node["tap_action"]["confirmation"]["text"]
        for node in _walk(dashboard)
        if "tap_action" in node and "confirmation" in node["tap_action"]
    ]
    assert len(confirmations) == 3
    assert any("Battery Backup Mode" in value for value in confirmations)
    assert sum("automatic dosing" in value for value in confirmations) == 2


def test_missing_or_disabled_entities_are_omitted() -> None:
    """An entity absent from the resolved registry map never creates a broken card."""

    text = build_dashboard_text(
        "hydrocolumn-f61b44",
        "Kitchen HydroColumn",
        {"hydrocolumn-f61b44_ec": "sensor.custom_ec_name"},
    )
    dashboard = yaml.safe_load(text)
    serialized = yaml.safe_dump(dashboard)

    assert "sensor.custom_ec_name" in serialized
    assert "entity: null" not in serialized
    assert "entity: ''" not in serialized
    assert "nutrient_dosing_enabled" not in serialized


async def test_registry_map_keeps_enabled_registered_entities(hass) -> None:
    """Live export keeps resolved IDs despite transient state unavailability."""

    config_entry = MockConfigEntry(domain=DOMAIN, unique_id="hydrocolumn-f61b44")
    config_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={(DOMAIN, "hydrocolumn-f61b44")},
    )
    registry = er.async_get(hass)
    available = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "hydrocolumn-f61b44_ec",
        suggested_object_id="owner_renamed_ec",
        config_entry=config_entry,
        device_id=device.id,
    )
    unavailable = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "hydrocolumn-f61b44_ph",
        config_entry=config_entry,
        device_id=device.id,
    )
    disabled = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "hydrocolumn-f61b44_air_temperature",
        config_entry=config_entry,
        device_id=device.id,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    hass.states.async_set(available.entity_id, "1.2")
    hass.states.async_set(unavailable.entity_id, STATE_UNAVAILABLE)
    hass.states.async_set(disabled.entity_id, "22")

    resolved = entity_map(hass, "hydrocolumn-f61b44")
    assert resolved == {
        available.unique_id: available.entity_id,
        unavailable.unique_id: unavailable.entity_id,
    }


def test_stable_paths_and_registration_are_safe(tmp_path) -> None:
    """Export paths overwrite deterministically and emit current Lovelace keys."""

    class Config:
        def path(self, *parts):
            return str(tmp_path.joinpath(*parts))

    class Hass:
        config = Config()

    device_id = "hydrocolumn-f61b44"
    name = 'Kitchen "North" HydroColumn'
    renamed = "Dining Room HydroColumn"
    filename = dashboard_filename(device_id, name)
    assert filename == dashboard_filename(device_id, renamed)
    assert filename == "hydrocolumn_f61b44.yaml"
    key = dashboard_registration_key(device_id, name)
    assert key == dashboard_registration_key(device_id, renamed)
    assert key == "hydrocolumn-f61b44"

    destination = tmp_path / "dashboards" / filename
    block = registration_block(Hass(), device_id, name, destination)
    registration = yaml.safe_load(block)
    record = registration["lovelace"]["dashboards"][key]
    assert record["mode"] == "yaml"
    assert record["title"] == name
    assert record["filename"] == f"dashboards/{filename}"
