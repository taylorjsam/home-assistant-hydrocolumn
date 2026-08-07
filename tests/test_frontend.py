"""Tests for the bundled Lovelace card registration."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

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
        await async_register_frontend(hass)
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
