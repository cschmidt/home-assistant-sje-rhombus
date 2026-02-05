"""Select platform for SJE Rhombus integration."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from sje_rhombus import PumpHOA

from .const import DOMAIN, MANUFACTURER
from .coordinator import SJERhombusCoordinator

HOA_OPTIONS = ["off", "hand", "auto"]
HOA_MAP = {
    "off": PumpHOA.OFF,
    "hand": PumpHOA.HAND,
    "auto": PumpHOA.AUTO,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up SJE Rhombus select entities."""
    coordinator: SJERhombusCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SelectEntity] = [
        SJERhombusHOASelect(coordinator, entry, 1),
        SJERhombusHOASelect(coordinator, entry, 2),
    ]

    async_add_entities(entities)


class SJERhombusHOASelect(CoordinatorEntity[SJERhombusCoordinator], SelectEntity):
    """Select entity for pump HOA control."""

    _attr_has_entity_name = True
    _attr_options = HOA_OPTIONS
    _attr_icon = "mdi:pump"

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
        pump: int,
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._pump = pump
        self._attr_unique_id = f"{entry.data['address']}_pump{pump}_hoa"
        self._attr_name = f"Pump {pump} HOA"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info."""
        info = self.coordinator.device_info
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.data["address"])},
            name=self._entry.data.get("name", "SJE Rhombus"),
            manufacturer=MANUFACTURER,
            model="EZ Series In-Site CL",
            sw_version=info.get("firmware_version"),
            serial_number=info.get("serial_number_hex"),
        )

    @property
    def current_option(self) -> str | None:
        """Return the current HOA state."""
        hoa_state = self.coordinator.data.get("hoa_state", {})
        state = hoa_state.get(f"pump{self._pump}")
        if state is not None:
            return state.name.lower()
        return None

    async def async_select_option(self, option: str) -> None:
        """Change the HOA state."""
        if option not in HOA_MAP:
            return

        await self.coordinator.async_set_hoa(self._pump, HOA_MAP[option])
