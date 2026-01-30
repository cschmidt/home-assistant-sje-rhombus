"""Modbus register definitions for SJE Rhombus devices."""

from dataclasses import dataclass


@dataclass
class Register:
    """Modbus register definition."""

    name: str
    address: int  # Modbus holding register address (0-based)
    count: int  # Number of registers
    description: str


# Register map extracted from decompiled EzConnectMobile_Droid.dll
# Addresses are 0-based Modbus holding register addresses
REGISTERS = {
    "product_id": Register("ProductID", 0, 1, "Product identifier"),
    "serial_number": Register("SerialNumber", 1, 2, "Device serial number (32-bit)"),
    "revision": Register("RevisionNbr", 3, 1, "Firmware revision"),
    "pump1_run_minutes": Register("Pump1RunMinutes", 4, 2, "Pump 1 run time (minutes)"),
    "pump2_run_minutes": Register("Pump2RunMinutes", 6, 2, "Pump 2 run time (minutes)"),
    "pump1_cycle_count": Register("Pump1CycleCount", 8, 2, "Pump 1 cycle count"),
    "pump2_cycle_count": Register("Pump2CycleCount", 10, 2, "Pump 2 cycle count"),
    "alarm_count": Register("AlarmCount", 12, 2, "Total alarm count"),
    "override_count": Register("OverrideCount", 14, 2, "Override event count"),
    "current_level": Register("CLevelFreq", 16, 1, "Current water level"),
    "level_error_count": Register("CLevelErrorCount", 17, 1, "Level sensor error count"),
    "por_count": Register("PORCount", 18, 1, "Power-on reset count"),
    "non_por_count": Register("NonPORCount", 19, 1, "Non-POR reset count"),
    "pump_status": Register("PumpStatus", 20, 1, "Pump 1/2 status"),
    "operating_mode": Register("OperatingMode", 21, 1, "Operating mode"),
    "hoa_state": Register("HOAState", 22, 1, "Pump 1/2 HOA state"),
    "stop_level": Register("StopLevel", 23, 1, "Stop/Redundant Off level"),
    "start_level": Register("StartLevel", 24, 1, "Start/Timer Enable level"),
    "override_level": Register("OverrideLevel", 25, 1, "Override/Lag level"),
    "alarm_level": Register("AlarmLevel", 26, 1, "Alarm level setpoint"),
    "pump_config": Register("PumpConfig", 27, 1, "Pump configuration"),
    "dosing_mode": Register("DosingMode", 28, 1, "Dosing mode"),
    "pump_direction": Register("PumpDirection", 29, 1, "Pump direction"),
    "pump_sequence": Register("PumpSequence", 30, 1, "Pump sequence"),
    "time_dose_on": Register("TimeDoseOnTime", 31, 2, "Timed dose ON interval (seconds)"),
    "time_dose_off": Register("TimeDoseOffTime", 33, 2, "Timed dose OFF interval (seconds)"),
    "override_on": Register("OverrideTDOnTime", 35, 2, "Override timed dose ON (seconds)"),
    "override_off": Register("OverrideTDOffTime", 37, 2, "Override timed dose OFF (seconds)"),
    "max_level": Register("MaxLevel", 39, 1, "Level transducer max range"),
    "op_range": Register("OpRange", 40, 1, "Operating range (gauge max)"),
    "sensor_units": Register("SensorUnits", 41, 1, "Units of measure"),
    "current_datetime": Register("CurrentDateTime", 42, 2, "Device date/time (packed)"),
    "modbus_addr": Register("ModBusAddr", 64, 1, "Modbus slave address"),
    "baud_rate": Register("BaudRate", 65, 1, "Baud rate setting"),
    "response_delay": Register("MessageResponseDelay", 66, 1, "Response delay (ms)"),
    "modbus_password": Register("ModbusPassword", 67, 1, "Password for write access"),
}
