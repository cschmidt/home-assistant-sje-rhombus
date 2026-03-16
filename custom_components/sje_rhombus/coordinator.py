"""Data update coordinator for SJE Rhombus."""

from datetime import timedelta
import logging
import time

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .lib import SJERhombus, PumpHOA

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_DELAY = 2.0  # seconds


class SJERhombusCoordinator(DataUpdateCoordinator):
    """Coordinator to manage data updates from SJE Rhombus device."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        pin: str,
        scan_interval: int,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.address = address
        self.pin = pin
        self._device_info: dict = {}

    async def _async_update_data(self) -> dict:
        """Fetch data from the device."""
        try:
            data = await self.hass.async_add_executor_job(self._fetch_data)
            return data
        except Exception as err:
            raise UpdateFailed(f"Error communicating with device: {err}") from err

    def _fetch_data(self) -> dict:
        """Fetch data from device (runs in executor thread)."""
        last_err = None

        for attempt in range(1, MAX_RETRIES + 1):
            device = SJERhombus(self.address, self.pin)
            try:
                if not device.connect():
                    _LOGGER.warning(
                        "Connection attempt %d/%d failed", attempt, MAX_RETRIES
                    )
                    last_err = Exception("Failed to connect to device")
                    continue

                data = device.read_all()

                if not self._device_info and "device_info" in data:
                    self._device_info = data["device_info"]

                return data

            except Exception as err:
                _LOGGER.warning(
                    "Read attempt %d/%d failed: %s", attempt, MAX_RETRIES, err
                )
                last_err = err
            finally:
                try:
                    device.close()
                except Exception:
                    pass

            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)

        raise last_err or Exception("Failed after all retries")

    @property
    def device_info(self) -> dict:
        """Return cached device info."""
        return self._device_info

    async def async_set_hoa(self, pump: int, state: PumpHOA) -> bool:
        """Set HOA state for a pump."""
        try:
            result = await self.hass.async_add_executor_job(
                self._set_hoa, pump, state
            )
            if result:
                await self.async_request_refresh()
            return result
        except Exception as err:
            _LOGGER.error("Failed to set HOA state: %s", err)
            return False

    def _set_hoa(self, pump: int, state: PumpHOA) -> bool:
        """Set HOA state (runs in executor thread)."""
        device = SJERhombus(self.address, self.pin)

        if not device.connect():
            return False

        try:
            return device.write_hoa(pump, state)
        finally:
            device.close()
