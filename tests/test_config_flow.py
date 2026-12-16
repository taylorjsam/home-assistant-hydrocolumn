"""Tests for HTTPS enrollment, discovery and existing entry updates."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hydrocolumn.api import HydroColumnAuthError, HydroColumnCertificateError
from custom_components.hydrocolumn.const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_CA_CERT,
    CONF_DEVICE_ID,
    DOMAIN,
)
from custom_components.hydrocolumn.tls import InvalidCertificateError

DEVICE = "hydrocolumn-f61b44"
ADDRESS = {CONF_BASE_URL: "192.0.2.42"}
CONFIRM = {"trust_certificate": True}


@pytest.fixture
def download(ca):
    with patch(
        "custom_components.hydrocolumn.config_flow.async_download_ca", return_value=ca
    ) as get:
        yield get


@pytest.fixture
def status(status_payload):
    with (
        patch(
            "custom_components.hydrocolumn.api.HydroColumnApiClient.async_get_status",
            return_value=status_payload,
        ) as get,
        patch("custom_components.hydrocolumn.async_setup_entry", AsyncMock(return_value=True)),
    ):
        yield get


def existing_entry(hass, ca=None):
    data = {
        CONF_BASE_URL: "https://controller.test" if ca else "http://controller.test:80",
        CONF_API_KEY: "saved-token",
        CONF_DEVICE_ID: DEVICE,
    }
    if ca:
        data[CONF_CA_CERT] = ca.pem
    entry = MockConfigEntry(domain=DOMAIN, unique_id=DEVICE, data=data)
    entry.add_to_hass(hass)
    return entry


async def user_flow(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def test_manual_setup(hass, ca, download, status):
    flow = hass.config_entries.flow
    result = await user_flow(hass)
    assert set(result["data_schema"].schema) == {CONF_BASE_URL}
    fid = result["flow_id"]
    result = await flow.async_configure(fid, ADDRESS)
    assert result["step_id"] == "confirm_ca"
    assert result["description_placeholders"]["fingerprint"] == ca.fingerprint
    result = await flow.async_configure(fid, {"trust_certificate": False})
    assert result["errors"] == {"base": "unconfirmed"}
    status.assert_not_awaited()
    result = await flow.async_configure(fid, CONFIRM)
    assert result["step_id"] == "token"
    status.assert_not_awaited()
    result = await flow.async_configure(fid, {CONF_API_KEY: "permanent-token"})
    await hass.async_block_till_done()
    download.assert_awaited_once()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kitchen HydroColumn"
    assert result["result"].unique_id == DEVICE
    assert result["data"] == {
        CONF_BASE_URL: "https://192.0.2.42",
        CONF_API_KEY: "permanent-token",
        CONF_DEVICE_ID: DEVICE,
        CONF_CA_CERT: ca.pem,
    }


async def test_invalid_token_stays_in_form(hass, download, status):
    status.side_effect = HydroColumnAuthError
    submit = hass.config_entries.flow.async_configure
    fid = (await user_flow(hass))["flow_id"]
    await submit(fid, ADDRESS)
    await submit(fid, CONFIRM)
    result = await submit(fid, {CONF_API_KEY: "bad"})
    assert result["step_id"] == "token"
    assert result["errors"] == {"base": "invalid_auth"}
    download.assert_awaited_once()


@pytest.mark.parametrize(
    ("failure", "error"),
    [(InvalidCertificateError, "invalid_certificate"), (ConnectionError, "cannot_download")],
)
async def test_bootstrap_failure_never_requests_token(hass, download, status, failure, error):
    download.side_effect = failure
    fid = (await user_flow(hass))["flow_id"]
    result = await hass.config_entries.flow.async_configure(fid, ADDRESS)
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": error}
    status.assert_not_awaited()


async def test_duplicate_manual_setup(hass, ca, download, status):
    entry = existing_entry(hass, ca)
    submit = hass.config_entries.flow.async_configure
    fid = (await user_flow(hass))["flow_id"]
    await submit(fid, ADDRESS)
    await submit(fid, CONFIRM)
    result = await submit(fid, {CONF_API_KEY: "other-token"})
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_API_KEY] == "saved-token"


def discovery():
    return ZeroconfServiceInfo(
        ip_address="192.0.2.20",
        ip_addresses=["192.0.2.20"],
        port=443,
        hostname=f"{DEVICE}.local.",
        type="_https._tcp.local.",
        name="Kitchen HydroColumn._https._tcp.local.",
        properties={"id": DEVICE},
    )


async def test_duplicate_discovery_preserves_trust_and_address(hass, ca, download):
    entry = existing_entry(hass, ca)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=discovery()
    )
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_BASE_URL] == "https://controller.test"
    assert entry.data[CONF_CA_CERT] == ca.pem
    download.assert_not_awaited()


async def test_filtered_zeroconf_discovery(hass, download, status):
    flow = hass.config_entries.flow
    result = await flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=discovery()
    )
    assert result["step_id"] == "zeroconf_confirm"
    fid = result["flow_id"]
    await flow.async_configure(fid, {})
    await flow.async_configure(fid, CONFIRM)
    result = await flow.async_configure(fid, {CONF_API_KEY: "permanent-token"})
    await hass.async_block_till_done()
    assert result["data"][CONF_BASE_URL] == f"https://{DEVICE}.local"
    assert result["result"].unique_id == DEVICE


async def test_upgrade_existing_http_entry(hass, ca, download, status_payload):
    """Exercise HA's actual reauth trigger and keep the same entry and token."""
    entry = existing_entry(hass)
    flow = hass.config_entries.flow
    with patch(
        "custom_components.hydrocolumn.api.HydroColumnApiClient.async_get_status",
        return_value=status_payload,
    ) as status:
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        [progress] = flow.async_progress_by_handler(DOMAIN)
        assert progress["step_id"] == "upgrade"
        fid = progress["flow_id"]
        result = await flow.async_configure(fid, {})
        assert result["step_id"] == "confirm_ca"
        status.assert_not_awaited()
        assert CONF_CA_CERT not in entry.data
        with patch("custom_components.hydrocolumn.async_setup_entry", return_value=True):
            result = await flow.async_configure(fid, CONFIRM)
            await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_BASE_URL] == "https://controller.test"
    assert entry.data[CONF_API_KEY] == "saved-token"
    assert entry.data[CONF_CA_CERT] == ca.pem
    assert entry.unique_id == DEVICE


async def test_reauth_replaces_only_token(hass, ca, download, status):
    entry = existing_entry(hass, ca)
    flow = hass.config_entries.flow
    result = await flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_REAUTH, "entry_id": entry.entry_id},
        data=dict(entry.data),
    )
    assert result["step_id"] == "token"
    result = await flow.async_configure(result["flow_id"], {CONF_API_KEY: "replacement-token"})
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "replacement-token"
    assert entry.data[CONF_CA_CERT] == ca.pem
    download.assert_not_awaited()


async def reconfigure(hass, entry):
    return await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        data=ADDRESS,
    )


async def test_reconfigure_address_and_token(hass, ca, download, status):
    entry = existing_entry(hass, ca)
    result = await reconfigure(hass, entry)
    assert result["step_id"] == "token"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "new-token"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_BASE_URL] == "https://192.0.2.42"
    assert entry.data[CONF_API_KEY] == "new-token"


async def test_changed_ca_requires_confirmation_and_verified_status(hass, ca, download, status):
    entry = existing_entry(hass, ca)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_CA_CERT: "previous"})
    result = await reconfigure(hass, entry)
    assert result["step_id"] == "confirm_ca"
    fid = result["flow_id"]
    await hass.config_entries.flow.async_configure(fid, CONFIRM)
    status.side_effect = HydroColumnCertificateError
    result = await hass.config_entries.flow.async_configure(fid, {})
    assert result["reason"] == "certificate_mismatch"
    assert entry.data[CONF_CA_CERT] == "previous"
    assert entry.data[CONF_BASE_URL] == "https://controller.test"


async def test_wrong_device_cannot_replace_entry(hass, ca, download, status):
    entry = existing_entry(hass, ca)
    status.return_value = {"device_id": "hydrocolumn-abcdef"}
    result = await reconfigure(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["reason"] == "wrong_device"
    assert entry.data[CONF_BASE_URL] == "https://controller.test"
