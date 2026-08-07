"""Serve and register the bundled HydroColumn Lovelace cards.

The integration ships its own Lovelace cards as a single JavaScript module and
loads them itself, so there is no HACS package or manual dashboard resource for
the user to install. The cards only render Home Assistant entity state and
Recorder history; they never contact the controller.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

CARD_URL_PATH = "/hydrocolumn_frontend/hydrocolumn-cards.js"
CARD_FILENAME = "hydrocolumn-cards.js"
_REGISTERED = "frontend_registered"
_STATIC_REGISTERED = "frontend_static_registered"
_REGISTRATION_LOCK = "frontend_registration_lock"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the card module and inject it once for the whole frontend."""

    data = hass.data.setdefault(DOMAIN, {})
    if data.get(_REGISTERED):
        return

    http = getattr(hass, "http", None)
    if http is None or not hasattr(http, "async_register_static_paths"):
        # http is unavailable (e.g. a stripped-down test environment). The cards
        # are an optional convenience, so skip rather than fail entry setup.
        return

    lock = data.setdefault(_REGISTRATION_LOCK, asyncio.Lock())
    async with lock:
        if data.get(_REGISTERED):
            return

        if not data.get(_STATIC_REGISTERED):
            module = Path(__file__).parent / "frontend" / CARD_FILENAME
            await http.async_register_static_paths(
                [StaticPathConfig(CARD_URL_PATH, str(module), False)]
            )
            data[_STATIC_REGISTERED] = True

        integration = await async_get_integration(hass, DOMAIN)
        add_extra_js_url(hass, f"{CARD_URL_PATH}?v={integration.version}")
        data[_REGISTERED] = True
