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
from .models import HydroColumnConfigEntry, HydroColumnSnapshot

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
            name=f"{DOMAIN}_{entry.unique_id or entry.entry_id}",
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
        except HydroColumnApiError as err:
            raise UpdateFailed(str(err)) from err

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
            except HydroColumnApiError as err:
                config_stale = True
                _LOGGER.debug("Retaining cached HydroColumn config: %s", err)
            finally:
                self._next_config_refresh = now + CONFIG_REFRESH_INTERVAL.total_seconds()

        if now >= self._next_usage_refresh:
            try:
                usage = await self.client.async_get_usage()
                usage_stale = False
            except HydroColumnAuthError as err:
                raise ConfigEntryAuthFailed("HydroColumn API key was rejected") from err
            except HydroColumnApiError as err:
                usage_stale = True
                _LOGGER.debug("Retaining cached HydroColumn usage: %s", err)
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
            await self.async_refresh()
