"""Sensor platform for SJE Rhombus integration."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import SJERhombusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up SJE Rhombus sensors."""
    coordinator: SJERhombusCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SensorEntity] = []

    # Tank level sensor
    entities.append(SJERhombusTankLevelSensor(coordinator, entry))

    # Pump 1 sensors
    entities.append(SJERhombusPumpStatusSensor(coordinator, entry, 1))
    entities.append(SJERhombusPumpHOASensor(coordinator, entry, 1))
    entities.append(SJERhombusPumpRunTimeSensor(coordinator, entry, 1))
    entities.append(SJERhombusPumpCyclesSensor(coordinator, entry, 1))

    # Pump 2 sensors (for duplex systems)
    entities.append(SJERhombusPumpStatusSensor(coordinator, entry, 2))
    entities.append(SJERhombusPumpHOASensor(coordinator, entry, 2))
    entities.append(SJERhombusPumpRunTimeSensor(coordinator, entry, 2))
    entities.append(SJERhombusPumpCyclesSensor(coordinator, entry, 2))

    # Diagnostic sensors (disabled by default)
    entities.append(SJERhombusSetpointSensor(coordinator, entry, "stop_level", "Stop Level"))
    entities.append(SJERhombusSetpointSensor(coordinator, entry, "start_level", "Start Level"))
    entities.append(SJERhombusSetpointSensor(coordinator, entry, "override_level", "Override Level"))
    entities.append(SJERhombusSetpointSensor(coordinator, entry, "alarm_level", "Alarm Level"))

    async_add_entities(entities)


class SJERhombusBaseSensor(CoordinatorEntity[SJERhombusCoordinator], SensorEntity):
    """Base class for SJE Rhombus sensors."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._entry = entry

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


class SJERhombusTankLevelSensor(SJERhombusBaseSensor):
    """Sensor for tank water level."""

    _attr_native_unit_of_measurement = UnitOfLength.INCHES
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_name = "Tank Level"

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.data['address']}_tank_level"

    @property
    def native_value(self) -> float | None:
        """Return the current tank level."""
        return self.coordinator.data.get("current_level")


class SJERhombusPumpStatusSensor(SJERhombusBaseSensor):
    """Sensor for pump running status."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["idle", "running"]

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
        pump: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._pump = pump
        self._attr_unique_id = f"{entry.data['address']}_pump{pump}_status"
        self._attr_name = f"Pump {pump} Status"

    @property
    def native_value(self) -> str | None:
        """Return the pump status."""
        pump_status = self.coordinator.data.get("pump_status", {})
        status = pump_status.get(f"pump{self._pump}")
        if status is not None:
            return status.name.lower()
        return None


class SJERhombusPumpHOASensor(SJERhombusBaseSensor):
    """Sensor for pump HOA state (read-only view)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["off", "hand", "auto"]

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
        pump: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._pump = pump
        self._attr_unique_id = f"{entry.data['address']}_pump{pump}_hoa_sensor"
        self._attr_name = f"Pump {pump} HOA State"

    @property
    def native_value(self) -> str | None:
        """Return the HOA state."""
        hoa_state = self.coordinator.data.get("hoa_state", {})
        state = hoa_state.get(f"pump{self._pump}")
        if state is not None:
            return state.name.lower()
        return None


class SJERhombusPumpRunTimeSensor(SJERhombusBaseSensor):
    """Sensor for pump total run time."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "h"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:timer"

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
        pump: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._pump = pump
        self._attr_unique_id = f"{entry.data['address']}_pump{pump}_run_time"
        self._attr_name = f"Pump {pump} Run Time"

    @property
    def native_value(self) -> float | None:
        """Return the run time in hours."""
        pump_stats = self.coordinator.data.get("pump_stats", {})
        minutes = pump_stats.get(f"pump{self._pump}_run_minutes")
        if minutes is not None:
            return round(minutes / 60.0, 1)
        return None


class SJERhombusPumpCyclesSensor(SJERhombusBaseSensor):
    """Sensor for pump cycle count."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_icon = "mdi:counter"

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
        pump: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._pump = pump
        self._attr_unique_id = f"{entry.data['address']}_pump{pump}_cycles"
        self._attr_name = f"Pump {pump} Cycles"

    @property
    def native_value(self) -> int | None:
        """Return the cycle count."""
        pump_stats = self.coordinator.data.get("pump_stats", {})
        return pump_stats.get(f"pump{self._pump}_cycles")


class SJERhombusSetpointSensor(SJERhombusBaseSensor):
    """Sensor for level setpoints (diagnostic)."""

    _attr_native_unit_of_measurement = UnitOfLength.INCHES
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_entity_registry_enabled_default = False  # Disabled by default

    def __init__(
        self,
        coordinator: SJERhombusCoordinator,
        entry: ConfigEntry,
        setpoint_key: str,
        name: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry)
        self._setpoint_key = setpoint_key
        self._attr_unique_id = f"{entry.data['address']}_{setpoint_key}"
        self._attr_name = name

    @property
    def native_value(self) -> float | None:
        """Return the setpoint value."""
        setpoints = self.coordinator.data.get("level_setpoints", {})
        return setpoints.get(self._setpoint_key)
