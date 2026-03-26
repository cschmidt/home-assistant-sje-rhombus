"""Data update coordinator for SJE Rhombus."""

import asyncio
from datetime import timedelta
import logging
import struct

from bleak import BleakClient
from bleak_retry_connector import establish_connection

from homeassistant.components.bluetooth import async_ble_device_from_address
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .lib import PumpHOA
from .lib.ble import NUS_TX_CHAR_UUID, NUS_RX_CHAR_UUID
from .lib.enums import (
    DosingMode, PumpConfig, PumpDirection, PumpHOA, PumpSequence, PumpStatus, Units,
)
from .lib.modbus import append_crc, verify_crc
from .lib.registers import REGISTERS

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class SJERhombusCoordinator(DataUpdateCoordinator):
    """Coordinator to manage data updates from SJE Rhombus device."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        pin: str,
        scan_interval: int,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.address = address
        self.pin = pin
        self._scan_interval_seconds = scan_interval
        self._device_info: dict = {}
        self._cached_units: Units | None = None
        self._consecutive_errors: int = 0
        self._max_stale_polls: int = 3

    async def _connect(self) -> BleakClient:
        """Establish BLE connection using HA's retry connector."""
        # Wait for the device to appear in HA's scanner (may take time after boot)
        ble_device = None
        for attempt in range(6):
            ble_device = async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if ble_device is not None:
                break
            _LOGGER.debug(
                "Device %s not yet discovered, waiting (%d/6)", self.address, attempt + 1
            )
            await asyncio.sleep(5)

        if ble_device is None:
            raise UpdateFailed(
                f"Device {self.address} not found by HA Bluetooth. "
                "Is the device in range?"
            )

        client = await establish_connection(
            BleakClient,
            ble_device,
            self.address,
            max_attempts=3,
        )
        return client

    async def _async_update_data(self) -> dict:
        """Fetch data from the device using HA's Bluetooth stack."""
        try:
            data = await self._async_fetch_data()

            self._consecutive_errors = 0

            if not self._device_info and "device_info" in data:
                self._device_info = data["device_info"]

            return data

        except (UpdateFailed, Exception) as err:
            self._consecutive_errors += 1
            err_msg = str(err) if not isinstance(err, UpdateFailed) else str(err)

            if self._consecutive_errors <= self._max_stale_polls and self.data:
                _LOGGER.warning(
                    "Poll failed (%d/%d), keeping last known data: %s",
                    self._consecutive_errors, self._max_stale_polls, err_msg,
                )
                return self.data

            _LOGGER.error(
                "Poll failed %d times, marking unavailable: %s",
                self._consecutive_errors, err_msg,
            )
            if isinstance(err, UpdateFailed):
                raise
            raise UpdateFailed(
                f"Error communicating with device: {err}"
            ) from err

    async def _async_fetch_data(self) -> dict:
        """Fetch all data from device."""
        response_data = bytearray()
        response_event = asyncio.Event()

        def on_notify(sender, data):
            response_data.extend(data)
            response_event.set()

        async def send_and_receive(client, data, timeout=2.0):
            response_data.clear()
            response_event.clear()
            await client.write_gatt_char(NUS_TX_CHAR_UUID, data)
            try:
                await asyncio.wait_for(response_event.wait(), timeout)
                await asyncio.sleep(0.1)
            except asyncio.TimeoutError:
                pass
            return bytes(response_data)

        async def read_u16(client, reg_name):
            reg = REGISTERS[reg_name]
            request = append_crc(struct.pack(">BBHH", 1, 0x03, reg.address, 1))
            resp = await send_and_receive(client, request)
            if len(resp) >= 7 and verify_crc(resp):
                return struct.unpack(">H", resp[3:5])[0]
            return None

        async def read_u32(client, reg_name):
            reg = REGISTERS[reg_name]
            request = append_crc(struct.pack(">BBHH", 1, 0x03, reg.address, 2))
            resp = await send_and_receive(client, request)
            if len(resp) >= 9 and verify_crc(resp):
                return struct.unpack(">I", resp[3:7])[0]
            return None

        client = await self._connect()
        try:
            await client.start_notify(NUS_RX_CHAR_UUID, on_notify)

            # Authenticate
            pin_packet = b'P' + self.pin.encode('ascii')
            resp = await send_and_receive(client, pin_packet, timeout=3.0)
            if resp != pin_packet:
                if resp and resp[0] == 0xFF:
                    raise Exception("Authentication failed: incorrect PIN")
                raise Exception("Authentication failed: unexpected response")

            # Read configuration first (to get units)
            val = await read_u16(client, "sensor_units")
            if val is not None:
                self._cached_units = Units(val)
            if self._cached_units is None:
                raise Exception("Failed to read sensor units and no cached value")
            units = self._cached_units

            config = {"units": units}
            for key, enum_cls in [
                ("pump_config", PumpConfig), ("dosing_mode", DosingMode),
                ("pump_direction", PumpDirection), ("pump_sequence", PumpSequence),
            ]:
                val = await read_u16(client, key)
                if val is not None:
                    config[key] = enum_cls(val)

            for key in ["max_level", "op_range"]:
                val = await read_u16(client, key)
                if val is not None:
                    config[key] = val

            # Read device info
            device_info = {}
            val = await read_u16(client, "product_id")
            if val is not None:
                device_info["product_id"] = val
            val = await read_u32(client, "serial_number")
            if val is not None:
                device_info["serial_number"] = val
                device_info["serial_number_hex"] = f"{val:08X}"
            val = await read_u16(client, "revision")
            if val is not None:
                major = val >> 8
                minor = val & 0xFF
                device_info["firmware_version"] = f"{major}.{minor}"

            # Read current level
            current_level = None
            val = await read_u16(client, "current_level")
            if val is not None:
                if units == Units.TENTHS_OF_INCHES:
                    current_level = val / 10.0
                elif units == Units.CENTIMETERS:
                    current_level = val / 2.54
                else:
                    current_level = float(val)

            # Read pump status
            pump_status = {}
            val = await read_u16(client, "pump_status")
            if val is not None:
                pump_status = {
                    "pump1": PumpStatus((val >> 0) & 0x01),
                    "pump2": PumpStatus((val >> 1) & 0x01),
                    "raw": val,
                }

            # Read HOA state
            hoa_state = {}
            val = await read_u16(client, "hoa_state")
            if val is not None:
                hoa_state = {
                    "pump1": PumpHOA(val & 0x03),
                    "pump2": PumpHOA((val >> 2) & 0x03),
                }

            # Read pump stats
            pump_stats = {}
            for pump in [1, 2]:
                val = await read_u32(client, f"pump{pump}_run_minutes")
                if val is not None:
                    pump_stats[f"pump{pump}_run_minutes"] = val
                    hours = val // 60
                    mins = val % 60
                    pump_stats[f"pump{pump}_run_time"] = f"{hours}:{mins:02d}"
                val = await read_u32(client, f"pump{pump}_cycle_count")
                if val is not None:
                    pump_stats[f"pump{pump}_cycles"] = val

            # Read setpoints
            setpoints = {}
            for key in ["stop_level", "start_level", "override_level", "alarm_level"]:
                val = await read_u16(client, key)
                if val is not None:
                    if units == Units.TENTHS_OF_INCHES:
                        setpoints[key] = val / 10.0
                    elif units == Units.CENTIMETERS:
                        setpoints[key] = val / 2.54
                    else:
                        setpoints[key] = float(val)

            return {
                "device_info": device_info,
                "configuration": config,
                "current_level": current_level,
                "pump_status": pump_status,
                "hoa_state": hoa_state,
                "pump_stats": pump_stats,
                "level_setpoints": setpoints,
            }

        finally:
            try:
                await client.disconnect()
            except Exception:
                pass

    @property
    def device_info(self) -> dict:
        """Return cached device info."""
        return self._device_info

    async def async_set_hoa(self, pump: int, state: PumpHOA) -> bool:
        """Set HOA state for a pump."""
        response_data = bytearray()
        response_event = asyncio.Event()

        def on_notify(sender, data):
            response_data.extend(data)
            response_event.set()

        async def send_and_receive(client, data, timeout=2.0):
            response_data.clear()
            response_event.clear()
            await client.write_gatt_char(NUS_TX_CHAR_UUID, data)
            try:
                await asyncio.wait_for(response_event.wait(), timeout)
                await asyncio.sleep(0.1)
            except asyncio.TimeoutError:
                pass
            return bytes(response_data)

        try:
            client = await self._connect()
            try:
                await client.start_notify(NUS_RX_CHAR_UUID, on_notify)

                # Authenticate
                pin_packet = b'P' + self.pin.encode('ascii')
                resp = await send_and_receive(client, pin_packet, timeout=3.0)
                if resp != pin_packet:
                    _LOGGER.error("HOA write: authentication failed")
                    return False

                # Read current HOA
                reg = REGISTERS["hoa_state"]
                request = append_crc(struct.pack(">BBHH", 1, 0x03, reg.address, 1))
                resp = await send_and_receive(client, request)
                if len(resp) < 7 or not verify_crc(resp):
                    _LOGGER.error("HOA write: failed to read current state")
                    return False
                current = struct.unpack(">H", resp[3:5])[0]

                # Read pump config
                reg_pc = REGISTERS["pump_config"]
                request = append_crc(struct.pack(">BBHH", 1, 0x03, reg_pc.address, 1))
                resp = await send_and_receive(client, request)
                is_duplex = False
                if len(resp) >= 7 and verify_crc(resp):
                    is_duplex = struct.unpack(">H", resp[3:5])[0] == PumpConfig.DUPLEX

                # Calculate new value
                if is_duplex:
                    if pump == 1:
                        new_value = int(state) | (current & 0x0C)
                    else:
                        new_value = (current & 0x03) | (int(state) << 2)
                else:
                    if pump == 2:
                        return False
                    new_value = int(state)

                # Write via function 0x10
                data = struct.pack(">BBHHBH", 1, 0x10, reg.address, 1, 2, new_value)
                request = append_crc(data)
                resp = await send_and_receive(client, request)

                success = len(resp) >= 8 and verify_crc(resp) and resp[1] == 0x10
                if success:
                    await self.async_request_refresh()
                return success

            finally:
                try:
                    await client.disconnect()
                except Exception:
                    pass

        except Exception as err:
            _LOGGER.error("Failed to set HOA state: %s", err)
            return False
