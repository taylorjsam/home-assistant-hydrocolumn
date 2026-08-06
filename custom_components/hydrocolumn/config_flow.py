"""UI setup, discovery, reauthentication, and options for HydroColumn."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from yarl import URL

from .api import (
    HydroColumnApiClient,
    HydroColumnAuthError,
    HydroColumnConnectionError,
    HydroColumnUnsupportedFirmwareError,
    normalize_base_url,
)
from .const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_DEVICE_ID,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DOMAIN,
    SCAN_INTERVAL_OPTIONS,
)

_LOGGER = logging.getLogger(__name__)

ADDRESS_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT))
KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _connection_schema(
    *,
    base_url: str = "http://hydrocolumn.local",
    api_key_required: bool = True,
) -> vol.Schema:
    """Return the setup/reconfigure form schema."""

    key_marker: vol.Marker
    if api_key_required:
        key_marker = vol.Required(CONF_API_KEY)
    else:
        key_marker = vol.Optional(CONF_API_KEY, default="")
    return vol.Schema(
        {
            vol.Required(CONF_BASE_URL, default=base_url): ADDRESS_SELECTOR,
            key_marker: KEY_SELECTOR,
        }
    )


async def _async_validate_connection(hass, base_url: str, api_key: str) -> dict[str, Any]:
    """Validate a token and return controller identity."""

    client = HydroColumnApiClient(async_get_clientsession(hass), base_url, api_key)
    return await client.async_get_status()


class HydroColumnConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle HydroColumn config entries."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered_url: str | None = None
        self._discovered_id: str | None = None
        self._reauth_entry: ConfigEntry | None = None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle manual setup."""

        return await self._async_connection_step("user", user_input)

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """Handle the controller's filtered HTTP mDNS advertisement."""

        discovered_id = str(discovery_info.properties.get("id") or "").lower()
        if not discovered_id.startswith("hydrocolumn-"):
            return self.async_abort(reason="not_hydrocolumn")
        host = str(discovery_info.host)
        self._discovered_url = str(
            URL.build(scheme="http", host=host, port=discovery_info.port)
        ).rstrip("/")
        self._discovered_id = discovered_id
        await self.async_set_unique_id(discovered_id)
        self._abort_if_unique_id_configured(
            updates={CONF_BASE_URL: self._discovered_url, CONF_DEVICE_ID: discovered_id}
        )
        self.context["title_placeholders"] = {"name": discovered_id}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect the API token for a discovered controller."""

        return await self._async_connection_step(
            "zeroconf_confirm",
            user_input,
            suggested_url=self._discovered_url or "http://hydrocolumn.local",
            expected_device_id=self._discovered_id,
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Start API-token replacement after an authentication failure."""

        del entry_data
        self._reauth_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate and store a replacement API token."""

        if self._reauth_entry is None:
            return self.async_abort(reason="unknown")
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = str(user_input[CONF_API_KEY]).strip()
            try:
                status = await _async_validate_connection(
                    self.hass, self._reauth_entry.data[CONF_BASE_URL], api_key
                )
            except HydroColumnAuthError:
                errors["base"] = "invalid_auth"
            except HydroColumnUnsupportedFirmwareError:
                errors["base"] = "unsupported_firmware"
            except HydroColumnConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected HydroColumn reauthentication error")
                errors["base"] = "unknown"
            else:
                if status["device_id"] != self._reauth_entry.unique_id:
                    errors["base"] = "wrong_device"
                else:
                    return self.async_update_reload_and_abort(
                        self._reauth_entry,
                        data_updates={CONF_API_KEY: api_key},
                        reason="reauth_successful",
                    )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): KEY_SELECTOR}),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow a reserved IP/new URL and optional token replacement."""

        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                base_url = normalize_base_url(str(user_input[CONF_BASE_URL]))
            except ValueError:
                errors["base"] = "invalid_url"
            else:
                api_key = str(user_input.get(CONF_API_KEY) or "").strip()
                if not api_key:
                    api_key = entry.data[CONF_API_KEY]
                try:
                    status = await _async_validate_connection(self.hass, base_url, api_key)
                except HydroColumnAuthError:
                    errors["base"] = "invalid_auth"
                except HydroColumnUnsupportedFirmwareError:
                    errors["base"] = "unsupported_firmware"
                except HydroColumnConnectionError:
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected HydroColumn reconfiguration error")
                    errors["base"] = "unknown"
                else:
                    await self.async_set_unique_id(str(status["device_id"]))
                    self._abort_if_unique_id_mismatch(reason="wrong_device")
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONF_BASE_URL: base_url,
                            CONF_API_KEY: api_key,
                            CONF_DEVICE_ID: str(status["device_id"]),
                        },
                        reason="reconfigure_successful",
                    )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_connection_schema(
                base_url=str(entry.data[CONF_BASE_URL]), api_key_required=False
            ),
            errors=errors,
        )

    async def _async_connection_step(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        *,
        suggested_url: str = "http://hydrocolumn.local",
        expected_device_id: str | None = None,
    ) -> ConfigFlowResult:
        """Validate initial or discovered connection details."""

        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                base_url = normalize_base_url(str(user_input[CONF_BASE_URL]))
            except ValueError:
                errors["base"] = "invalid_url"
            else:
                api_key = str(user_input[CONF_API_KEY]).strip()
                try:
                    status = await _async_validate_connection(self.hass, base_url, api_key)
                except HydroColumnAuthError:
                    errors["base"] = "invalid_auth"
                except HydroColumnUnsupportedFirmwareError:
                    errors["base"] = "unsupported_firmware"
                except HydroColumnConnectionError:
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected HydroColumn setup error")
                    errors["base"] = "unknown"
                else:
                    device_id = str(status["device_id"])
                    if expected_device_id is not None and device_id.lower() != expected_device_id:
                        errors["base"] = "wrong_device"
                    else:
                        await self.async_set_unique_id(device_id)
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(
                            title=str(status.get("device_name") or "HydroColumn"),
                            data={
                                CONF_BASE_URL: base_url,
                                CONF_API_KEY: api_key,
                                CONF_DEVICE_ID: device_id,
                            },
                        )
        return self.async_show_form(
            step_id=step_id,
            data_schema=_connection_schema(base_url=suggested_url),
            errors=errors,
            description_placeholders={"minimum_firmware": "v0.1.253-b"},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> config_entries.OptionsFlow:
        """Return the safe polling-interval options flow."""

        return HydroColumnOptionsFlow()


class HydroColumnOptionsFlow(OptionsFlowWithReload):
    """Configure the live polling interval."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage HydroColumn options."""

        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = int(
            self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS)
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=str(current)): SelectSelector(
                    SelectSelectorConfig(
                        options=[str(value) for value in SCAN_INTERVAL_OPTIONS],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
