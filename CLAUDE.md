# SJE Rhombus Home Assistant Integration

## Project Goal

Build a Home Assistant custom integration for SJE Rhombus septic monitoring systems, enabling:
- Real-time monitoring of tank level and pump status
- Control of pump HOA (Hand-Off-Auto) state
- Automated alerts for high water, pump failures, etc.
- Community distribution via HACS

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
1. Send: `P` + 6-digit PIN as ASCII (e.g., `P<YOUR-PIN>` = 7 bytes)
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
device = SJERhombus(devices[0]['address'], pin="<YOUR-PIN>")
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
├── CLAUDE.md                     # Project overview and requirements
├── REGISTER_MAP.md               # Complete Modbus register map
├── pyproject.toml                # Python package config
├── venv/                         # Python virtual environment
│
├── src/sje_rhombus/              # Communication library
│   ├── __init__.py               # Package exports
│   ├── ble.py                    # BLE transport (Nordic UART Service)
│   ├── cli.py                    # Command-line interface
│   ├── device.py                 # High-level SJERhombus class
│   ├── enums.py                  # PumpStatus, PumpHOA, Units, etc.
│   ├── modbus.py                 # CRC16 utilities
│   └── registers.py              # Register definitions
│
├── custom_components/            # Home Assistant integration (TODO)
│   └── sje_rhombus/
│       ├── __init__.py
│       ├── manifest.json
│       ├── config_flow.py
│       ├── coordinator.py
│       ├── sensor.py
│       └── select.py
│
├── tests/                        # Unit tests
│
└── data/                         # Reference data (gitignored)
    └── btsnoop_hci.log           # Bluetooth capture from reverse engineering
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

## Project Phases

### Phase 1: Protocol Reverse Engineering ✅ COMPLETE
- Decompiled Android app (EZ Connect Mobile)
- Documented register map (see REGISTER_MAP.md)
- Confirmed CRC algorithm and packet format

### Phase 2: Communication Library ✅ COMPLETE
- Discovered BLE NUS transport (not RFCOMM as app code suggested)
- Python library using bleak
- PIN authentication working
- All registers readable, values match app

### Phase 3: Library Polish ✅ COMPLETE
- Fixed pump status bitmask parsing
- Clean API for reading all device data

### Phase 4: Home Assistant Integration ← CURRENT
See detailed requirements below.

---

## Home Assistant Integration Requirements

### Sensors (Read-Only)

| Entity | Type | Description |
|--------|------|-------------|
| `sensor.tank_level` | Measurement | Current water level in inches |
| `sensor.pump_1_status` | Enum | idle / running |
| `sensor.pump_2_status` | Enum | idle / running |
| `sensor.pump_1_hoa` | Enum | off / hand / auto |
| `sensor.pump_2_hoa` | Enum | off / hand / auto |
| `sensor.pump_1_run_time` | Duration | Total run time (hours:minutes) |
| `sensor.pump_2_run_time` | Duration | Total run time (hours:minutes) |
| `sensor.pump_1_cycles` | Counter | Total cycle count |
| `sensor.pump_2_cycles` | Counter | Total cycle count |

**Diagnostic sensors** (disabled by default):
- Stop level, Start level, Override level, Alarm level setpoints
- Device serial number, firmware version

### Controls

| Entity | Type | Description |
|--------|------|-------------|
| `select.pump_1_hoa` | Select | Set HOA to Off / Hand / Auto |
| `select.pump_2_hoa` | Select | Set HOA to Off / Hand / Auto |

### Services

| Service | Parameters | Description |
|---------|------------|-------------|
| `sje_rhombus.run_pump` | pump (1/2), duration (minutes) | Run pump in HAND mode for specified duration, then return to AUTO |

### Configuration

- **Polling interval**: 5 minutes (configurable)
- **Config flow**: UI-based setup (scan for devices, enter PIN)
- **Single device**: Design for one controller per integration instance

### Potential Automations (for user documentation)

- **High water alert**: Notify when level exceeds alarm setpoint
- **Pump failure detection**: Alert if pump runs but level doesn't drop
- **Excessive runtime**: Alert if pump runs longer than threshold
- **Usage tracking**: Graph water level to see shower/laundry impact

---

## Current Tasks

1. [x] **Test write functionality** - Verify HOA register is writable ✓
2. [x] **Add write support to library** - `device.write_hoa(pump, state)` ✓
3. [x] **Create HA integration scaffold** - config flow, coordinator, entities ✓
4. [x] **Implement sensors** - All read-only entities ✓
5. [x] **Implement controls** - HOA select entities ✓
6. [ ] **Add timed run service** - `run_pump` with duration
7. [ ] **Testing on TrueNAS SCALE** - Bluetooth passthrough to HA container
8. [ ] **HACS packaging** - hacs.json, proper structure, documentation

## Development Workflow

### Environment Setup

```bash
source venv/bin/activate
pip install -e ".[dev]"  # Install with dev dependencies
pytest tests/            # Run tests
```

### Working Process

1. **Update docs first** - Keep CLAUDE.md and task list current
2. **One feature at a time** - Complete and test before moving on
3. **Commit frequently** - Small, focused commits with clear messages
4. **Test with real device** - Verify changes work before committing

### Testing with Device

```bash
# Quick scan
python -m sje_rhombus.cli --scan

# Full read test
python -m sje_rhombus.cli -a <ADDRESS> -p <PIN>

# Debug mode for protocol issues
python -m sje_rhombus.cli -a <ADDRESS> -p <PIN> --debug
```

## Technical Notes

### BLE Behavior
- Device appears as both Classic BT and BLE, but only responds over BLE
- BLE address on macOS is a UUID, on Linux/Windows it's a MAC address
- Device times out after ~10 seconds if not authenticated
- Each poll cycle: connect → authenticate → read → disconnect

### Data Interpretation
- Run times are stored in minutes (convert to hours:minutes for display)
- Level values depend on configured units (register 41): 0=inches, 1=cm, 2=tenths of inches
- Pump status is a bitmask: bit 0 = pump 1, bit 1 = pump 2
- HOA state: 0=Off, 1=Hand, 2=Auto

### Home Assistant Considerations
- Need to handle BLE reconnection on each poll (no persistent connection)
- TrueNAS SCALE: Bluetooth adapter must be passed through to HA container
- Use DataUpdateCoordinator for polling (standard HA pattern)
- bleak works in HA's async environment
