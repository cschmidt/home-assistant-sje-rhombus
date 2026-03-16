#!/usr/bin/env python3
"""BLE connectivity test for SJE Rhombus from Home Assistant VM.

Tests in order of complexity:
  1. Bluetooth adapter present?
  2. Can we scan and find any BLE devices?
  3. Can we find the SJE Rhombus (EZI) device specifically?
  4. Can we connect and authenticate?
  5. Can we read registers?

Usage:
  python3 test_ble_connectivity.py
  python3 test_ble_connectivity.py --pin 123456
  python3 test_ble_connectivity.py --address XX:XX:XX:XX:XX:XX --pin 123456
"""

import argparse
import asyncio
import sys
import struct

# Step labels
PASS = "PASS"
FAIL = "FAIL"
SKIP = "SKIP"


def result(step: str, status: str, detail: str = ""):
    mark = {"PASS": "+", "FAIL": "!", "SKIP": "-"}[status]
    print(f"  [{mark}] {step}: {status}", end="")
    if detail:
        print(f" - {detail}")
    else:
        print()


async def test_adapter():
    """Test 1: Check if a Bluetooth adapter is available."""
    try:
        from bleak import BleakScanner
        scanner = BleakScanner()
        # Just creating the scanner checks for adapter presence
        result("Bluetooth adapter", PASS)
        return True
    except Exception as e:
        result("Bluetooth adapter", FAIL, str(e))
        return False


async def test_scan():
    """Test 2: Scan for any BLE devices."""
    from bleak import BleakScanner

    print(f"\n  Scanning for BLE devices (10 seconds)...")
    try:
        devices = await BleakScanner.discover(timeout=10.0)
        if devices:
            result("BLE scan", PASS, f"found {len(devices)} device(s)")
            for d in devices:
                name = d.name or "(unnamed)"
                rssi = getattr(d, 'rssi', '?')
                print(f"        {d.address}  {name}  RSSI: {rssi}")
            return devices
        else:
            result("BLE scan", FAIL, "no devices found - check BT range/adapter")
            return []
    except Exception as e:
        result("BLE scan", FAIL, str(e))
        return []


async def test_find_sje(devices, address=None):
    """Test 3: Find the SJE Rhombus device."""
    if address:
        match = [d for d in devices if d.address.lower() == address.lower()]
        if match:
            result("Find SJE device", PASS, f"{match[0].name} at {match[0].address} RSSI: {getattr(match[0], 'rssi', '?')}")
            return match[0]
        else:
            result("Find SJE device", FAIL, f"specified address {address} not found in scan")
            return None

    sje = [d for d in devices if d.name and "EZI" in d.name]
    if sje:
        dev = sje[0]
        rssi = getattr(dev, 'rssi', '?')
        result("Find SJE device", PASS, f"{dev.name} at {dev.address} RSSI: {rssi}")
        if isinstance(rssi, int) and rssi < -80:
            print(f"        WARNING: RSSI {rssi} is weak - connection may be unreliable")
        return dev
    else:
        result("Find SJE device", FAIL, "no device with 'EZI' in name found")
        return None


async def test_connect_and_auth(address, pin):
    """Test 4: Connect and authenticate."""
    from bleak import BleakClient

    NUS_TX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
    NUS_RX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

    response_data = bytearray()
    response_event = asyncio.Event()

    def on_notify(sender, data):
        response_data.extend(data)
        response_event.set()

    try:
        client = BleakClient(address)
        await client.connect()

        if not client.is_connected:
            result("Connect", FAIL, "connection returned false")
            return None

        result("Connect", PASS, f"connected to {address}")

        await client.start_notify(NUS_RX, on_notify)

        # Authenticate
        pin_packet = b'P' + pin.encode('ascii')
        response_data.clear()
        response_event.clear()
        await client.write_gatt_char(NUS_TX, pin_packet)

        try:
            await asyncio.wait_for(response_event.wait(), timeout=3.0)
            await asyncio.sleep(0.1)
        except asyncio.TimeoutError:
            result("Authenticate", FAIL, "timeout waiting for PIN response")
            await client.disconnect()
            return None

        if bytes(response_data) == pin_packet:
            result("Authenticate", PASS, "PIN accepted")
            return client
        elif response_data and response_data[0] == 0xFF:
            result("Authenticate", FAIL, "incorrect PIN")
            await client.disconnect()
            return None
        else:
            hex_resp = " ".join(f"{b:02X}" for b in response_data)
            result("Authenticate", FAIL, f"unexpected response: {hex_resp}")
            await client.disconnect()
            return None

    except Exception as e:
        result("Connect", FAIL, str(e))
        return None


async def test_read_register(client):
    """Test 5: Read a register (current level)."""
    NUS_TX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
    NUS_RX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

    response_data = bytearray()
    response_event = asyncio.Event()

    def on_notify(sender, data):
        response_data.extend(data)
        response_event.set()

    try:
        # Re-subscribe (in case previous handler is stale)
        await client.start_notify(NUS_RX, on_notify)

        # Modbus read holding register 16 (current_level), 1 register
        from custom_components.sje_rhombus.lib.modbus import append_crc, verify_crc
        request = append_crc(struct.pack(">BBHH", 1, 0x03, 16, 1))

        response_data.clear()
        response_event.clear()
        await client.write_gatt_char(NUS_TX, request)

        try:
            await asyncio.wait_for(response_event.wait(), timeout=2.0)
            await asyncio.sleep(0.1)
        except asyncio.TimeoutError:
            result("Read register", FAIL, "timeout")
            return

        resp = bytes(response_data)
        if len(resp) >= 5 and verify_crc(resp):
            value = struct.unpack(">H", resp[3:5])[0]
            result("Read register", PASS, f"current_level register = {value}")
        else:
            hex_resp = " ".join(f"{b:02X}" for b in resp)
            result("Read register", FAIL, f"bad response: {hex_resp}")

    except Exception as e:
        result("Read register", FAIL, str(e))


async def main():
    parser = argparse.ArgumentParser(description="SJE Rhombus BLE connectivity test")
    parser.add_argument("--address", "-a", help="BLE device address (skip scan)")
    parser.add_argument("--pin", "-p", help="6-digit PIN (required for auth test)")
    args = parser.parse_args()

    print("\nSJE Rhombus BLE Connectivity Test")
    print("=" * 40)

    # Test 1: Adapter
    if not await test_adapter():
        print("\nBluetooth adapter not available. Check USB passthrough.")
        sys.exit(1)

    # Test 2: Scan
    devices = await test_scan()
    if not devices:
        print("\nNo BLE devices found. Possible causes:")
        print("  - BT adapter not working (check dmesg)")
        print("  - Device out of range (basement to garage may be too far)")
        print("  - Septic controller not powered on")
        sys.exit(1)

    # Test 3: Find SJE device
    sje = await test_find_sje(devices, args.address)
    if not sje:
        print("\nSJE device not found. If other BLE devices were found,")
        print("the septic controller may be out of range or powered off.")
        sys.exit(1)

    # Test 4 & 5: Connect, auth, read (need PIN)
    if not args.pin:
        print(f"\n  [-] Connect/Auth: SKIP - no --pin provided")
        print(f"\nTo test full connectivity:")
        print(f"  python3 test_ble_connectivity.py -a {sje.address} -p <PIN>")
        sys.exit(0)

    client = await test_connect_and_auth(sje.address, args.pin)
    if not client:
        sys.exit(1)

    # Test 5: Read
    await test_read_register(client)
    await client.disconnect()
    print(f"\n  All tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
