"""Config flow for SJE Rhombus integration."""

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.data_entry_flow import FlowResult

from sje_rhombus import discover_devices, SJERhombus

from .const import CONF_ADDRESS, CONF_PIN, DOMAIN


class SJERhombusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for SJE Rhombus."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._discovered_devices: list[dict] = []
        self._selected_device: dict | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step - scan for devices."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # User selected a device, proceed to PIN entry
            address = user_input[CONF_ADDRESS]
            self._selected_device = next(
                (d for d in self._discovered_devices if d["address"] == address),
                None,
            )
            if self._selected_device:
                return await self.async_step_pin()
            errors["base"] = "device_not_found"

        # Scan for devices
        self._discovered_devices = await self.hass.async_add_executor_job(
            discover_devices, 10.0
        )

        if not self._discovered_devices:
            return self.async_abort(reason="no_devices_found")

        # Build selection schema
        device_options = {
            d["address"]: f"{d['name']} ({d['address'][:8]}...)"
            for d in self._discovered_devices
        }

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): vol.In(device_options),
                }
            ),
            errors=errors,
            description_placeholders={
                "device_count": str(len(self._discovered_devices))
            },
        )

    async def async_step_pin(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle PIN entry step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            pin = user_input[CONF_PIN]

            # Test connection with PIN
            valid = await self.hass.async_add_executor_job(
                self._test_connection, self._selected_device["address"], pin
            )

            if valid:
                # Set unique ID based on device address
                await self.async_set_unique_id(self._selected_device["address"])
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=self._selected_device["name"],
                    data={
                        CONF_ADDRESS: self._selected_device["address"],
                        CONF_PIN: pin,
                        CONF_NAME: self._selected_device["name"],
                    },
                )
            errors["base"] = "invalid_pin"

        return self.async_show_form(
            step_id="pin",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PIN): str,
                }
            ),
            errors=errors,
            description_placeholders={
                "device_name": self._selected_device["name"] if self._selected_device else "Unknown"
            },
        )

    def _test_connection(self, address: str, pin: str) -> bool:
        """Test connection to device with given PIN."""
        device = SJERhombus(address, pin)
        try:
            if device.connect():
                # Try to read something to verify
                device.read_device_info()
                return True
            return False
        except Exception:
            return False
        finally:
            device.close()
