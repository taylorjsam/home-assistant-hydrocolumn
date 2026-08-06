"""Authenticated local HTTP client for HydroColumn controllers."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from aiohttp import ClientError, ClientSession

from .const import (
    API_KEY_HEADER,
    MINIMUM_FIRMWARE,
    REQUEST_TIMEOUT_SECONDS,
    REQUIRED_STATUS_FIELDS,
    SWITCH_FIELDS,
)


class HydroColumnApiError(Exception):
    """Base exception for controller communication failures."""


class HydroColumnAuthError(HydroColumnApiError):
    """Raised when the controller rejects the API token."""


class HydroColumnConnectionError(HydroColumnApiError):
    """Raised when the controller cannot be reached or returns invalid data."""


class HydroColumnRequestError(HydroColumnApiError):
    """Raised when the controller rejects an otherwise authenticated request."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class HydroColumnUnsupportedFirmwareError(HydroColumnApiError):
    """Raised when required API fields are not available."""


def normalize_base_url(raw_url: str) -> str:
    """Normalize and validate a controller root URL."""

    value = raw_url.strip()
    if not value:
        raise ValueError("Controller URL is required")
    if "://" not in value:
        value = f"http://{value}"
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Controller URL must use http or https")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Controller URL must not contain credentials, a query, or a fragment")
    if parsed.path not in {"", "/"}:
        raise ValueError("Controller URL must point to the controller root")
    return urlunsplit((parsed.scheme, parsed.netloc, "", "", "")).rstrip("/")


def validate_status_payload(status: Mapping[str, Any]) -> None:
    """Ensure the connected firmware exposes the required integration contract."""

    missing = sorted(field for field in REQUIRED_STATUS_FIELDS if field not in status)
    if missing:
        raise HydroColumnUnsupportedFirmwareError(
            f"HydroColumn firmware {MINIMUM_FIRMWARE} or newer is required"
        )
    if not isinstance(status.get("device_id"), str) or not status["device_id"]:
        raise HydroColumnUnsupportedFirmwareError("Controller did not provide a device ID")


class HydroColumnApiClient:
    """Small serialized client for the HydroColumn operational API."""

    def __init__(self, session: ClientSession, base_url: str, api_key: str) -> None:
        self._session = session
        self._base_url = normalize_base_url(base_url)
        self._api_key = api_key.strip()
        self._request_lock = asyncio.Lock()

    @property
    def base_url(self) -> str:
        """Return the normalized controller URL."""

        return self._base_url

    async def async_get_status(self) -> dict[str, Any]:
        """Fetch controller state and validate required firmware fields."""

        status = await self._async_request_json("GET", "/api/status")
        validate_status_payload(status)
        return status

    async def async_get_sensors(self) -> dict[str, Any]:
        """Fetch the current live sensor snapshot."""

        return await self._async_request_json("GET", "/api/sensors")

    async def async_get_config(self) -> dict[str, Any]:
        """Fetch slow-changing non-secret configuration."""

        return await self._async_request_json("GET", "/api/config")

    async def async_get_usage(self) -> dict[str, Any]:
        """Fetch the read-only 24-hour usage rollup."""

        return await self._async_request_json("GET", "/api/usage?range=24h")

    async def async_set_boolean(self, field: str, enabled: bool) -> dict[str, Any]:
        """Set one of the three supported operational booleans."""

        if field not in SWITCH_FIELDS:
            raise ValueError(f"Unsupported HydroColumn switch field: {field}")
        return await self._async_request_json("POST", "/api/config", json={field: enabled})

    async def _async_request_json(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send one request while ensuring the ESP32 sees no overlap."""

        headers = {API_KEY_HEADER: self._api_key, "Accept": "application/json"}
        if json is not None:
            headers["Content-Type"] = "application/json"
        url = f"{self._base_url}{path}"
        try:
            async with self._request_lock, asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                async with self._session.request(
                    method,
                    url,
                    headers=headers,
                    json=json,
                    allow_redirects=False,
                ) as response:
                    try:
                        payload = await response.json(content_type=None)
                    except (ValueError, TypeError) as err:
                        raise HydroColumnConnectionError(
                            f"Controller returned non-JSON data for {path}"
                        ) from err
                    if response.status in {401, 403}:
                        raise HydroColumnAuthError("HydroColumn API key was rejected")
                    if response.status < 200 or response.status >= 300:
                        message = "Controller rejected the request"
                        if isinstance(payload, dict):
                            message = str(payload.get("error") or payload.get("message") or message)
                        raise HydroColumnRequestError(response.status, message)
        except HydroColumnApiError:
            raise
        except (TimeoutError, ClientError, OSError) as err:
            raise HydroColumnConnectionError(
                f"Error communicating with HydroColumn: {err}"
            ) from err
        if not isinstance(payload, dict):
            raise HydroColumnConnectionError("Controller response was not a JSON object")
        return payload
