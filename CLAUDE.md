# SJE Rhombus Home Assistant Integration

## Project Goal

Reverse engineer the SJE Rhombus septic monitoring system's Bluetooth protocol to:
1. Understand the communication protocol used by the Android app
2. Build a system to regularly poll the device
3. Integrate with Home Assistant for monitoring and control

## Device Information

- **Model**: EZ Series® In-Site® CL with Bluetooth® Simplex Demand/Timed Dose
- **Manufacturer**: SJE Rhombus
- **App**: EZ Connect Mobile (Android)

## Target Platform

- **Home Assistant** running on **TrueNAS SCALE**
- Will need Bluetooth adapter accessible to HA container
- Python-based integration using `bleak` for BLE communication

## Protocol Summary

### Transport Layer

- **Protocol**: Modbus RTU over **BLE Nordic UART Service (NUS)**
- **NOT** Bluetooth Classic RFCOMM (despite what the decompiled app code suggested)
- The device is dual-mode (Classic + BLE) but only responds over BLE

### BLE Service Details

| UUID | Description |
|------|-------------|
| `6e400001-b5a3-f393-e0a9-e50e24dcca9e` | Nordic UART Service |
| `6e400002-b5a3-f393-e0a9-e50e24dcca9e` | TX Characteristic (write) |
| `6e400003-b5a3-f393-e0a9-e50e24dcca9e` | RX Characteristic (notify) |

### Authentication

Before sending Modbus commands, authenticate with PIN:
1. Send: `P` + 6-digit PIN as ASCII (e.g., `P843235` = 7 bytes)
2. Device echoes back the same 7 bytes on success
3. Device returns `0xFF` on authentication failure

### Modbus Functions

| Function | Code | Description |
|----------|------|-------------|
| ReadHoldReg | 0x03 | Read holding registers |
| WriteSingleReg | 0x06 | Write single register |

### Packet Format

Standard Modbus RTU over NUS:
```
[SlaveAddr:1][FuncCode:1][Data:N][CRC16:2]
```
- CRC16: Standard Modbus polynomial `0xA001`, little-endian

## Verified Working

✅ BLE connection via `bleak`
✅ PIN authentication (`P` + PIN echoed back)
✅ Modbus register reads (function 0x03)
✅ All register values match app display

## Quick Start

```bash
# Activate virtual environment
source venv/bin/activate

# Scan for devices
python -m sje_rhombus.cli --scan

# Connect to device (use address from scan)
python -m sje_rhombus.cli --address <BLE-ADDRESS> --pin <6-DIGIT-PIN>

# With debug output
python -m sje_rhombus.cli --address <BLE-ADDRESS> --pin <PIN> --debug
```

### As a Library

```python
from sje_rhombus import SJERhombus, discover_devices

# Find devices
devices = discover_devices(timeout=10.0)
print(devices)  # [{'address': '...', 'name': 'EZI (...)'}]

# Connect and read
device = SJERhombus(devices[0]['address'], pin="843235")
if device.connect():
    level = device.read_current_level()
    print(f"Water level: {level} inches")

    data = device.read_all()
    print(data)

    device.close()
```

## Project Structure

```
.
├── CLAUDE.md                     # This file (quick reference)
├── REGISTER_MAP.md               # Complete Modbus register map
├── pyproject.toml                # Python package (uses bleak)
├── venv/                         # Python virtual environment
│
├── src/sje_rhombus/              # Python package
│   ├── __init__.py
│   ├── ble.py                    # BLE transport (Nordic UART Service)
│   ├── cli.py                    # Command-line interface
│   ├── device.py                 # High-level SJERhombus class
│   ├── enums.py                  # PumpStatus, PumpHOA, Units, etc.
│   ├── modbus.py                 # CRC16 utilities
│   └── registers.py              # Register definitions
│
├── tests/                        # Unit tests
│   └── test_modbus.py            # CRC tests
│
├── decompiled/                   # Decompiled C# source (gitignored)
│   ├── Base/                     # EzConnectMobile_Base.dll
│   └── Droid/                    # EzConnectMobile_Droid.dll
│
└── data/
    └── btsnoop_hci.log           # Bluetooth HCI capture
```

## Key Registers (from actual device)

| Register | Address | Value Example | Description |
|----------|---------|---------------|-------------|
| ProductID | 0 | 2328 | Product identifier |
| SerialNumber | 1-2 | 43D04929 | 32-bit serial (matches MAC) |
| Firmware | 3 | 2.1 | Firmware version |
| CurrentLevel | 16 | 137 | Level in device units |
| PumpStatus | 20 | bitmask | Pump running status |
| HOAState | 22 | 2 | 0=Off, 1=Hand, 2=Auto |
| StopLevel | 23 | 60 | Stop setpoint |
| StartLevel | 24 | 100 | Start setpoint |
| Units | 41 | 2 | 0=In, 1=CM, 2=Tenths |

See `REGISTER_MAP.md` for complete register map.

## Next Steps

### Phase 1: Protocol Reverse Engineering - COMPLETE ✅
- Decompiled Android app
- Documented register map
- Confirmed CRC algorithm

### Phase 2: Communication Library - COMPLETE ✅
- Discovered BLE NUS transport (not RFCOMM)
- Python library using bleak
- PIN authentication working
- All registers readable

### Phase 3: Testing & Polish - CURRENT
1. Fix pump status parsing (bitmask interpretation)
2. Add write support for HOA state changes
3. Add async API for Home Assistant integration
4. Comprehensive error handling

### Phase 4: Home Assistant Integration
1. Create custom component for Home Assistant
2. Expose sensors: tank level, pump status, cycle counts, run times
3. Expose controls: HOA state (if writable)
4. Handle TrueNAS SCALE container Bluetooth passthrough
5. Package for HACS distribution

## Development

```bash
source venv/bin/activate
pip install -e ".[dev]"  # Install with dev dependencies
pytest tests/            # Run tests
```

## Notes

- Device appears as both Classic BT and BLE, but only responds over BLE
- BLE address on macOS is a UUID, on Linux/Windows it's a MAC address
- Device times out after ~10 seconds if not authenticated
- Run times are in minutes (convert to hours:minutes for display)
- Level values depend on configured units (check register 41)
