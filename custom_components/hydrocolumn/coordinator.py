"""Coordinated, low-load polling for HydroColumn."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from time import monotonic

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    HydroColumnApiClient,
    HydroColumnApiError,
    HydroColumnAuthError,
    HydroColumnRequestError,
)
from .const import (
    CONF_SCAN_INTERVAL,
    CONFIG_REFRESH_INTERVAL,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DOMAIN,
    USAGE_REFRESH_INTERVAL,
)
from .models import HydroColumnConfigEntry, HydroColumnSnapshot, value_at

_LOGGER = logging.getLogger(__name__)


class HydroColumnCoordinator(DataUpdateCoordinator[HydroColumnSnapshot]):
    """Share one serialized controller snapshot across every entity."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: HydroColumnConfigEntry,
        client: HydroColumnApiClient,
    ) -> None:
        scan_seconds = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_seconds),
            always_update=False,
        )
        self.client = client
        self._next_config_refresh = 0.0
        self._next_usage_refresh = 0.0
        self._mutation_lock = asyncio.Lock()

    async def _async_update_data(self) -> HydroColumnSnapshot:
        """Fetch live data every cycle and slow data only when due."""

        try:
            sensors = await self.client.async_get_sensors()
            status = await self.client.async_get_status()
        except HydroColumnAuthError as err:
            raise ConfigEntryAuthFailed("HydroColumn API key was rejected") from err
        except HydroColumnRequestError as err:
            # HA logs UpdateFailed and its traceback. Never include the response body.
            raise UpdateFailed(f"Controller rejected live poll (HTTP {err.status})") from None
        except HydroColumnApiError as err:
            raise UpdateFailed(str(err)) from err

        # A restart can occur between the two serialized reads. Older firmware
        # does not supply boot IDs; compare only when both are available.
        sensor_boot = sensors.get("control_boot_id")
        status_boot = value_at(status, "control_health", "boot_id")
        if sensor_boot is not None and status_boot is not None and sensor_boot != status_boot:
            raise UpdateFailed("Controller restarted during the live poll")

        now = monotonic()
        previous = self.data
        config = dict(previous.config) if previous is not None else {}
        usage = dict(previous.usage) if previous is not None else {}
        config_stale = previous.config_stale if previous is not None else False
        usage_stale = previous.usage_stale if previous is not None else False

        if now >= self._next_config_refresh:
            try:
                config = await self.client.async_get_config()
                config_stale = False
            except HydroColumnAuthError as err:
                raise ConfigEntryAuthFailed("HydroColumn API key was rejected") from err
            except HydroColumnApiError:
                config_stale = True
                _LOGGER.debug("Retaining cached HydroColumn config")
            finally:
                self._next_config_refresh = now + CONFIG_REFRESH_INTERVAL.total_seconds()

        if now >= self._next_usage_refresh:
            try:
                usage = await self.client.async_get_usage()
                usage_stale = False
            except HydroColumnAuthError as err:
                raise ConfigEntryAuthFailed("HydroColumn API key was rejected") from err
            except HydroColumnApiError:
                usage_stale = True
                _LOGGER.debug("Retaining cached HydroColumn usage")
            finally:
                self._next_usage_refresh = now + USAGE_REFRESH_INTERVAL.total_seconds()

        return HydroColumnSnapshot(
            sensors=sensors,
            status=status,
            config=config,
            usage=usage,
            config_stale=config_stale,
            usage_stale=usage_stale,
        )

    async def async_set_boolean(self, field: str, enabled: bool) -> None:
        """Serialize one control write and immediately verify controller state."""

        async with self._mutation_lock:
            try:
                await self.client.async_set_boolean(field, enabled)
            except HydroColumnAuthError as err:
                raise ConfigEntryAuthFailed("HydroColumn API key was rejected") from err
            except HydroColumnRequestError as err:
                raise HomeAssistantError(err.message) from err
            except HydroColumnApiError as err:
                raise HomeAssistantError(str(err)) from err
            previous = self.data
            await self.async_refresh()
            # HA retains the previous snapshot on failure and may skip refresh
            # during shutdown. Neither is evidence that the write took effect.
            if (
                not self.last_update_success
                or self.data is previous
                or self.data.status.get(field) is not enabled
            ):
                raise HomeAssistantError(
                    "Could not confirm the switch change. Check the controller before retrying."
                )
