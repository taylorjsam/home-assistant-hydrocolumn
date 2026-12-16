"""UI setup, discovery, reauthentication, and options for HydroColumn."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from aiohttp import DummyCookieJar
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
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
    HydroColumnApiError,
    HydroColumnAuthError,
    HydroColumnCertificateError,
    HydroColumnUnsupportedFirmwareError,
    normalize_base_url,
    request_lock,
)
from .const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_CA_CERT,
    CONF_DEVICE_ID,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DOMAIN,
    MINIMUM_FIRMWARE,
    SCAN_INTERVAL_OPTIONS,
)
from .tls import ControllerCA, InvalidCertificateError, async_download_ca, parse_ca

CONF_TRUST = "trust_certificate"
ADDRESS_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT))
KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _upgrade_url(url: str) -> str:
    """Preserve an existing address, moving the standard HTTP port to 443."""

    address = URL(url)
    if address.scheme == "http":
        if address.port == 80:
            address = address.with_port(None)
        address = address.with_scheme("https")
    return str(address)


class HydroColumnConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Enroll a controller CA before sending any credentials."""

    VERSION = 1

    _entry: ConfigEntry | None = None
    _expected_id: str | None = None
    _base_url = ""
    _ca: ControllerCA
    _confirmed = False

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Collect a controller address before requesting a token."""

        return await self._async_address("user", user_input)

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """Suggest the HTTPS hostname without changing an existing entry."""

        device_id = str(discovery_info.properties.get("id") or "").lower()
        if discovery_info.type != "_https._tcp.local." or not re.fullmatch(
            r"hydrocolumn-[0-9a-f]{6}", device_id
        ):
            return self.async_abort(reason="not_hydrocolumn")
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured()
        self._expected_id = device_id
        self._base_url = str(
            URL.build(scheme="https", host=f"{device_id}.local", port=discovery_info.port)
        )
        self.context["title_placeholders"] = {"name": device_id}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the operator confirm or edit the discovered address."""

        return await self._async_address("zeroconf_confirm", user_input)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Upgrade pre-HTTPS entries or replace a token under existing trust."""

        self._entry = self._get_reauth_entry()
        self._expected_id = self._entry.unique_id
        self._base_url = _upgrade_url(entry_data[CONF_BASE_URL])
        if pem := entry_data.get(CONF_CA_CERT):
            try:
                self._ca = parse_ca(pem.encode())
            except InvalidCertificateError:
                pass
            else:
                if self._ca.device_id == self._expected_id:
                    self._confirmed = True
                    return await self.async_step_token()
        return await self.async_step_upgrade()

    async def async_step_upgrade(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the upgraded address before downloading the public certificate."""

        return await self._async_address("upgrade", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Verify the address and explicitly approve any replacement root."""

        self._entry = self._get_reconfigure_entry()
        self._expected_id = self._entry.unique_id
        self._base_url = _upgrade_url(self._entry.data[CONF_BASE_URL])
        return await self._async_address("reconfigure", user_input)

    async def _async_address(
        self, step: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        """Fetch the public CA without a token and check any known device ID."""

        errors = {}
        if user_input is not None:
            self._confirmed = False
            try:
                self._base_url = normalize_base_url(user_input[CONF_BASE_URL])
                ca = await self._async_fetch_ca()
            except InvalidCertificateError:
                errors["base"] = "invalid_certificate"
            except ValueError:
                errors["base"] = "invalid_url"
            except ConnectionError:
                errors["base"] = "cannot_download"
            else:
                if self._expected_id and ca.device_id != self._expected_id:
                    return self.async_abort(reason="wrong_device")
                self._ca = ca
                if self._entry and self._entry.data.get(CONF_CA_CERT) == ca.pem:
                    self._confirmed = True
                    return await self.async_step_token()
                return await self.async_step_confirm_ca()

        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_BASE_URL, default=self._base_url): ADDRESS_SELECTOR,
                }
            ),
            errors=errors,
            description_placeholders={"minimum_firmware": MINIMUM_FIRMWARE},
        )

    async def _async_fetch_ca(self) -> ControllerCA:
        """Isolate public certificate retrieval from HA cookies and API headers."""
        session = async_create_clientsession(
            self.hass, auto_cleanup=False, cookie_jar=DummyCookieJar()
        )
        try:
            async with request_lock(self.hass, self._expected_id or self._base_url):
                return await async_download_ca(session, self._base_url)
        finally:
            session.detach()

    async def async_step_confirm_ca(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm exactly the root held in memory, never a second download."""

        if user_input and user_input.get(CONF_TRUST) is True:
            self._confirmed = True
            if self._entry and self.source == config_entries.SOURCE_REAUTH:
                return await self._async_finish(self._entry.data[CONF_API_KEY])
            return await self.async_step_token()
        return self.async_show_form(
            step_id="confirm_ca",
            data_schema=vol.Schema({vol.Required(CONF_TRUST, default=False): bool}),
            description_placeholders={"fingerprint": self._ca.fingerprint},
            errors={"base": "unconfirmed"} if user_input is not None else {},
        )

    async def async_step_token(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Collect the first token, or optionally replace an existing one."""

        if user_input is not None:
            key = user_input.get(CONF_API_KEY, "").strip()
            if not key and self._entry:
                key = self._entry.data[CONF_API_KEY]
            if key:
                return await self._async_finish(key)
            return self._token_form("invalid_auth")
        return self._token_form()

    def _token_form(self, error: str | None = None) -> ConfigFlowResult:
        optional = self.source == config_entries.SOURCE_RECONFIGURE
        marker = vol.Optional(CONF_API_KEY, default="") if optional else vol.Required(CONF_API_KEY)
        return self.async_show_form(
            step_id="token",
            data_schema=vol.Schema({marker: KEY_SELECTOR}),
            errors={"base": error} if error else {},
        )

    async def _async_finish(self, key: str) -> ConfigFlowResult:
        """Persist the confirmed root only after verified status matches the CA."""

        if not self._confirmed:
            return self.async_abort(reason="unknown")
        try:
            client = await HydroColumnApiClient.async_create(
                self.hass, self._base_url, key, self._ca
            )
            status = await client.async_get_status()
        except HydroColumnAuthError:
            return self._token_form("invalid_auth")
        except HydroColumnCertificateError:
            return self.async_abort(reason="certificate_mismatch")
        except HydroColumnUnsupportedFirmwareError:
            return self._token_form("unsupported_firmware")
        except HydroColumnApiError:
            return self._token_form("cannot_connect")

        device_id = status["device_id"]
        if device_id != self._ca.device_id:
            return self.async_abort(reason="wrong_device")
        data = {
            CONF_DEVICE_ID: device_id,
            CONF_BASE_URL: self._base_url,
            CONF_API_KEY: key,
            CONF_CA_CERT: self._ca.pem,
        }
        if self._entry:
            return self.async_update_reload_and_abort(self._entry, data_updates=data)
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=status.get("device_name") or "HydroColumn", data=data)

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
