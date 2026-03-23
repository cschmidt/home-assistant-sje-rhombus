# SJE Rhombus Septic Monitor for Home Assistant

A [Home Assistant](https://www.home-assistant.io/) custom integration for
[SJE Rhombus](https://www.sjerhombus.com/) septic system controllers with
Bluetooth. Communicates via BLE (Bluetooth Low Energy) using Modbus RTU over
Nordic UART Service, the same protocol used by the official EZ Connect Mobile
app.

---

## WARNING / DISCLAIMER

> **ALPHA SOFTWARE** -- This integration is in early development and has only
> been tested with a single device model.
>
> **Tested device:** EZ Series In-Site CL Simplex Demand/Timed Dose with
> Bluetooth. Other SJE Rhombus models may or may not work.
>
> **SAFETY WARNING:** This integration can control pump HOA (Hand-Off-Auto)
> state. Incorrect pump operation could cause sewage backup, property damage,
> or environmental contamination. **Use pump controls at your own risk.**
>
> This project is **not affiliated with, endorsed by, or supported by
> SJE Rhombus**. Use at your own risk.

---

## Features

### Sensors

- **Tank level** -- current water level in inches (measurement sensor with history/graphing)
- **Pump status** -- idle or running, for pumps 1 and 2
- **Pump HOA state** -- Off, Hand, or Auto (read-only sensor view)
- **Pump run time** -- total accumulated run time in hours
- **Pump cycle count** -- total number of pump cycles

### Diagnostic sensors (disabled by default)

- Stop level, Start level, Override level, Alarm level setpoints
- Device serial number and firmware version

### Controls

- **Pump HOA select** -- set pump 1 or pump 2 to Off, Hand, or Auto

### Configuration

- Configurable polling interval: 1, 2, 5 (default), or 10 minutes
- UI-based setup: scan for nearby devices, select one, enter PIN
- Options flow to change polling interval after setup

---

## Requirements

- **Home Assistant** 2024.1 or later
- **Bluetooth adapter** accessible to Home Assistant, or an **ESPHome Bluetooth
  Proxy** (recommended; see below)
- **SJE Rhombus EZ Series controller** with Bluetooth (tested with EZ Series
  In-Site CL)
- The 6-digit PIN for your controller (shown on the device label or in the EZ
  Connect Mobile app)

---

## Installation

### Manual installation

1. Copy the `custom_components/sje_rhombus` directory from this repository into
   your Home Assistant `custom_components` directory:

   ```
   <ha-config>/
     custom_components/
       sje_rhombus/
         __init__.py
         config_flow.py
         const.py
         coordinator.py
         manifest.json
         select.py
         sensor.py
         lib/
           ...
   ```

2. Restart Home Assistant.

### HACS (future)

HACS support is planned but not yet available. For now, use the manual
installation method above.

---

## Configuration

1. In Home Assistant, go to **Settings > Devices & Services > Add Integration**.
2. Search for **SJE Rhombus**.
3. The integration will scan for nearby BLE devices. Select your controller from
   the list.
4. Enter the 6-digit PIN for your controller.
5. The integration will verify the PIN by connecting to the device, then create
   all sensor and control entities.

To change the polling interval after setup, go to the integration's options
(gear icon on the integration card).

---

## ESPHome Bluetooth Proxy (recommended)

If your Home Assistant server does not have a Bluetooth adapter, or if the
septic controller is out of range, an
[ESPHome Bluetooth Proxy](https://esphome.io/components/bluetooth_proxy.html)
is the recommended solution. An ESP32 board running ESPHome acts as a BLE relay,
forwarding Bluetooth traffic to Home Assistant over Wi-Fi.

### Quick setup

1. Flash an ESP32 board (ESP32, ESP32-C3, ESP32-S3, or ESP32-C6) with
   ESPHome. A minimal configuration is included in `esphome/ble-proxy-garage.yaml`
   as a reference.

2. Create `esphome/secrets.yaml` with your Wi-Fi credentials (see
   `esphome/secrets.yaml.example`).

3. The key components in the ESPHome config are:

   ```yaml
   bluetooth_proxy:
     active: true

   esp32_ble_tracker:
   ```

4. Once the ESP32 is online and adopted in Home Assistant, BLE devices in range
   of the ESP32 will automatically appear in Home Assistant's Bluetooth
   integration, and this integration will use them transparently.

Place the ESP32 within Bluetooth range of the septic controller (typically
within 30 feet / 10 meters, though walls and obstacles reduce range).

---

## Known Limitations

- **Single device model tested.** Only verified with the EZ Series In-Site CL
  Simplex Demand/Timed Dose. Other SJE Rhombus models may use different
  register maps or protocols.
- **No persistent BLE connection.** Each poll cycle connects, authenticates,
  reads data, and disconnects. This is by design (the device times out idle
  connections after ~10 seconds).
- **Pump 2 sensors are always created.** On simplex (single-pump) systems,
  pump 2 entities will show as unavailable. They can be disabled in the entity
  registry.
- **Timed pump run service not yet implemented.** The `run_pump` service
  (run a pump for a specified duration, then return to Auto) is planned but not
  yet available.
- **BLE range.** Bluetooth range is limited. An ESPHome Bluetooth Proxy placed
  near the controller is strongly recommended for reliability.
- **PIN is stored in Home Assistant config.** The 6-digit controller PIN is
  stored in the Home Assistant config entry. Protect your Home Assistant
  instance accordingly.

---

## Development

### Environment setup

```bash
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

### Running tests

```bash
pytest tests/
```

### Standalone CLI (for protocol testing)

The bundled communication library can be used independently of Home Assistant:

```bash
# Scan for nearby devices
python -m sje_rhombus.cli --scan

# Connect and read all registers
python -m sje_rhombus.cli --address <BLE-ADDRESS> --pin <PIN>

# Debug mode
python -m sje_rhombus.cli --address <BLE-ADDRESS> --pin <PIN> --debug
```

### Project structure

```
custom_components/sje_rhombus/   Home Assistant integration
src/sje_rhombus/                 Standalone BLE communication library
esphome/                         Example ESPHome BLE proxy config
tests/                           Unit tests
```

---

## Contributing

Contributions are welcome. If you have a different SJE Rhombus controller model
and are willing to help test, please open an issue with your device model and
any observations about compatibility.

When submitting changes:

1. Fork the repository and create a feature branch.
2. Ensure existing tests pass (`pytest tests/`).
3. Follow the existing code style.
4. Open a pull request with a clear description of the change.

---

## License

MIT License. See [LICENSE](LICENSE) for details.

Copyright 2026 Carl Schmidt
