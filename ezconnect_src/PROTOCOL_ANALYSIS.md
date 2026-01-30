# EZI Connect Protocol Analysis

**App**: EZI Connect by SJE Rhombus
**Purpose**: Septic system monitor communication
**Analysis Date**: 2025-01-15
**Status**: Partial - needs .NET decompilation for complete register map

---

## Transport Layer

**Protocol**: Modbus RTU over Bluetooth Classic RFCOMM (NOT BLE Nordic UART Service)

The app uses `CreateRfcommSocketToServiceRecord` for classic Bluetooth serial communication, not BLE GATT. The Nordic UART Service UUIDs mentioned may be used by the device firmware but the Android app connects via RFCOMM SPP.

**Key Classes**:
- `CommManager` - Communication management
- `CommLock` - Thread synchronization for serial access

---

## Modbus Functions Identified

### Read Operations

| Method | Modbus Function | Description |
|--------|-----------------|-------------|
| `ReadCoil` | 0x01 | Read coil status (discrete outputs) |
| `ReadInputStatus` | 0x02 | Read discrete inputs |
| `ReadHoldReg` | 0x03 | Read holding registers |
| `ReadInputReg` | 0x04 | Read input registers |
| `ReadEEPROM` | Custom | Read non-volatile configuration |
| `ReadAll` | Batch | Read multiple register ranges |

### Write Operations

| Method | Modbus Function | Description |
|--------|-----------------|-------------|
| `ForceCoil` | 0x05 | Write single coil |
| `WritePin` | Custom | GPIO/relay control |

---

## Packet Handling

### Encoding/Decoding Methods

- `CalcCRC` - CRC16 checksum calculation (likely standard Modbus CRC16 polynomial 0xA001)
- `EncodePacket` - Wraps data in Modbus RTU frame
- `DecodeReadPacket` - Parses Modbus response frames
- `doMoveParamToByteStream` - Builds command byte arrays
- `doWrite` - Sends command to device
- `ParseBytes` / `GetValueFromByteArray` - Extract values from response

### Standard Modbus RTU Frame Format

```
[Slave Address: 1 byte] [Function Code: 1 byte] [Data: N bytes] [CRC-Lo: 1 byte] [CRC-Hi: 1 byte]
```

---

## Device Parameters

### Pump HOA (Hand-Off-Auto) States

| Value | Meaning |
|-------|---------|
| OFF | Pump disabled |
| HAND | Manual operation |
| AUTO | Automatic based on level |

### Pump Configuration

| Setting | Options |
|---------|---------|
| Pump Config | Simplex, Duplex |
| Pump Sequence | Alternate, 2-1, 1-2 |
| Pumping Direction | Up, Down |
| Pumping Operation | Demand Dose, Timed Dose |

### Level Sensor Settings

| Setting | Options |
|---------|---------|
| Level Transducer Range | 40, 100 (inches) |
| Level Units | Inches, Centimeters, Tenths of Inches |

### Numeric Parameters (Register Values)

- `Alarm_Setpoint` - Alarm level threshold
- `Override_Level` - Override setpoint
- `Start_Level` - Timer enable level
- `Stop_Level` - Redundant off level
- `Timed_Dose_On` / `Timed_Dose_Off` - Dosing timer settings
- `Timed_Dose_Override_On` / `Timed_Dose_Override_Off` - Override timer settings
- `Pump1_Run_Time` / `Pump2_Run_Time` - Total run time (hh:mm)
- `Pump1_Cycle_Count` / `Pump2_Cycle_Count` - Total pump cycles
- `CLevelFreq` - Capacitive level sensor frequency
- `CLevelErrorCount` - Level sensor error count

### Device Identification

- `ModBusAddr` - Configurable Modbus slave address
- `ModbusPassword` - Access control (authentication)
- `SerialNumber` - Device serial
- `ProductID` - Product identifier
- `ControlBoardId` - Hardware revision
- `FirmwareRelease` / `SoftwareRelease` - Version info

---

## Communication Loop

The app uses a polling architecture:

```
UpdateThread() {
    while (_readLoopToggle) {
        ReadAll()  // Read all status registers
        sleep(READ_BLUETOOTH_SLEEP_INTERVAL)
    }
}
```

**Packet Statistics Tracked**:
- `_packetSentCount`
- `_packetSucceededCount`
- `_packetFailedCount`
- `_packetPercent` (success rate)

---

## Enums from Code Analysis

### SettingIdEnum (partial)

```
Pump1HOA
Pump2HOA
ProductID
ModbusPassword
ModBusAddr
PumpSequence
PumpConfig
AlarmLevel
OverrideLevel
StartLevel
StopLevel
TimeDoseOnTime
TimeDoseOffTime
SensorUnits
LevelTransmitter (range)
Pump1RunTime
Pump2RunTime
Pump1CycleCount
Pump2CycleCount
CLevelFreq
CLevelErrorCount
```

### PumpStatusEnum

```
Idle
Running
```

### LevelTransmitterEnum

```
LT_40 (40 inch range)
LT_100 (100 inch range)
```

---

## Source Files

### Primary DLLs (Xamarin.Android / .NET)

| File | Size | Contents |
|------|------|----------|
| `EzConnectMobile_Base.dll` | 18 KB | Data models, enums, protocol helpers |
| `EzConnectMobile_Droid.dll` | 81 KB | Android UI, BLE communication, main logic |

### Resource Files

| File | Contents |
|------|----------|
| `res/values/strings.xml` | UI labels for all parameters |
| `res/values/arrays.xml` | Enum value arrays (HOA states, units, etc.) |
| `AndroidManifest.xml` | Permissions: BLUETOOTH, BLUETOOTH_ADMIN |

### Captured Traffic

| File | Contents |
|------|----------|
| `FS/data/misc/bluetooth/logs/btsnoop_hci.log` | BTSnoop v1 HCI capture (188 packets) |

---

## TODO: Further Analysis Needed

1. **Decompile .NET DLLs** - Use ilspy/dnSpy to extract:
   - Exact Modbus register addresses
   - CRC implementation details
   - Authentication/handshake sequence
   - `ModbusPassword` usage

2. **Analyze btsnoop log** - Extract RFCOMM data payloads to see actual Modbus frames

3. **Identify register map** - Map SettingIdEnum values to actual Modbus register addresses

4. **Verify slave address** - Likely 0x01 or 0x02, but needs confirmation

---

## Tools for Continued Analysis

```bash
# Decompile .NET DLLs
ilspycmd EzConnectMobile_Base.dll -o ./decompiled/
# or use dnSpy GUI on Windows

# Analyze btsnoop with Wireshark
wireshark btsnoop_hci.log
# Filter: btrfcomm

# Extract strings with more context
strings -n 8 EzConnectMobile_Droid.dll | grep -i modbus
```

---

## References

- [Modbus RTU Specification](https://modbus.org/specs.php)
- [Nordic UART Service](https://developer.nordicsemi.com/nRF_Connect_SDK/doc/latest/nrf/libraries/bluetooth_services/services/nus.html)
- [Android Bluetooth RFCOMM](https://developer.android.com/guide/topics/connectivity/bluetooth)
