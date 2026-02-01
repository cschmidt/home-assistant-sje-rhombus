"""Command-line interface for SJE Rhombus communication."""

import argparse
import sys

from .device import SJERhombus, discover_devices


def scan_for_devices():
    """Scan for SJE Rhombus BLE devices."""
    print("\nScanning for SJE Rhombus devices (10 seconds)...")
    print("-" * 60)

    devices = discover_devices(timeout=10.0)

    if not devices:
        print("No SJE Rhombus devices found.")
        print("\nTroubleshooting:")
        print("  - Make sure the device is powered on")
        print("  - Move closer to the device")
        print("  - Check that Bluetooth is enabled on this computer")
        return []

    print(f"Found {len(devices)} device(s):\n")
    for i, dev in enumerate(devices, 1):
        print(f"  {i}. {dev['name']}")
        print(f"     Address: {dev['address']}")
        print()

    return devices


def test_connection(address: str, pin: str, debug: bool):
    """Test connection to SJE device."""
    print(f"\nConnecting to {address}...")

    device = SJERhombus(address, pin, debug=debug)

    if not device.connect():
        print("ERROR: Could not connect or authenticate.")
        print("  - Check that the PIN is correct")
        print("  - Make sure the device is in range")
        return

    print("Connected and authenticated!\n")

    try:
        data = device.read_all()

        print("=" * 60)
        print("DEVICE INFORMATION")
        print("=" * 60)
        for key, val in data.get("device_info", {}).items():
            print(f"  {key}: {val}")

        print("\n" + "=" * 60)
        print("CONFIGURATION")
        print("=" * 60)
        config = data.get("configuration", {})
        for key, val in config.items():
            display_val = val.name if hasattr(val, "name") else val
            print(f"  {key}: {display_val}")

        print("\n" + "=" * 60)
        print("CURRENT STATUS")
        print("=" * 60)
        level = data.get("current_level")
        if level is not None:
            print(f"  Current Level: {level:.1f} inches")
        else:
            print("  Current Level: (could not read)")

        pump_status = data.get("pump_status", {})
        if pump_status:
            p1 = pump_status.get('pump1')
            p2 = pump_status.get('pump2')
            print(f"  Pump 1 Status: {p1.name if p1 is not None else 'unknown'}")
            print(f"  Pump 2 Status: {p2.name if p2 is not None else 'unknown'}")

        hoa = data.get("hoa_state", {})
        if hoa:
            p1 = hoa.get('pump1')
            p2 = hoa.get('pump2')
            print(f"  Pump 1 HOA: {p1.name if p1 is not None else 'unknown'}")
            print(f"  Pump 2 HOA: {p2.name if p2 is not None else 'unknown'}")

        print("\n" + "=" * 60)
        print("PUMP STATISTICS")
        print("=" * 60)
        stats = data.get("pump_stats", {})
        if stats:
            print(f"  Pump 1 Run Time: {stats.get('pump1_run_time', 'N/A')}")
            print(f"  Pump 1 Cycles: {stats.get('pump1_cycles', 'N/A'):,}")
            print(f"  Pump 2 Run Time: {stats.get('pump2_run_time', 'N/A')}")
            print(f"  Pump 2 Cycles: {stats.get('pump2_cycles', 'N/A'):,}")
        else:
            print("  (could not read pump statistics)")

        print("\n" + "=" * 60)
        print("LEVEL SETPOINTS")
        print("=" * 60)
        setpoints = data.get("level_setpoints", {})
        if setpoints:
            print(f"  Stop Level: {setpoints.get('stop_level', 'N/A'):.1f} inches")
            print(f"  Start Level: {setpoints.get('start_level', 'N/A'):.1f} inches")
            print(f"  Override Level: {setpoints.get('override_level', 'N/A'):.1f} inches")
            print(f"  Alarm Level: {setpoints.get('alarm_level', 'N/A'):.1f} inches")
        else:
            print("  (could not read setpoints)")

        print("\n" + "=" * 60)

    except Exception as e:
        print(f"ERROR: {e}")
        if debug:
            import traceback
            traceback.print_exc()
    finally:
        device.close()
        print("\nConnection closed.")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="SJE Rhombus EZ Series Communication Tool (BLE)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --scan                              Scan for devices
  %(prog)s --address <addr> --pin 123456       Connect and read data
  %(prog)s --address <addr> --pin 123456 -d    Verbose output

The device address can be found using --scan. On macOS it will be a UUID,
on Linux/Windows it will be a MAC address like AA:BB:CC:DD:EE:FF.

The PIN is the 6-digit code shown in the EZ Connect app or on the device label.
        """,
    )

    parser.add_argument(
        "--scan", action="store_true", help="Scan for SJE Rhombus BLE devices"
    )
    parser.add_argument(
        "--address", "-a", type=str, help="BLE device address to connect to"
    )
    parser.add_argument(
        "--pin", "-p", type=str, help="6-digit PIN for authentication"
    )
    parser.add_argument(
        "--debug", "-d", action="store_true", help="Enable debug output"
    )

    args = parser.parse_args()

    if args.scan:
        devices = scan_for_devices()
        if devices and not args.address:
            print("\nUse --address <address> --pin <pin> to connect to a device.")
        return

    if not args.address:
        print("No address specified. Use --scan to find devices, or --address to connect.")
        print("Use --help for more information.")
        return

    if not args.pin:
        print("ERROR: PIN is required. Use --pin <6-digit-pin>")
        print("The PIN can be found in the EZ Connect app or on the device label.")
        return

    if len(args.pin) != 6 or not args.pin.isdigit():
        print("ERROR: PIN must be exactly 6 digits")
        return

    test_connection(args.address, args.pin, args.debug)


if __name__ == "__main__":
    main()
