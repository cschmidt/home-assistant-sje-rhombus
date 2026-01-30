"""High-level interface to SJE Rhombus septic controllers."""

import struct
from typing import Optional

from .enums import DosingMode, PumpConfig, PumpDirection, PumpHOA, PumpSequence, PumpStatus, Units
from .modbus import ModbusRTU
from .registers import REGISTERS


class SJERhombus:
    """High-level interface to SJE Rhombus septic controller."""

    def __init__(self, port: str, slave_addr: int = 1, debug: bool = False):
        """
        Initialize connection to SJE Rhombus device.

        Args:
            port: Serial port path (e.g., '/dev/tty.SJE-XXX')
            slave_addr: Modbus slave address (default 1)
            debug: Enable debug logging
        """
        self.modbus = ModbusRTU(port, slave_addr, debug=debug)
        self.debug = debug
        self._units = Units.INCHES

    def close(self):
        """Close the connection."""
        self.modbus.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def _read_u16(self, reg_name: str) -> Optional[int]:
        """Read a single 16-bit register."""
        reg = REGISTERS[reg_name]
        data = self.modbus.read_holding_registers(reg.address, 1)
        if data and len(data) >= 2:
            return struct.unpack(">H", data[:2])[0]
        return None

    def _read_u32(self, reg_name: str) -> Optional[int]:
        """Read a 32-bit value from two registers."""
        reg = REGISTERS[reg_name]
        data = self.modbus.read_holding_registers(reg.address, 2)
        if data and len(data) >= 4:
            return struct.unpack(">I", data[:4])[0]
        return None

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

        val = self._read_u16("revision")
        if val is not None:
            info["revision"] = val

        return info

    def read_current_level(self) -> Optional[float]:
        """
        Read current water level.

        Returns:
            Current level in configured units, or None on error
        """
        val = self._read_u16("current_level")
        if val is not None:
            if self._units == Units.TENTHS_OF_INCHES:
                return val / 10.0
            return float(val)
        return None

    def read_pump_status(self) -> dict:
        """
        Read pump status (idle/running).

        Returns:
            Dict with 'pump1' and 'pump2' PumpStatus values
        """
        val = self._read_u16("pump_status")
        if val is not None:
            return {
                "pump1": PumpStatus(val & 0x03),
                "pump2": PumpStatus((val >> 2) & 0x03),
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
            Dict with stop_level, start_level, override_level, alarm_level
        """
        setpoints = {}

        for key in ["stop_level", "start_level", "override_level", "alarm_level"]:
            val = self._read_u16(key)
            if val is not None:
                if self._units == Units.TENTHS_OF_INCHES:
                    setpoints[key] = val / 10.0
                else:
                    setpoints[key] = val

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
        return {
            "device_info": self.read_device_info(),
            "configuration": self.read_configuration(),
            "current_level": self.read_current_level(),
            "pump_status": self.read_pump_status(),
            "hoa_state": self.read_hoa_state(),
            "pump_stats": self.read_pump_stats(),
            "level_setpoints": self.read_level_setpoints(),
        }
