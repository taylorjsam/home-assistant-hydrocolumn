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


def test_normalize_base_url() -> None:
    assert normalize_base_url("hydrocolumn-f61b44.local/") == ("http://hydrocolumn-f61b44.local")
    assert normalize_base_url("https://example.test:8443") == "https://example.test:8443"
    with pytest.raises(ValueError):
        normalize_base_url("http://user:pass@example.test")
    with pytest.raises(ValueError):
        normalize_base_url("http://example.test/controller")


def test_required_firmware_contract(status_payload) -> None:
    validate_status_payload(status_payload)
    status_payload.pop("battery_backup_mode")
    with pytest.raises(HydroColumnUnsupportedFirmwareError):
        validate_status_payload(status_payload)


@pytest.mark.asyncio
async def test_api_key_and_partial_switch_body(status_payload) -> None:
    session = FakeSession([(200, {"ok": True})])
    client = HydroColumnApiClient(session, "http://controller.test", "secret-token")
    await client.async_set_boolean("battery_backup_mode", True)
    call = session.calls[0]
    assert call["headers"][API_KEY_HEADER] == "secret-token"
    assert call["json"] == {"battery_backup_mode": True}
    assert call["allow_redirects"] is False
    assert "mqtt" not in call["url"]


@pytest.mark.asyncio
async def test_requests_are_serialized(status_payload) -> None:
    session = FakeSession([(200, status_payload), (200, status_payload)])
    client = HydroColumnApiClient(session, "http://controller.test", "secret-token")
    await asyncio.gather(client.async_get_status(), client.async_get_status())
    assert session.max_active == 1


@pytest.mark.asyncio
async def test_authentication_failure() -> None:
    session = FakeSession([(401, {"ok": False, "error": "auth_required"})])
    client = HydroColumnApiClient(session, "http://controller.test", "bad-token")
    with pytest.raises(HydroColumnAuthError):
        await client.async_get_status()


@pytest.mark.asyncio
async def test_controller_conflict_is_preserved() -> None:
    """Controller safety rejections retain their status and user-facing message."""

    session = FakeSession([(409, {"ok": False, "error": "circulation safety lock"})])
    client = HydroColumnApiClient(session, "http://controller.test", "token")
    with pytest.raises(HydroColumnRequestError) as raised:
        await client.async_set_boolean("nutrient_dosing_enabled", True)
    assert raised.value.status == 409
    assert raised.value.message == "circulation safety lock"


@pytest.mark.asyncio
async def test_transport_failure_does_not_expose_network_identifier() -> None:
    """Transport details and their exception chain never reach HA logs."""

    client = HydroColumnApiClient(
        FailingSession(), "http://controller.test", "secret-token"
    )

    with pytest.raises(HydroColumnConnectionError) as raised:
        await client.async_get_sensors()

    assert str(raised.value) == "Error communicating with HydroColumn"
    assert "192.0.2.42" not in str(raised.value)
    assert raised.value.__cause__ is None
