"""Tests for the bundled Lovelace card registration."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.hydrocolumn.const import DOMAIN
from custom_components.hydrocolumn.frontend import (
    CARD_URL_PATH,
    async_register_frontend,
)


async def test_registers_static_path_and_injects_once(hass) -> None:
    """The card module is served and injected exactly once, even if called twice."""

    hass.data.pop(DOMAIN, None)
    http = MagicMock()
    http.async_register_static_paths = AsyncMock()
    hass.http = http

    with (
        patch("custom_components.hydrocolumn.frontend.add_extra_js_url") as inject,
        patch(
            "custom_components.hydrocolumn.frontend.async_get_integration",
            AsyncMock(return_value=MagicMock(version="9.9.9")),
        ),
    ):
        await asyncio.gather(
            async_register_frontend(hass),
            async_register_frontend(hass),
        )
        await async_register_frontend(hass)

    assert http.async_register_static_paths.await_count == 1
    assert inject.call_count == 1
    injected_url = inject.call_args[0][1]
    assert injected_url.startswith(CARD_URL_PATH)
    assert "9.9.9" in injected_url


async def test_skips_gracefully_without_http(hass) -> None:
    """Missing http (e.g. a minimal environment) never blocks entry setup."""

    hass.data.pop(DOMAIN, None)
    hass.http = None

    with patch("custom_components.hydrocolumn.frontend.add_extra_js_url") as inject:
        await async_register_frontend(hass)

    assert inject.call_count == 0
    assert not hass.data.get(DOMAIN, {}).get("frontend_registered")


async def test_retries_after_static_path_registration_failure(hass) -> None:
    """A failed static registration never leaves a false success marker."""

    hass.data.pop(DOMAIN, None)
    http = MagicMock()
    http.async_register_static_paths = AsyncMock(
        side_effect=[RuntimeError("registration failed"), None]
    )
    hass.http = http

    with (
        patch("custom_components.hydrocolumn.frontend.add_extra_js_url") as inject,
        patch(
            "custom_components.hydrocolumn.frontend.async_get_integration",
            AsyncMock(return_value=MagicMock(version="9.9.9")),
        ),
    ):
        with pytest.raises(RuntimeError, match="registration failed"):
            await async_register_frontend(hass)
        assert not hass.data[DOMAIN].get("frontend_registered")

        await async_register_frontend(hass)

    assert http.async_register_static_paths.await_count == 2
    assert inject.call_count == 1
    assert hass.data[DOMAIN]["frontend_registered"] is True


async def test_retries_injection_without_reregistering_static_path(hass) -> None:
    """A failed script injection retries only the unfinished registration step."""

    hass.data.pop(DOMAIN, None)
    http = MagicMock()
    http.async_register_static_paths = AsyncMock()
    hass.http = http

    with (
        patch(
            "custom_components.hydrocolumn.frontend.add_extra_js_url",
            side_effect=[RuntimeError("injection failed"), None],
        ) as inject,
        patch(
            "custom_components.hydrocolumn.frontend.async_get_integration",
            AsyncMock(return_value=MagicMock(version="9.9.9")),
        ),
    ):
        with pytest.raises(RuntimeError, match="injection failed"):
            await async_register_frontend(hass)
        assert not hass.data[DOMAIN].get("frontend_registered")

        await async_register_frontend(hass)

    assert http.async_register_static_paths.await_count == 1
    assert inject.call_count == 2
    assert hass.data[DOMAIN]["frontend_registered"] is True


def test_card_module_registers_every_exported_custom_card() -> None:
    """Dashboard-only cards are present in the bundled frontend module."""

    module = (
        Path(__file__).parents[1]
        / "custom_components/hydrocolumn/frontend/hydrocolumn-cards.js"
    )
    source = module.read_text()

    assert '["hydrocolumn-status", HCStatus' in source
    assert '["hydrocolumn-pumps", HCPumps' in source
    assert '["hydrocolumn-system", HCSystem' in source
    assert '["hydrocolumn-switches", HCSwitches' in source
    assert '["hydrocolumn-history", HCHistory' in source
    assert '["hydrocolumn-entities", HCEntities' in source
    assert '_nativeType() { return "history-graph"; }' in source


def _run_card_script(test: str) -> None:
    """Run the bundled cards under Node with a minimal Lovelace host."""

    module = (
        Path(__file__).parents[1]
        / "custom_components/hydrocolumn/frontend/hydrocolumn-cards.js"
    )
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the Lovelace card lifecycle test")

    script = """
const assert = require("node:assert/strict");
const registry = new Map();
global.HTMLElement = class {
  constructor() { this.style = {}; }
  attachShadow() {
    return { innerHTML: "", querySelectorAll() { return []; } };
  }
  dispatchEvent() {}
};
global.CustomEvent = class {};
global.customElements = {
  define: (tag, klass) => registry.set(tag, klass),
  get: (tag) => registry.get(tag),
};
global.window = global;
global.window.customCards = [];
require(process.argv[process.argv.length - 1]);
"""
    result = subprocess.run(
        [node, "-e", script + test, str(module)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr or result.stdout


def test_bars_card_refreshes_without_recorder_history() -> None:
    """Bottle levels use live state without creating unused Recorder queries."""

    _run_card_script("""
const Bars = registry.get("hydrocolumn-bars");
const card = new Bars();
card.setConfig({ bars: [{ value: "sensor.level", secondary: "sensor.remaining" }] });
let historyCalls = 0;
const hass = {
  states: {
    "sensor.level": { state: "50", attributes: {} },
    "sensor.remaining": { state: "16.2", attributes: { unit_of_measurement: "fl oz" } },
  },
  callWS: async () => { historyCalls += 1; return {}; },
};
card.hass = hass;
if (!card._root.innerHTML.includes("50.0%")) process.exit(1);
if (!card._root.innerHTML.includes("16.2 fl oz")) process.exit(2);
hass.states["sensor.level"] = { state: "40", attributes: {} };
card.hass = hass;
if (!card._root.innerHTML.includes("40.0%")) process.exit(3);
hass.states["sensor.remaining"] = {
  state: "15.1", attributes: { unit_of_measurement: "fl oz" },
};
card.hass = hass;
if (!card._root.innerHTML.includes("15.1 fl oz")) process.exit(4);
if (historyCalls !== 0) process.exit(5);
""")


def test_idle_pump_updates_attributes_without_history() -> None:
    """A full dose can occur between polls with no observed state change."""
    _run_card_script("""
const card = new (registry.get("hydrocolumn-pumps"))();
card.setConfig({ entities: ["sensor.pump"] });
const pump = { state: "idle", attributes: { solution_label: "Micro", last_dose_ml: 1 } };
const hass = {
  states: { "sensor.pump": pump }, locale: { language: "en" },
  callWS: () => assert.fail("Pump rows should not need history"),
};
card.hass = hass;
assert.match(card._root.innerHTML, /Micro · last dose 1.0 mL/);
pump.attributes.last_dose_ml = 2;
card.hass = hass;
assert.match(card._root.innerHTML, /Micro · last dose 2.0 mL/);
pump.attributes.solution_label = "Gro";
card.hass = hass;
assert.match(card._root.innerHTML, /Gro · last dose 2.0 mL/);
pump.attributes.last_dose_ml = null;
card.hass = hass;
assert.doesNotMatch(card._root.innerHTML, /last dose/);
delete hass.states["sensor.pump"];
card.hass = hass;
assert.match(card._root.innerHTML, />unavailable</);
""")


def test_history_failures_respect_cache_interval_and_recover() -> None:
    """Allow live updates but retry failed Recorder calls only after two minutes."""
    _run_card_script("""
const card = new (registry.get("hydrocolumn-stats"))();
card.setConfig({ metrics: [{ entity: "sensor.ec" }] });
let now = Date.now(), calls = 0;
Date.now = () => now;
const hass = {
  states: { "sensor.ec": { state: "1.0" } }, locale: { language: "en" },
  callWS: async () => {
    if (++calls === 1) throw Error("Recorder unavailable");
    return { "sensor.ec": [{ s: "1.0", lu: now / 1000 }] };
  },
};
const tick = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  card.hass = hass;
  card.hass = hass;
  await tick();
  assert.equal(calls, 1);
  now += 119999;
  hass.states["sensor.ec"].state = "2.5";
  card.hass = hass;
  await tick();
  assert.equal(calls, 1);
  assert.match(card._root.innerHTML, />2.5</);
  now += 1;
  card.hass = hass;
  await tick();
  assert.equal(calls, 2);
  assert.match(card._root.innerHTML, /24h 1.0–2.5/);
  card.hass = hass;
  assert.equal(calls, 2);
})().catch(error => { console.error(error); process.exitCode = 1; });
""")


def test_switch_card_surfaces_service_rejections() -> None:
    """Rejected switch calls produce a visible Home Assistant toast."""

    module = (
        Path(__file__).parents[1]
        / "custom_components/hydrocolumn/frontend/hydrocolumn-cards.js"
    )
    source = module.read_text()
    switches_source = source.split("class HCSwitches", maxsplit=1)[1].split(
        "class HCChart", maxsplit=1
    )[0]

    assert "} catch (error) {" in switches_source
    assert "showToast(" in switches_source
    assert 'new CustomEvent("hass-notification"' in source
    assert "serviceErrorMessage(error)" in switches_source
