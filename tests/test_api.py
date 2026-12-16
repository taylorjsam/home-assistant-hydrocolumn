"""Tests for the serialized HydroColumn API client."""

from __future__ import annotations

import asyncio

import pytest

from custom_components.hydrocolumn.api import (
    HydroColumnApiClient,
    HydroColumnAuthError,
    HydroColumnConnectionError,
    HydroColumnRequestError,
    HydroColumnUnsupportedFirmwareError,
    normalize_base_url,
    validate_status_payload,
)
from custom_components.hydrocolumn.const import API_KEY_HEADER


class FakeResponse:
    """Minimal aiohttp response context manager."""

    def __init__(self, session, status: int, payload: dict) -> None:
        self._session = session
        self.status = status
        self._payload = payload

    async def __aenter__(self):
        self._session.active += 1
        self._session.max_active = max(self._session.max_active, self._session.active)
        await asyncio.sleep(0.01)
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self._session.active -= 1

    async def json(self, **kwargs):
        del kwargs
        return self._payload


class FakeSession:
    """Record requests and expose concurrent request count."""

    def __init__(self, responses: list[tuple[int, dict]]) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []
        self.active = 0
        self.max_active = 0

    def request(self, method, url, **kwargs):
        self.calls.append({"method": method, "url": url, **kwargs})
        status, payload = self.responses.pop(0)
        return FakeResponse(self, status, payload)


class FailingSession:
    """Raise a transport error containing a live-network-style identifier."""

    def request(self, method, url, **kwargs):
        del method, url, kwargs
        raise OSError("Cannot connect to host 192.0.2.42:80")


def make_client(session, ca):
    return HydroColumnApiClient(
        session,
        "https://controller.test",
        "secret-token",
        context=ca.client_context(),
        hostname=ca.hostname,
        lock=asyncio.Lock(),
    )


def test_normalize_base_url() -> None:
    assert normalize_base_url("hydrocolumn-f61b44.local/") == "https://hydrocolumn-f61b44.local"
    assert normalize_base_url("https://example.test:8443") == "https://example.test:8443"
    with pytest.raises(ValueError):
        normalize_base_url("https://user:pass@example.test")
    with pytest.raises(ValueError):
        normalize_base_url("https://example.test/controller")
    with pytest.raises(ValueError):
        normalize_base_url("http://example.test")


def test_required_firmware_contract(status_payload) -> None:
    validate_status_payload(status_payload)
    status_payload.pop("battery_backup_mode")
    with pytest.raises(HydroColumnUnsupportedFirmwareError):
        validate_status_payload(status_payload)


@pytest.mark.asyncio
async def test_api_key_and_partial_switch_body(ca) -> None:
    session = FakeSession([(200, {"ok": True})])
    client = make_client(session, ca)
    await client.async_set_boolean("battery_backup_mode", True)
    call = session.calls[0]
    assert call["headers"][API_KEY_HEADER] == "secret-token"
    assert call["url"] == "https://controller.test/api/config"
    assert call["ssl"].check_hostname
    assert call["server_hostname"] == ca.hostname
    assert call["json"] == {"battery_backup_mode": True}
    assert call["allow_redirects"] is False
    assert "mqtt" not in call["url"]


@pytest.mark.asyncio
async def test_requests_are_serialized(status_payload, ca) -> None:
    session = FakeSession([(200, status_payload), (200, status_payload)])
    client = make_client(session, ca)
    await asyncio.gather(client.async_get_status(), client.async_get_status())
    assert session.max_active == 1


@pytest.mark.asyncio
async def test_authentication_failure(ca) -> None:
    session = FakeSession([(401, {"ok": False, "error": "auth_required"})])
    client = make_client(session, ca)
    with pytest.raises(HydroColumnAuthError):
        await client.async_get_status()


@pytest.mark.asyncio
async def test_controller_conflict_is_preserved(ca) -> None:
    """Controller safety rejections retain their status and user-facing message."""

    session = FakeSession([(409, {"ok": False, "error": "circulation safety lock"})])
    client = make_client(session, ca)
    with pytest.raises(HydroColumnRequestError) as raised:
        await client.async_set_boolean("nutrient_dosing_enabled", True)
    assert raised.value.status == 409
    assert raised.value.message == "circulation safety lock"


@pytest.mark.asyncio
async def test_transport_failure_does_not_expose_network_identifier(ca) -> None:
    """Transport details and their exception chain never reach HA logs."""

    client = make_client(FailingSession(), ca)

    with pytest.raises(HydroColumnConnectionError) as raised:
        await client.async_get_sensors()

    assert str(raised.value) == "Error communicating with HydroColumn"
    assert "192.0.2.42" not in str(raised.value)
    assert raised.value.__cause__ is None
