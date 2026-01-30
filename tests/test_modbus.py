"""Tests for Modbus protocol implementation."""

from sje_rhombus.modbus import append_crc, calc_crc16, verify_crc


def test_crc16_known_values():
    """Test CRC16 calculation against known values."""
    # Standard Modbus test vector: slave=1, func=3, addr=0, count=10
    data = bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x0A])
    crc = calc_crc16(data)
    # CRC = 0xCDC5 (52677)
    assert crc == 0xCDC5


def test_append_crc():
    """Test CRC appending."""
    data = bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x0A])
    with_crc = append_crc(data)
    assert len(with_crc) == len(data) + 2
    # CRC is little-endian: 0xCDC5 -> [0xC5, 0xCD]
    assert with_crc[-2] == 0xC5
    assert with_crc[-1] == 0xCD


def test_verify_crc_valid():
    """Test CRC verification with valid data."""
    data = bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x0A, 0xC5, 0xCD])
    assert verify_crc(data) is True


def test_verify_crc_invalid():
    """Test CRC verification with invalid data."""
    data = bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x0A, 0x00, 0x00])
    assert verify_crc(data) is False


def test_verify_crc_too_short():
    """Test CRC verification with too-short data."""
    assert verify_crc(bytes([0x01, 0x03])) is False
    assert verify_crc(bytes([0x01])) is False
    assert verify_crc(bytes()) is False
