"""Tests for setup, discovery, duplicate prevention, and credential updates."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hydrocolumn.api import HydroColumnAuthError
from custom_components.hydrocolumn.const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_DEVICE_ID,
    DOMAIN,
)


async def test_setup_form_only_requests_address_and_api_key(hass) -> None:
    """The setup routine never asks for a username or web password."""

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    fields = {marker.schema for marker in result["data_schema"].schema}
    assert result["type"] is FlowResultType.FORM
    assert fields == {CONF_BASE_URL, CONF_API_KEY}


async def test_manual_setup(hass, status_payload) -> None:
    """Manual setup validates the token and stores the stable controller ID."""

    with (
        patch(
            "custom_components.hydrocolumn.config_flow._async_validate_connection",
            return_value=status_payload,
        ),
        patch(
            "custom_components.hydrocolumn.async_setup_entry",
            AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={
                CONF_BASE_URL: "192.0.2.42",
                CONF_API_KEY: "permanent-token",
            },
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kitchen HydroColumn"
    assert result["result"].unique_id == "hydrocolumn-f61b44"
    assert result["data"] == {
        CONF_BASE_URL: "http://192.0.2.42",
        CONF_API_KEY: "permanent-token",
        CONF_DEVICE_ID: "hydrocolumn-f61b44",
    }


async def test_invalid_token_stays_in_form(hass) -> None:
    """Authentication errors are mapped to a config-flow form error."""

    with patch(
        "custom_components.hydrocolumn.config_flow._async_validate_connection",
        side_effect=HydroColumnAuthError,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_BASE_URL: "http://controller.test", CONF_API_KEY: "bad"},
        )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_duplicate_controller_is_aborted(hass, status_payload) -> None:
    """The controller-owned device ID prevents duplicate config entries."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hydrocolumn-f61b44",
        data={
            CONF_BASE_URL: "http://old-controller.test",
            CONF_API_KEY: "old-token",
            CONF_DEVICE_ID: "hydrocolumn-f61b44",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.hydrocolumn.config_flow._async_validate_connection",
            return_value=status_payload,
        ),
        patch(
            "custom_components.hydrocolumn.async_setup_entry",
            AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": config_entries.SOURCE_USER},
            data={CONF_BASE_URL: "http://new.test", CONF_API_KEY: "new-token"},
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_filtered_zeroconf_discovery(hass, status_payload) -> None:
    """Filtered HTTP discovery prefills the URL but still requires the API token."""

    discovery = ZeroconfServiceInfo(
        ip_address="192.0.2.20",
        ip_addresses=["192.0.2.20"],
        port=80,
        hostname="hydrocolumn-f61b44.local.",
        type="_http._tcp.local.",
        name="Kitchen HydroColumn._http._tcp.local.",
        properties={"id": "hydrocolumn-f61b44"},
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_ZEROCONF},
        data=discovery,
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "zeroconf_confirm"

    with (
        patch(
            "custom_components.hydrocolumn.config_flow._async_validate_connection",
            return_value=status_payload,
        ),
        patch(
            "custom_components.hydrocolumn.async_setup_entry",
            AsyncMock(return_value=True),
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_BASE_URL: "http://hydrocolumn-f61b44.local:80",
                CONF_API_KEY: "permanent-token",
            },
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "hydrocolumn-f61b44"


async def test_reauth_replaces_only_token(hass, status_payload) -> None:
    """Reauthentication verifies the same controller before replacing its token."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hydrocolumn-f61b44",
        data={
            CONF_BASE_URL: "http://controller.test",
            CONF_API_KEY: "expired-token",
            CONF_DEVICE_ID: "hydrocolumn-f61b44",
        },
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_REAUTH, "entry_id": entry.entry_id},
        data=dict(entry.data),
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    with patch(
        "custom_components.hydrocolumn.config_flow._async_validate_connection",
        return_value=status_payload,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_API_KEY: "replacement-token"}
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "replacement-token"
    assert entry.data[CONF_BASE_URL] == "http://controller.test"


async def test_reconfigure_address_and_token(hass, status_payload) -> None:
    """Reconfigure safely updates a URL and token for the same device ID."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hydrocolumn-f61b44",
        data={
            CONF_BASE_URL: "http://controller.test",
            CONF_API_KEY: "old-token",
            CONF_DEVICE_ID: "hydrocolumn-f61b44",
        },
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.hydrocolumn.config_flow._async_validate_connection",
        return_value=status_payload,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={
                "source": config_entries.SOURCE_RECONFIGURE,
                "entry_id": entry.entry_id,
            },
            data={CONF_BASE_URL: "http://reserved.test", CONF_API_KEY: "new-token"},
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_BASE_URL] == "http://reserved.test"
    assert entry.data[CONF_API_KEY] == "new-token"
