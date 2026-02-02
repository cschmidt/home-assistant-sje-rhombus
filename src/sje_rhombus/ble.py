"""BLE transport using Nordic UART Service (NUS) for SJE Rhombus devices."""

import asyncio
import struct
from typing import Optional, Callable

from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice

from .modbus import append_crc, verify_crc

# Nordic UART Service UUIDs
NUS_SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_TX_CHAR_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"  # Write to device
NUS_RX_CHAR_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # Receive from device


async def scan_for_devices(timeout: float = 10.0) -> list[BLEDevice]:
    """
    Scan for SJE Rhombus BLE devices.

    Args:
        timeout: Scan duration in seconds

    Returns:
        List of discovered SJE devices
    """
    devices = await BleakScanner.discover(timeout=timeout)
    sje_devices = [d for d in devices if d.name and "EZI" in d.name]
    return sje_devices


class BLETransport:
    """BLE transport for SJE Rhombus devices using Nordic UART Service."""

    def __init__(self, address: str, pin: str, debug: bool = False):
        """
        Initialize BLE transport.

        Args:
            address: BLE device address (UUID on macOS, MAC on other platforms)
            pin: 6-digit PIN for authentication
            debug: Enable debug logging
        """
        self.address = address
        self.pin = pin
        self.debug = debug
        self._client: Optional[BleakClient] = None
        self._response_data = bytearray()
        self._response_event = asyncio.Event()
        self._authenticated = False

    def _log(self, msg: str):
        if self.debug:
            print(f"[BLE] {msg}")

    def _hex(self, data: bytes) -> str:
        return " ".join(f"{b:02X}" for b in data)

    def _notification_handler(self, sender, data: bytearray):
        """Handle incoming BLE notifications."""
        self._log(f"RX: {self._hex(data)}")
        self._response_data.extend(data)
        self._response_event.set()

    async def connect(self) -> bool:
        """Connect to the device and authenticate."""
        self._log(f"Connecting to {self.address}...")
        self._client = BleakClient(self.address)
        await self._client.connect()

        if not self._client.is_connected:
            self._log("Connection failed")
            return False

        self._log("Connected, subscribing to notifications...")
        await self._client.start_notify(NUS_RX_CHAR_UUID, self._notification_handler)

        # Authenticate with PIN
        self._log("Authenticating...")
        pin_packet = b'P' + self.pin.encode('ascii')
        response = await self._send_and_receive(pin_packet, timeout=3.0)

        if response == pin_packet:
            self._log("Authentication successful")
            self._authenticated = True
            return True
        elif response and response[0] == 0xFF:
            self._log("Authentication failed: incorrect PIN")
            return False
        else:
            self._log(f"Authentication failed: unexpected response {self._hex(response)}")
            return False

    async def disconnect(self):
        """Disconnect from the device."""
        if self._client and self._client.is_connected:
            await self._client.disconnect()
        self._client = None
        self._authenticated = False

    async def _send_and_receive(self, data: bytes, timeout: float = 2.0) -> bytes:
        """Send data and wait for response."""
        self._response_data = bytearray()
        self._response_event.clear()

        self._log(f"TX: {self._hex(data)}")
        await self._client.write_gatt_char(NUS_TX_CHAR_UUID, data)

        try:
            await asyncio.wait_for(self._response_event.wait(), timeout)
            # Small delay to collect any additional fragments
            await asyncio.sleep(0.1)
        except asyncio.TimeoutError:
            self._log("Response timeout")

        return bytes(self._response_data)

    async def read_holding_registers(
        self, start_addr: int, count: int, slave_addr: int = 1
    ) -> Optional[bytes]:
        """
        Read holding registers via Modbus (function 0x03).

        Args:
            start_addr: Starting register address (0-based)
            count: Number of registers to read
            slave_addr: Modbus slave address

        Returns:
            Raw register data (without address, function code, or CRC)
            or None on error
        """
        if not self._authenticated:
            self._log("Not authenticated")
            return None

        request = append_crc(struct.pack(">BBHH", slave_addr, 0x03, start_addr, count))
        response = await self._send_and_receive(request)

        if len(response) < 5:
            self._log(f"Response too short: {len(response)} bytes")
            return None

        # Check for error response
        if response[1] & 0x80:
            error_code = response[2]
            self._log(f"Modbus error: {error_code}")
            return None

        if not verify_crc(response):
            self._log("CRC verification failed")
            return None

        # Extract data (skip addr, func, byte_count, and CRC)
        byte_count = response[2]
        return response[3:3 + byte_count]

    async def write_single_register(
        self, addr: int, value: int, slave_addr: int = 1
    ) -> bool:
        """
        Write single register via Modbus (function 0x06).

        Args:
            addr: Register address (0-based)
            value: Value to write (16-bit)
            slave_addr: Modbus slave address

        Returns:
            True on success, False on error
        """
        if not self._authenticated:
            self._log("Not authenticated")
            return False

        request = append_crc(struct.pack(">BBHH", slave_addr, 0x06, addr, value))
        response = await self._send_and_receive(request)

        if len(response) < 8:
            return False

        return verify_crc(response) and response[:6] == request[:6]

    async def write_multiple_registers(
        self, addr: int, values: list[int], slave_addr: int = 1
    ) -> bool:
        """
        Write multiple registers via Modbus (function 0x10).

        Args:
            addr: Starting register address (0-based)
            values: List of 16-bit values to write
            slave_addr: Modbus slave address

        Returns:
            True on success, False on error
        """
        if not self._authenticated:
            self._log("Not authenticated")
            return False

        count = len(values)
        byte_count = count * 2
        # Pack: slave, func, start_addr, reg_count, byte_count, then values
        data = struct.pack(">BBHHB", slave_addr, 0x10, addr, count, byte_count)
        for v in values:
            data += struct.pack(">H", v)
        request = append_crc(data)
        response = await self._send_and_receive(request)

        if len(response) < 8:
            self._log(f"Response too short: {len(response)} bytes")
            return False

        # Check for error response
        if response[1] & 0x80:
            error_code = response[2]
            self._log(f"Modbus error: {error_code}")
            return False

        if not verify_crc(response):
            self._log("CRC verification failed")
            return False

        # Success response echoes addr, func, start_addr, count
        return response[1] == 0x10


class SyncBLETransport:
    """Synchronous wrapper around BLETransport for easier use."""

    def __init__(self, address: str, pin: str, debug: bool = False):
        """
        Initialize synchronous BLE transport.

        Args:
            address: BLE device address
            pin: 6-digit PIN for authentication
            debug: Enable debug logging
        """
        self._transport = BLETransport(address, pin, debug)
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _get_loop(self) -> asyncio.AbstractEventLoop:
        """Get or create event loop."""
        try:
            return asyncio.get_running_loop()
        except RuntimeError:
            if self._loop is None or self._loop.is_closed():
                self._loop = asyncio.new_event_loop()
            return self._loop

    def _run(self, coro):
        """Run coroutine synchronously."""
        loop = self._get_loop()
        return loop.run_until_complete(coro)

    def connect(self) -> bool:
        """Connect and authenticate."""
        return self._run(self._transport.connect())

    def disconnect(self):
        """Disconnect from device."""
        self._run(self._transport.disconnect())

    def read_holding_registers(
        self, start_addr: int, count: int, slave_addr: int = 1
    ) -> Optional[bytes]:
        """Read holding registers."""
        return self._run(
            self._transport.read_holding_registers(start_addr, count, slave_addr)
        )

    def write_single_register(
        self, addr: int, value: int, slave_addr: int = 1
    ) -> bool:
        """Write single register."""
        return self._run(
            self._transport.write_single_register(addr, value, slave_addr)
        )

    def write_multiple_registers(
        self, addr: int, values: list[int], slave_addr: int = 1
    ) -> bool:
        """Write multiple registers."""
        return self._run(
            self._transport.write_multiple_registers(addr, values, slave_addr)
        )

    def close(self):
        """Close the connection."""
        self.disconnect()
        if self._loop and not self._loop.is_closed():
            self._loop.close()
            self._loop = None
