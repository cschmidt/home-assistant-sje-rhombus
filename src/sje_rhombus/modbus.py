"""Modbus RTU protocol utilities (CRC calculation and verification)."""

import struct


def calc_crc16(data: bytes) -> int:
    """
    Calculate Modbus CRC16 checksum (polynomial 0xA001).

    Args:
        data: Input bytes

    Returns:
        16-bit CRC value
    """
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def append_crc(data: bytes) -> bytes:
    """
    Append CRC16 to data (little-endian, as per Modbus spec).

    Args:
        data: Input bytes

    Returns:
        Data with CRC16 appended
    """
    crc = calc_crc16(data)
    return data + struct.pack("<H", crc)


def verify_crc(data: bytes) -> bool:
    """
    Verify CRC16 of received data.

    Args:
        data: Received bytes including CRC at end

    Returns:
        True if CRC is valid, False otherwise
    """
    if len(data) < 3:
        return False
    payload = data[:-2]
    received_crc = struct.unpack("<H", data[-2:])[0]
    calculated_crc = calc_crc16(payload)
    return received_crc == calculated_crc
