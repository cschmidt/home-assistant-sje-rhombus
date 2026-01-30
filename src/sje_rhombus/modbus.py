"""Modbus RTU protocol implementation for serial communication."""

import struct
import time
from typing import Optional

import serial


def calc_crc16(data: bytes) -> int:
    """Calculate Modbus CRC16 checksum (polynomial 0xA001)."""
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
    """Append CRC16 to data (little-endian)."""
    crc = calc_crc16(data)
    return data + struct.pack("<H", crc)


def verify_crc(data: bytes) -> bool:
    """Verify CRC16 of received data."""
    if len(data) < 3:
        return False
    payload = data[:-2]
    received_crc = struct.unpack("<H", data[-2:])[0]
    calculated_crc = calc_crc16(payload)
    return received_crc == calculated_crc


class ModbusRTU:
    """Modbus RTU communication over serial port."""

    FUNC_READ_HOLDING = 0x03
    FUNC_WRITE_SINGLE = 0x06

    def __init__(
        self,
        port: str,
        slave_addr: int = 1,
        baudrate: int = 9600,
        timeout: float = 2.0,
        debug: bool = False,
    ):
        """
        Initialize Modbus RTU connection.

        Args:
            port: Serial port path (e.g., '/dev/tty.SJE-XXX')
            slave_addr: Modbus slave address (default 1)
            baudrate: Serial baud rate (default 9600)
            timeout: Read timeout in seconds
            debug: Enable debug logging
        """
        self.slave_addr = slave_addr
        self.debug = debug
        self.ser = serial.Serial(
            port=port,
            baudrate=baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=timeout,
        )
        self.ser.reset_input_buffer()
        self.ser.reset_output_buffer()

    def close(self):
        """Close the serial connection."""
        if self.ser and self.ser.is_open:
            self.ser.close()

    def _log(self, msg: str):
        if self.debug:
            print(f"[MODBUS] {msg}")

    def _hex(self, data: bytes) -> str:
        return " ".join(f"{b:02X}" for b in data)

    def read_holding_registers(self, start_addr: int, count: int) -> Optional[bytes]:
        """
        Read holding registers (function 0x03).

        Args:
            start_addr: Starting register address (0-based)
            count: Number of registers to read

        Returns:
            Raw register data (without address, function code, or CRC)
            or None on error
        """
        request = struct.pack(
            ">BBHH", self.slave_addr, self.FUNC_READ_HOLDING, start_addr, count
        )
        request = append_crc(request)

        self._log(f"TX: {self._hex(request)}")

        self.ser.write(request)
        self.ser.flush()
        time.sleep(0.1)

        # Read response header
        header = self.ser.read(3)
        if len(header) < 3:
            self._log(f"RX timeout, got {len(header)} bytes: {self._hex(header)}")
            return None

        slave, func, byte_count = struct.unpack("BBB", header)

        # Check for error response
        if func & 0x80:
            error_code = byte_count
            self.ser.read(2)  # CRC
            self._log(f"Error response: function={func:02X}, error={error_code}")
            return None

        # Read data + CRC
        remaining = byte_count + 2
        data = self.ser.read(remaining)

        if len(data) < remaining:
            self._log(f"RX incomplete: expected {remaining}, got {len(data)}")
            return None

        response = header + data
        self._log(f"RX: {self._hex(response)}")

        if not verify_crc(response):
            self._log("CRC verification failed")
            return None

        return data[:-2]

    def write_single_register(self, addr: int, value: int) -> bool:
        """
        Write single register (function 0x06).

        Args:
            addr: Register address (0-based)
            value: Value to write (16-bit)

        Returns:
            True on success, False on error
        """
        request = struct.pack(
            ">BBHH", self.slave_addr, self.FUNC_WRITE_SINGLE, addr, value
        )
        request = append_crc(request)

        self._log(f"TX: {self._hex(request)}")

        self.ser.write(request)
        self.ser.flush()
        time.sleep(0.1)

        response = self.ser.read(8)
        self._log(f"RX: {self._hex(response)}")

        if len(response) < 8:
            return False

        return verify_crc(response)
