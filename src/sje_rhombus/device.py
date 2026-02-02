"""High-level interface to SJE Rhombus septic controllers."""

import asyncio
import struct
from typing import Optional

from .ble import BLETransport, SyncBLETransport, scan_for_devices
from .enums import DosingMode, PumpConfig, PumpDirection, PumpHOA, PumpSequence, PumpStatus, Units
from .registers import REGISTERS


class SJERhombus:
    """High-level interface to SJE Rhombus septic controller via BLE."""

    def __init__(self, address: str, pin: str, debug: bool = False):
        """
        Initialize connection to SJE Rhombus device.

        Args:
            address: BLE device address (from scan_for_devices())
            pin: 6-digit PIN for authentication
            debug: Enable debug logging
        """
        self._transport = SyncBLETransport(address, pin, debug)
        self.debug = debug
        self._units = Units.INCHES
        self._connected = False

    def connect(self) -> bool:
        """Connect to the device and authenticate."""
        self._connected = self._transport.connect()
        return self._connected

    def close(self):
        """Close the connection."""
        self._transport.close()
        self._connected = False

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    @property
    def is_connected(self) -> bool:
        """Check if connected to device."""
        return self._connected

    def _read_u16(self, reg_name: str) -> Optional[int]:
        """Read a single 16-bit register."""
        reg = REGISTERS[reg_name]
        data = self._transport.read_holding_registers(reg.address, 1)
        if data and len(data) >= 2:
            return struct.unpack(">H", data[:2])[0]
        return None

    def _read_u32(self, reg_name: str) -> Optional[int]:
        """Read a 32-bit value from two registers."""
        reg = REGISTERS[reg_name]
        data = self._transport.read_holding_registers(reg.address, 2)
        if data and len(data) >= 4:
            return struct.unpack(">I", data[:4])[0]
        return None

    def _write_u16(self, reg_name: str, value: int) -> bool:
        """Write a single 16-bit register using function 0x10."""
        reg = REGISTERS[reg_name]
        return self._transport.write_multiple_registers(reg.address, [value])

    @property
    def units(self) -> Units:
        """Get the configured measurement units."""
        return self._units

    def read_device_info(self) -> dict:
        """Read device identification info."""
        info = {}

        val = self._read_u16("product_id")
        if val is not None:
            info["product_id"] = val

        val = self._read_u32("serial_number")
        if val is not None:
            info["serial_number"] = val
            info["serial_number_hex"] = f"{val:08X}"

        val = self._read_u16("revision")
        if val is not None:
            major = val >> 8
            minor = val & 0xFF
            info["firmware_version"] = f"{major}.{minor}"

        return info

    def read_current_level(self) -> Optional[float]:
        """
        Read current water level.

        Returns:
            Current level in inches (converted from device units), or None on error
        """
        val = self._read_u16("current_level")
        if val is not None:
            if self._units == Units.TENTHS_OF_INCHES:
                return val / 10.0
            elif self._units == Units.CENTIMETERS:
                return val / 2.54  # Convert to inches
            return float(val)
        return None

    def read_pump_status(self) -> dict:
        """
        Read pump status (idle/running).

        The status register is a bitmask:
        - Bit 0: Pump 1 running (0=idle, 1=running)
        - Bit 1: Pump 2 running (0=idle, 1=running)
        - Other bits: Additional status flags

        Returns:
            Dict with 'pump1' and 'pump2' PumpStatus values, plus raw value
        """
        val = self._read_u16("pump_status")
        if val is not None:
            return {
                "pump1": PumpStatus((val >> 0) & 0x01),
                "pump2": PumpStatus((val >> 1) & 0x01),
                "raw": val,
            }
        return {}

    def read_hoa_state(self) -> dict:
        """
        Read HOA (Hand-Off-Auto) state for pumps.

        Returns:
            Dict with 'pump1' and 'pump2' PumpHOA values
        """
        val = self._read_u16("hoa_state")
        if val is not None:
            return {
                "pump1": PumpHOA(val & 0x03),
                "pump2": PumpHOA((val >> 2) & 0x03),
            }
        return {}

    def write_hoa(self, pump: int, state: PumpHOA) -> bool:
        """
        Set HOA (Hand-Off-Auto) state for a pump.

        Args:
            pump: Pump number (1 or 2)
            state: Desired HOA state (PumpHOA.OFF, PumpHOA.HAND, or PumpHOA.AUTO)

        Returns:
            True on success, False on error

        Note:
            For duplex systems, both pump HOA values are stored in a single register.
            This method reads the current value and updates only the specified pump.
            For simplex systems, only pump 1 is used.
        """
        if pump not in (1, 2):
            raise ValueError("Pump must be 1 or 2")

        # Read current HOA state to preserve the other pump's setting
        current = self._read_u16("hoa_state")
        if current is None:
            return False

        # Check if this is a duplex system
        pump_config = self._read_u16("pump_config")
        is_duplex = pump_config == PumpConfig.DUPLEX if pump_config is not None else False

        if is_duplex:
            # Duplex: HOA = pump1 + (pump2 * 4)
            if pump == 1:
                new_value = int(state) | (current & 0x0C)  # Keep pump2 bits
            else:
                new_value = (current & 0x03) | (int(state) << 2)  # Keep pump1 bits
        else:
            # Simplex: only pump 1 matters
            if pump == 2:
                return False  # Can't set pump 2 on simplex system
            new_value = int(state)

        return self._write_u16("hoa_state", new_value)

    def read_pump_stats(self) -> dict:
        """
        Read pump run times and cycle counts.

        Returns:
            Dict with run times (as "HH:MM" strings) and cycle counts
        """
        stats = {}

        val = self._read_u32("pump1_run_minutes")
        if val is not None:
            hours = val // 60
            mins = val % 60
            stats["pump1_run_time"] = f"{hours}:{mins:02d}"
            stats["pump1_run_minutes"] = val

        val = self._read_u32("pump2_run_minutes")
        if val is not None:
            hours = val // 60
            mins = val % 60
            stats["pump2_run_time"] = f"{hours}:{mins:02d}"
            stats["pump2_run_minutes"] = val

        val = self._read_u32("pump1_cycle_count")
        if val is not None:
            stats["pump1_cycles"] = val

        val = self._read_u32("pump2_cycle_count")
        if val is not None:
            stats["pump2_cycles"] = val

        return stats

    def read_level_setpoints(self) -> dict:
        """
        Read level setpoints.

        Returns:
            Dict with stop_level, start_level, override_level, alarm_level (in inches)
        """
        setpoints = {}

        for key in ["stop_level", "start_level", "override_level", "alarm_level"]:
            val = self._read_u16(key)
            if val is not None:
                if self._units == Units.TENTHS_OF_INCHES:
                    setpoints[key] = val / 10.0
                elif self._units == Units.CENTIMETERS:
                    setpoints[key] = val / 2.54
                else:
                    setpoints[key] = float(val)

        return setpoints

    def read_configuration(self) -> dict:
        """
        Read device configuration.

        Returns:
            Dict with configuration values
        """
        config = {}

        val = self._read_u16("sensor_units")
        if val is not None:
            self._units = Units(val)
            config["units"] = Units(val)

        val = self._read_u16("pump_config")
        if val is not None:
            config["pump_config"] = PumpConfig(val)

        val = self._read_u16("dosing_mode")
        if val is not None:
            config["dosing_mode"] = DosingMode(val)

        val = self._read_u16("pump_direction")
        if val is not None:
            config["pump_direction"] = PumpDirection(val)

        val = self._read_u16("pump_sequence")
        if val is not None:
            config["pump_sequence"] = PumpSequence(val)

        val = self._read_u16("max_level")
        if val is not None:
            config["max_level"] = val

        val = self._read_u16("op_range")
        if val is not None:
            config["op_range"] = val

        return config

    def read_all(self) -> dict:
        """
        Read all available data from device.

        Returns:
            Dict with all device data
        """
        # Read configuration first to get units
        config = self.read_configuration()

        return {
            "device_info": self.read_device_info(),
            "configuration": config,
            "current_level": self.read_current_level(),
            "pump_status": self.read_pump_status(),
            "hoa_state": self.read_hoa_state(),
            "pump_stats": self.read_pump_stats(),
            "level_setpoints": self.read_level_setpoints(),
        }


# Convenience function for discovery
def discover_devices(timeout: float = 10.0) -> list:
    """
    Scan for SJE Rhombus BLE devices.

    Args:
        timeout: Scan duration in seconds

    Returns:
        List of discovered devices with address and name
    """
    loop = asyncio.new_event_loop()
    try:
        devices = loop.run_until_complete(scan_for_devices(timeout))
        return [{"address": d.address, "name": d.name} for d in devices]
    finally:
        loop.close()
