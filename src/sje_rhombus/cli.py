"""Command-line interface for SJE Rhombus communication."""

import argparse
import sys

import serial
import serial.tools.list_ports

from .device import SJERhombus


def list_serial_ports():
    """List available serial ports."""
    ports = serial.tools.list_ports.comports()

    print("\nAvailable serial ports:")
    print("-" * 60)

    if not ports:
        print("No serial ports found.")
        print("\nTo connect to your SJE Rhombus device:")
        print("1. Open System Settings > Bluetooth")
        print("2. Pair with the SJE device")
        print("3. A serial port like /dev/tty.SJE-* should appear")
        return

    for port in ports:
        print(f"  {port.device}")
        if port.description and port.description != "n/a":
            print(f"    Description: {port.description}")
        if port.manufacturer:
            print(f"    Manufacturer: {port.manufacturer}")
        print()

    sje_ports = [
        p
        for p in ports
        if "sje" in p.device.lower() or "sje" in (p.description or "").lower()
    ]
    if sje_ports:
        print(f"Likely SJE device(s): {', '.join(p.device for p in sje_ports)}")


def test_connection(port: str, slave_addr: int, debug: bool):
    """Test connection to SJE device."""
    print(f"\nConnecting to {port} (slave address {slave_addr})...")

    try:
        device = SJERhombus(port, slave_addr, debug=debug)
    except serial.SerialException as e:
        print(f"ERROR: Could not open port: {e}")
        return

    print("Connected. Reading device data...\n")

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
            units = config.get("units")
            units_str = units.name.lower() if units else "units"
            print(f"  Current Level: {level} {units_str}")
        else:
            print("  Current Level: (could not read)")

        pump_status = data.get("pump_status", {})
        if pump_status:
            print(f"  Pump 1 Status: {pump_status.get('pump1', 'unknown').name}")
            print(f"  Pump 2 Status: {pump_status.get('pump2', 'unknown').name}")

        hoa = data.get("hoa_state", {})
        if hoa:
            print(f"  Pump 1 HOA: {hoa.get('pump1', 'unknown').name}")
            print(f"  Pump 2 HOA: {hoa.get('pump2', 'unknown').name}")

        print("\n" + "=" * 60)
        print("PUMP STATISTICS")
        print("=" * 60)
        stats = data.get("pump_stats", {})
        if stats:
            print(f"  Pump 1 Run Time: {stats.get('pump1_run_time', 'N/A')}")
            print(f"  Pump 1 Cycles: {stats.get('pump1_cycles', 'N/A')}")
            print(f"  Pump 2 Run Time: {stats.get('pump2_run_time', 'N/A')}")
            print(f"  Pump 2 Cycles: {stats.get('pump2_cycles', 'N/A')}")
        else:
            print("  (could not read pump statistics)")

        print("\n" + "=" * 60)
        print("LEVEL SETPOINTS")
        print("=" * 60)
        setpoints = data.get("level_setpoints", {})
        if setpoints:
            print(f"  Stop Level: {setpoints.get('stop_level', 'N/A')}")
            print(f"  Start Level: {setpoints.get('start_level', 'N/A')}")
            print(f"  Override Level: {setpoints.get('override_level', 'N/A')}")
            print(f"  Alarm Level: {setpoints.get('alarm_level', 'N/A')}")
        else:
            print("  (could not read setpoints)")

        print("\n" + "=" * 60)

        if not any(
            [data.get("device_info"), data.get("current_level"), data.get("pump_status")]
        ):
            print("\nWARNING: No data received from device.")
            print("Possible issues:")
            print("  - Wrong serial port")
            print("  - Device not paired/connected")
            print("  - Wrong slave address (try --slave 1 or --slave 2)")
            print("  - Device may need to be woken up (try the official app first)")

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
        description="SJE Rhombus EZ Series Communication Test",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --scan                    List available serial ports
  %(prog)s --port /dev/tty.SJE-XXX   Connect and read data
  %(prog)s --port /dev/tty.SJE-XXX --debug   Verbose output
  %(prog)s --port /dev/tty.SJE-XXX --slave 2 Try different slave address

Before using this script:
  1. Pair with the SJE device via System Settings > Bluetooth
  2. The device should appear as a serial port like /dev/tty.SJE-*
        """,
    )

    parser.add_argument(
        "--scan", action="store_true", help="Scan for available serial ports"
    )
    parser.add_argument("--port", "-p", type=str, help="Serial port to connect to")
    parser.add_argument(
        "--slave", "-s", type=int, default=1, help="Modbus slave address (default: 1)"
    )
    parser.add_argument(
        "--debug", "-d", action="store_true", help="Enable debug output"
    )

    args = parser.parse_args()

    if args.scan or not args.port:
        list_serial_ports()
        if not args.scan and not args.port:
            print("\nUse --port to specify a serial port to connect to.")
        return

    test_connection(args.port, args.slave, args.debug)


if __name__ == "__main__":
    main()
