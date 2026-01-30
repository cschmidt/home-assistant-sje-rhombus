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
- Python-based integration using `pyserial` for RFCOMM (Bluetooth serial port)

## Protocol Summary

### Transport Layer

- **Protocol**: Modbus RTU over Bluetooth Classic RFCOMM
- **NOT** BLE NUS as initially suspected
- Android app uses `CreateRfcommSocketToServiceRecord` for classic Bluetooth serial communication

### Modbus Functions Identified

| Function | Code | Description |
|----------|------|-------------|
| ReadCoil | 0x01 | Read coil status |
| ReadInputStatus | 0x02 | Read discrete inputs |
| ReadHoldReg | 0x03 | Read holding registers |
| ReadInputReg | 0x04 | Read input registers |
| ReadEEPROM | Custom | Vendor-specific read |
| ReadAll | Custom | Batch read operation |
| ForceCoil | 0x05 | Write single coil |
| WritePin | Custom | Vendor-specific write |

### Packet Handling

Key methods found in decompiled DLLs:
- `CalcCRC` - CRC16 calculation (likely standard Modbus CRC16 polynomial 0xA001)
- `EncodePacket` / `DecodeReadPacket` - Packet framing
- `doMoveParamToByteStream` - Builds command byte arrays
- `doWrite` - Sends commands to device
- `ParseBytes` / `GetValueFromByteArray` - Response parsing

## Device Parameters (Register Map)

### Enumerated Settings

| Setting | Possible Values |
|---------|-----------------|
| HOA State | OFF, HAND, AUTO |
| Pump Config | Simplex, Duplex |
| Pump Sequence | Alternate, 2-1, 1-2 |
| Pump Direction | Up, Down |
| Pump Operation | Demand Dose, Timed Dose |
| Level Transducer Range | 40, 100 |
| Units | Inches, Centimeters, Tenths of Inches |

### Numeric Settings

- Alarm Setpoint
- Override Level
- Start Level
- Stop Level
- Timed Dose On Time
- Timed Dose Off Time
- Pump Run Times
- Cycle Counts

## Outstanding Questions

1. ~~**Exact register addresses**~~ - RESOLVED: Full register map in `REGISTER_MAP.md`
2. ~~**CRC polynomial confirmation**~~ - RESOLVED: Confirmed as standard Modbus CRC16 (0xA001)
3. **Authentication sequence** - Found `ModbusPassword` field (register 67) but handshake not yet tested
4. **Real device testing** - Need to pair with actual device and verify communication

## Files & Resources

```
.
├── CLAUDE.md                     # This file (quick reference)
├── REGISTER_MAP.md               # Complete Modbus register map
├── pyproject.toml                # Python package configuration
├── sje_test.py                   # Standalone test script
├── venv/                         # Python virtual environment
│
├── src/sje_rhombus/              # Python package
│   ├── __init__.py
│   ├── cli.py                    # Command-line interface
│   ├── device.py                 # High-level SJERhombus class
│   ├── enums.py                  # PumpStatus, PumpHOA, Units, etc.
│   ├── modbus.py                 # Modbus RTU protocol + CRC16
│   └── registers.py              # Register definitions
│
├── tests/                        # Unit tests
│   └── test_modbus.py            # CRC tests
│
├── data/
│   └── btsnoop_hci.log           # Bluetooth HCI capture
│
├── decompiled/                   # Decompiled C# source (gitignored)
│   ├── Base/                     # EzConnectMobile_Base.dll
│   └── Droid/                    # EzConnectMobile_Droid.dll
│
└── ezconnect_src/                # Decompiled APK contents
    ├── PROTOCOL_ANALYSIS.md      # Earlier protocol documentation
    └── resources/assemblies/     # Original Xamarin .NET DLLs
```

### Key Documentation
- **Register map**: `REGISTER_MAP.md` - Complete Modbus register addresses
- **Protocol analysis**: `ezconnect_src/PROTOCOL_ANALYSIS.md` - Earlier research notes

### Bluetooth Capture
- **HCI Log**: `data/btsnoop_hci.log`
- Open with Wireshark, filter: `btrfcomm` for RFCOMM payloads

## Next Steps

### Phase 1: Extract Register Map - COMPLETE
- Decompiled DLLs with ilspycmd
- Full register map documented in `REGISTER_MAP.md`
- CRC confirmed as standard Modbus CRC16 (0xA001)
- All enum values documented

### Phase 2: Build Communication Library - COMPLETE
- Python package created: `sje_rhombus`
- Modbus RTU protocol with CRC16 implemented
- High-level `SJERhombus` class for easy access
- CLI tool for testing: `sje_test.py`
- Unit tests passing

### Phase 3: Test with Real Device - CURRENT
1. Pair SJE device with Mac via System Settings > Bluetooth
2. Run `python sje_test.py --scan` to find serial port
3. Run `python sje_test.py --port /dev/tty.XXX` to test communication
4. Verify register reads match expected values

### Phase 4: Home Assistant Integration
1. Create custom component for Home Assistant
2. Expose sensors: tank level, pump status, cycle counts, run times
3. Expose controls: HOA state (if writable)
4. Handle TrueNAS SCALE container Bluetooth passthrough
5. Package for HACS distribution

## Usage

### Quick Start
```bash
# Activate virtual environment
source venv/bin/activate

# Scan for serial ports
python sje_test.py --scan

# Connect to device (after Bluetooth pairing)
python sje_test.py --port /dev/tty.SJE-XXXX

# Debug mode (shows raw Modbus frames)
python sje_test.py --port /dev/tty.SJE-XXXX --debug

# Try different slave address if needed
python sje_test.py --port /dev/tty.SJE-XXXX --slave 2
```

### As a Library
```python
from sje_rhombus import SJERhombus

with SJERhombus("/dev/tty.SJE-XXXX") as device:
    level = device.read_current_level()
    status = device.read_pump_status()
    print(f"Level: {level}, Pump1: {status['pump1'].name}")
```

### Development
```bash
source venv/bin/activate
pip install -e ".[dev]"  # Install with dev dependencies
pytest tests/            # Run tests
```

## Development Notes

- **Transport**: Bluetooth Classic RFCOMM (appears as `/dev/tty.*` after pairing)
- **Protocol**: Modbus RTU - `[SlaveAddr:1][FuncCode:1][Data:N][CRC16:2]`
- **CRC**: Standard Modbus CRC16, polynomial 0xA001, little-endian
- **Slave address**: Default 0x01, configurable via register 64
- **Password**: Register 67 may be required for write operations
- **Baud rate**: 9600 (default)

## Quick Reference

### Key Modbus Registers (for Home Assistant)
| Modbus Reg | Address | Description |
|------------|---------|-------------|
| 16 | 40017 | **Current Level** (in configured units) |
| 20 | 40021 | Pump Status (P1 bits 0-1, P2 bits 2-3) |
| 22 | 40023 | HOA State (P1 bits 0-1, P2 bits 2-3) |
| 4-15 | 40005-40016 | Run times, cycle counts |
| 23-26 | 40024-40027 | Level setpoints (stop/start/override/alarm) |

### Modbus Function Codes
| Code | Function | Description |
|------|----------|-------------|
| 0x03 | ReadHoldReg | Read holding registers (main function) |
| 0x06 | WriteSingleReg | Write single register |

### Enum Values
- **HOA**: 0=Off, 1=Hand, 2=Auto
- **Status**: 0=Idle, 1=Running
- **Units**: 0=Inches, 1=CM, 2=Tenths

See `REGISTER_MAP.md` for complete register map and protocol details.
