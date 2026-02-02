# SJE Rhombus EZ Series Modbus Register Map

Extracted from decompiled `EzConnectMobile_Droid.dll` on 2026-01-29.

## Modbus Protocol Details

- **CRC**: Standard Modbus CRC16 polynomial `0xA001` (confirmed in code)
- **Slave Address**: Configurable via `ModBusAddr` setting (register 40048)
- **Byte Order**: Big-endian (standard Modbus)

## Register Address Conventions

The app uses "Modicon" style addressing:
- `40001-49999` = Holding Registers (Function 0x03 read, 0x06/0x10 write)
- `10001-19999` = Input Registers (Function 0x04 read-only)
- `1-9999` = Coils (Function 0x01 read, 0x05 write)

**Actual Modbus register = Address - 40001 (for holding) or - 10001 (for input) or - 1 (for coils)**

## Complete Register Map

| Index | SettingIdEnum | Address | Modbus Reg | Regs | Bytes | Description |
|-------|---------------|---------|------------|------|-------|-------------|
| 0 | ProductID | 40001 | 0 | 1 | 2 | Product identifier |
| 1 | SerialNumber | 40002 | 1 | 2 | 4 | Device serial number (32-bit) |
| 2 | RevisionNbr | 40004 | 3 | 1 | 2 | Firmware revision |
| 3 | CurrentData | 40005 | 4 | 19 | 14 | Current data block |
| 4 | Pump1RunMinutes | 40005 | 4 | 2 | 4 | Pump 1 run time (minutes) |
| 5 | Pump2RunMinutes | 40007 | 6 | 2 | 4 | Pump 2 run time (minutes) |
| 6 | Pump1CycleCount | 40009 | 8 | 2 | 4 | Pump 1 cycle count |
| 7 | Pump2CycleCount | 40011 | 10 | 2 | 4 | Pump 2 cycle count |
| 8 | AlarmCount | 40013 | 12 | 2 | 4 | Total alarm count |
| 9 | OverrideCount | 40015 | 14 | 2 | 4 | Override event count |
| 10 | CLevelFreq | 40017 | 16 | 1 | 2 | **Current level** (capacitive sensor freq) |
| 11 | CLevelErrorCount | 40018 | 17 | 1 | 2 | Level sensor error count |
| 12 | PORCount | 40019 | 18 | 1 | 2 | Power-on reset count |
| 13 | NonPORCount | 40020 | 19 | 1 | 2 | Non-POR reset count |
| 14 | Pump1Status | 40021 | 20 | 1 | 2 | Pump 1 status (0=Idle, 1=Running) |
| 15 | Pump2Status | 40021 | 20 | 1 | 2 | Pump 2 status (same register, different bits) |
| 16 | OperatingMode | 40022 | 21 | 1 | 2 | Operating mode |
| 17 | Pump1HOA | 40023 | 22 | 1 | 2 | Pump 1 HOA (0=Off, 1=Hand, 2=Auto) |
| 18 | Pump2HOA | 40023 | 22 | 1 | 2 | Pump 2 HOA (same register, upper nibble) |
| 19 | StopLevel | 40024 | 23 | 1 | 2 | Stop/Redundant Off level setpoint |
| 20 | StartLevel | 40025 | 24 | 1 | 2 | Start/Timer Enable level setpoint |
| 21 | OverrideLevel | 40026 | 25 | 1 | 2 | Override/Lag level setpoint |
| 22 | AlarmLevel | 40027 | 26 | 1 | 2 | Alarm level setpoint |
| 23 | PumpConfig | 40028 | 27 | 1 | 2 | Pump config (0=Simplex, 1=Duplex) |
| 24 | Dosing | 40029 | 28 | 1 | 2 | Dosing mode (0=Demand, 1=Timed) |
| 25 | PumpDirection | 40030 | 29 | 1 | 2 | Pump direction (0=Down, 1=Up) |
| 26 | PumpSequence | 40031 | 30 | 1 | 2 | Pump sequence (0=Alt, 1=2-1, 2=1-2) |
| 27 | TimeDoseOnTime | 40032 | 31 | 2 | 4 | Timed dose ON interval (seconds) |
| 28 | TimeDoseOffTime | 40034 | 33 | 2 | 4 | Timed dose OFF interval (seconds) |
| 29 | OverrideTDOnTime | 40036 | 35 | 2 | 4 | Override timed dose ON (seconds) |
| 30 | OverrideTDOffTime | 40038 | 37 | 2 | 4 | Override timed dose OFF (seconds) |
| 31 | MaxLevel | 40040 | 39 | 1 | 2 | Level transducer max range |
| 32 | SensorUnits | 40042 | 41 | 1 | 2 | Units (0=Inches, 1=CM, 2=Tenths) |
| 33 | CurrentDateTime | 40043 | 42 | 2 | 4 | Device date/time (packed format) |
| 51 | ModBusAddr | 40065 | 64 | 1 | 2 | Modbus slave address |
| 52 | BaudRate | 40066 | 65 | 1 | 2 | Baud rate setting |
| 53 | MessageResponseDelay | 40067 | 66 | 1 | 2 | Response delay (ms) |
| 54 | ModbusPassword | 40068 | 67 | 1 | 2 | Password for write access |
| 59 | ReadEvent | 49000 | 8999 | 1 | 2 | Event log read trigger |
| 60 | (Coil 1) | 1 | 0 | 1 | 2 | Coil 1 |
| 61 | (Coil 2) | 2 | 1 | 1 | 2 | Coil 2 |
| 62 | (Coil 3) | 3 | 2 | 1 | 2 | Coil 3 |
| 63 | (Input 1) | 10001 | 0 | 1 | 2 | Input status 1 |
| 64 | (Input 2) | 10002 | 1 | 1 | 2 | Input status 2 |
| 65 | OpRange | 40041 | 40 | 1 | 2 | Operating range (gauge max) |

## Key Registers for Home Assistant

### Read-Only Status (poll these regularly)
| Register | Modbus Addr | Description | Data Type |
|----------|-------------|-------------|-----------|
| 40017 | 16 | Current Level | uint16 (in configured units) |
| 40021 | 20 | Pump Status | uint16 (bits: P1 low nibble, P2 high nibble) |
| 40023 | 22 | HOA State | uint16 (bits: P1 low nibble, P2 high nibble) |
| 40005-40016 | 4-15 | Run times, cycle counts | uint32 pairs |

### Writable Settings
| Register | Modbus Addr | Description | Data Type |
|----------|-------------|-------------|-----------|
| 40024 | 23 | Stop Level | uint16 |
| 40025 | 24 | Start Level | uint16 |
| 40026 | 25 | Override Level | uint16 |
| 40027 | 26 | Alarm Level | uint16 |
| 40023 | 22 | HOA State | uint16 (may require password) |

## Enum Values

### PumpStatusEnum (register 40021)
- `0` = Idle
- `1` = Running

### PumpHoaEnum (register 40023)
- `0` = Off
- `1` = Hand (manual)
- `2` = Auto

### UnitsOfMeasureEnum (register 40042)
- `0` = Inches
- `1` = Centimeters
- `2` = Tenths of Inches

### PumpConfigurationEnum (register 40028)
- `0` = Simplex (single pump)
- `1` = Duplex (dual pump)

### PumpingOperationEnum (register 40029)
- `0` = Demand Dose
- `1` = Timed Dose

### PumpingDirectionEnum (register 40030)
- `0` = Down (pump down)
- `1` = Up (pump up)

### PumpSequenceEnum (register 40031)
- `0` = Alternate
- `1` = 2-1 (Pump 2 leads)
- `2` = 1-2 (Pump 1 leads)

### LevelTransmitterEnum (register 40040)
- `0` = LT_40 (40 inch range)
- `1` = LT_100 (100 inch range)

## DateTime Format

The device uses a packed 32-bit datetime format in registers 40043-40044:

```
Year (6 bits) | Day (5 bits) | Hour (5 bits) | Month (4 bits) | Minute (6 bits) | Second (6 bits)
```

Decode:
```python
year = (value // 67108864) + 2000
day = (value % 67108864) // 2097152
hour = (value % 2097152) // 65536
month = (value % 65536) // 4096
minute = (value % 4096) // 64
second = value % 64
```

## Example Modbus Commands

### Read Current Level (register 40017 = Modbus 16)
```
TX: [SlaveAddr] [03] [00] [10] [00] [01] [CRC-Lo] [CRC-Hi]
RX: [SlaveAddr] [03] [02] [Level-Hi] [Level-Lo] [CRC-Lo] [CRC-Hi]
```

### Read Status Block (registers 40005-40023, 19 registers)
```
TX: [SlaveAddr] [03] [00] [04] [00] [13] [CRC-Lo] [CRC-Hi]
```

### Write HOA State (register 40023 = Modbus 22)

**Important:** Device only supports function 0x10 (Write Multiple Registers), not 0x06.

```
TX: [SlaveAddr] [10] [00] [16] [00] [01] [02] [Value-Hi] [Value-Lo] [CRC-Lo] [CRC-Hi]
RX: [SlaveAddr] [10] [00] [16] [00] [01] [CRC-Lo] [CRC-Hi]
```

## Notes

1. **HOA register encoding**: For duplex systems, Pump1 HOA is in bits 0-1, Pump2 HOA is in bits 2-3 (value = P1HOA + P2HOA*4)

2. **Password protection**: Writing to certain registers may require sending the ModbusPassword first

3. **Bluetooth connection**: Use RFCOMM SPP profile (not BLE). The app uses `CreateRfcommSocketToServiceRecord`

4. **Default slave address**: Likely 1, but configurable via register 40065
