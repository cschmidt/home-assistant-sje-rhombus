"""Enums for SJE Rhombus device values."""

from enum import IntEnum


class PumpStatus(IntEnum):
    """Pump running status."""
    IDLE = 0
    RUNNING = 1


class PumpHOA(IntEnum):
    """Pump Hand-Off-Auto state."""
    OFF = 0
    HAND = 1
    AUTO = 2


class Units(IntEnum):
    """Level measurement units."""
    INCHES = 0
    CENTIMETERS = 1
    TENTHS_OF_INCHES = 2


class PumpConfig(IntEnum):
    """Pump configuration."""
    SIMPLEX = 0
    DUPLEX = 1


class DosingMode(IntEnum):
    """Dosing operation mode."""
    DEMAND = 0
    TIMED = 1


class PumpDirection(IntEnum):
    """Pump direction."""
    DOWN = 0
    UP = 1


class PumpSequence(IntEnum):
    """Pump sequence for duplex systems."""
    ALTERNATE = 0
    TWO_ONE = 1  # Pump 2 leads
    ONE_TWO = 2  # Pump 1 leads
