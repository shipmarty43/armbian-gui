# CyberDeck Interface v3.0

**Mobile Security Research Platform for Orange Pi / Raspberry Pi**

A modular, terminal-based interface for wireless protocol research, NFC/RFID analysis, SDR experimentation, and WiFi security testing.

**License notice:** This revision uses a [custom license](LICENSE) that does not
grant permission to run, execute, or use the software, even for lawful purposes.
The technical installation and usage examples below do not grant such permission.

---

## Verification status

Experimental: see [implementation and verification status](IMPLEMENTATION_STATUS.md).
Host tests do not establish device compatibility or working RF protocols. For a
new image, `config/opi-zero2w-minimal.yaml` loads only the system module.
`python3 core/main.py --config opi-zero2w-minimal.yaml --check-config` checks the
profile without initializing hardware. Existing `main.yaml` wiring examples
contain conflicts when all peripherals are enabled together; validation reports
the affected modules instead of opening conflicting devices.

On Orange Pi Zero 2W, **System Tools → GPIO header** shows the kernel
owner and direction for each GPIO. Select a row to refresh its status. This
optional page uses the same `wiringpi-zero2w` package and native library as
the configurator. Install the wheel in the interpreter that runs this TUI.
[Python package and board tests](https://github.com/shipmarty43/WiringPi/tree/codex/h618-support/python)

### Шины и контакты (Zero 2W / Zero 3W)

Open **System Tools → Шины и контакты** or **Шины и контакты** on the Web
dashboard (`/buses`). The pin map lists physical header numbers, SoC pads and
the owners in the live and next-boot Device Trees. Live GPIO consumers appear
when Linux grants read access to gpiochip line information. In the Web UI,
**Все сигнальные выводы** expands the map to all 28 signal pins.

Choose an SPI, I²C, UART or PWM route to see each affected pin and its old
and proposed owners. Conflicts show both signals and block saving. For example,
UART2 PI hardware flow control requires the DFR0528 I²C pins 3 and 5.
The panel also protects the declared clients of an I²C bus during rerouting.
Save stages the selection for the next boot. **Откатить последнее изменение**
restores the preceding boot configuration in one action. UART0 appears in the
map; its console and GNSS settings stay in their dedicated menus.

On Zero 2W, select **UART2 · RTS/CTS · 15/22/5/3** while I²C0 and I²C1
own the PI pads. The conflict screen offers a combined preview. TX/RX take
pins 15/22 and RTS/CTS take 5/3. One save selects UART2 for the next boot.
One undo restores both buses and their clock selections. With the DFR0528
overlay active, the preview identifies the UPS on I²C1 and blocks the entire
change. The same controls are available in the native BUS002 menu.

To return directly from UART2, select **UART → Отключить UART2 RTS/CTS и
включить I²C0 и I²C1 на PI**. The preview lists both SCL frequencies. One
save selects SCL/SDA on 15/22 for I²C0 and 5/3 for I²C1. BUS002 records each
explicit PI clock selection when handing the pins to another route and
reactivates it when enabling the bus. The current boot environment carries
these selections independently of the undo journal. Older configurations
without saved clock selections use the board DT defaults.

For the shared Zero 2W SPI1 profile, select **SX1262 + CC1101 + nRF24**
with I²C3 and I²C4 routed to PH. The combined preview includes nRF24 CE
on pin 18, CS2 on 24, CLK on 23 and MOSI on 19. Saving restores the parked
SPI clock requests for CC1101 (CS1) and nRF24 (CS2). One undo restores both
I²C routes and returns the CS1/CS2 clock selections to the saved pool.

To go in the opposite direction from an installed three-device profile, select
**SPI1 → Отключить общий SPI1 и включить I²C3 и I²C4 на PH**. Preview and
save once. This uses the current boot configuration even on a fresh install
with an empty journal. CS1/CS2 clock overrides appear as saved values while
the I²C buses own PH4–PH7. Selecting the three-device profile again reapplies
them.

Start the Zero 3W terminal UI with `./cyberdeck --config opi-zero3w-minimal.yaml`.
This profile loads System Tools. On the Zero 3W the panel reads the A733 live tree and the selected vendor
Armbian DTB. Each signal pin lists its supported routes alongside the live and
next-boot owners, including pins that are currently free. It covers SPI2 with independently selectable CS1–CS3, SPI3 with
two chip selects, I²C0–3, UART2/6/7 and the eight PWM channels routed to the
header. Camera MCLK uses pin 24, and the vendor test device uses pin 35.
When several configured owners occupy the requested pins, the conflict screen
offers one preview naming every owner to release. For example, choose **SPI3**
with VIN, I²C2 and I²C3 enabled. One save moves camera MCLK0 (24) to CS0,
I²C2 SCL/SDA (23/19) to CLK/MOSI and I²C3 SCL/SDA (21/26) to MISO/CS1.
An unknown owner or a peripheral on either I²C bus blocks the combined save.
The preview shows each bus's saved clock independently (100 or 400 kHz).
From **SPI**, select **Отключить SPI3, вернуть камеру** to restore the camera
and the previously released buses at their own rates in one save, even with
an empty journal. A previous two-owner setup restores just VIN and I²C2.
Legacy SPI3 configurations without any saved rates restore VIN and I²C2 at
400 kHz.
Individual camera and pin-test actions are also available under **Резервы**.
The debug UART remains visible on 8/10. Every route change takes effect at the
next boot. Use **Откатить последнее изменение** to restore the saved selection.

On Zero 3W, **MIPI LCD** selects the Waveshare SKU 16239 profile (800×480)
on the dedicated DSI1/TWI12 connector. Install the matching ARM64 companion
package along with the configurator. The panel shows the live and pending DT
profiles. The physical adapter and panel still require a bench test.
[Driver package and connector notes](https://github.com/shipmarty43/configng/tree/codex/display-controls/hardware/waveshare-16239)

Install the companion configng build containing `opi-bus-profile`. Web
authentication accepts the existing `viewer` account with `OPI_WEB_TOKEN`.
To enable saving and undo, set a distinct `OPI_WEB_OPERATOR_TOKEN` in the Web
service environment and sign in as `operator`. Keep the Web process unprivileged.
For the standalone `armbian-config-zero2w` package on either board, grant only its root-owned helper to the
service or TUI account through sudoers, replacing `opi-ui` with that account:

```sudoers
opi-ui ALL=(root) NOPASSWD: /opt/armbian-config-zero2w/bin/opi-bus-profile
```

For a standard configng installation the helper path is
`/usr/bin/opi-bus-profile`. The helper accepts fixed profile operations and
checks the preview token before writing. No configuration paths are accepted
from the Web client. The viewer can inspect profiles and preview changes.

## Modules in the source tree

### Experimental modules (hardware validation pending)
- **Sub-GHz (CC1101)**: SPI/FIFO driver and analysis UI; arbitrary RAW pulse capture and replay fidelity unverified
- **NFC/RFID (PN532)**: Driver and card-operation menus; protocol/device coverage unverified
- **WiFi Security**: 6 attack scenarios with hcxtools, wardriving with GPS
- **LoRa (SX1262)**: [Waveshare 433/470M GPIO/SPI profile and board tests](docs/hardware/SX1262.md). Direct LoRa and optional experimental local mesh.
- **SDR Analysis**: HackRF One and RTL-SDR support
- **BadUSB**: USB Gadget HID keyboard emulation
- **GPS Tracking**: Geolocation and wardriving maps

### Architecture
- **Modular Plugin System**: Dynamic module loading with priority-based initialization
- **Vim-Style Interface**: urwid TUI with keyboard navigation and mouse input; physical touchscreen testing pending
- **Event Bus**: Pub/sub system for inter-module communication
- **System Monitoring**: DFR0528 UPS MCU, temperature, WiFi/LTE status
- **Session Logging**: Application and module logs
- **Lightweight**: Pure Python with venv, no heavy dependencies

---

## 📋 Requirements

### Hardware
- **Orange Pi Zero 2W** or **Orange Pi 3**
- Optional peripherals:
  - PN532 NFC/RFID module (I2C/SPI)
  - CC1101 Sub-GHz transceiver (SPI)
  - SX1262 LoRa module (SPI)
  - DFR0528 UPS board (I2C MCU at 0x10; contains a MAX17043)
  - GPS module (UART)
  - 2x WiFi adapters with monitor mode (e.g., RTL8812AU, MT7612U)
  - HackRF One or RTL-SDR (USB)
  - Proxmark3 V5.0 (USB)

### Software
- **OS**: Armbian; exact image/device compatibility must be tested
- **Python**: 3.11+
- **pip** and **venv**: For environment management

---

## 🛠️ Installation

### Quick Start

```bash
# Clone the repository
git clone https://github.com/shipmarty43/armbian-gui.git
cd armbian-gui

# Run installation script
bash install.sh

# Launch the application
./cyberdeck

# For hardware access (GPIO/SPI/I2C), run as root:
sudo ./cyberdeck
```

### Running with Hardware Access

For full access to GPIO, SPI, I2C, and other hardware interfaces:

```bash
# Option 1: Run with sudo (recommended)
sudo ./cyberdeck

# Option 2: Install as root
sudo bash install.sh
sudo ./cyberdeck

# Option 3: Add user to hardware groups
sudo usermod -a -G gpio,spi,i2c,dialout $USER
# Then logout and login again
./cyberdeck
```

See [docs/ROOT_USAGE.md](docs/ROOT_USAGE.md) for detailed information.

### Manual Installation

```bash
# Install Python 3.11 and dependencies (if not installed)
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip

# Create virtual environment
python3.11 -m venv venv

# Activate environment
source venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Run the application
python core/main.py
```

---

## 📖 Usage

### Basic Navigation

**Keyboard:**
```
j/k or ↑/↓  - Navigate menu
h/← or ESC  - Go back
l/→ or Enter - Select item
g/G         - Jump to top/bottom
q           - Quit
?           - Help
:           - Command mode
```

**Mouse/Touchscreen:**
- Click/tap on buttons to activate
- Scroll with mouse wheel or touch gestures
- Full touchscreen support for portable use

### Main Menu

```
[1] Sub-GHz Analyzer    - 433MHz signal capture/replay
[2] NFC Tools          - Mifare card operations
[3] WiFi Security      - Network pentesting
[4] System Tools       - System utilities
[S] Settings          - Configuration
[?] Help              - Documentation
```

### Module-Specific Keys

**Sub-GHz Module:**
- `r` - Record signal
- `p` - Replay signal
- `s` - Stop
- `a` - Analyze

**NFC Module:**
- `r` - Read card
- `e` - Emulate
- `s` - Save dump
- `a` - Bruteforce attack

**WiFi Module:**
- `1-6` - Select attack scenario
- `s` - Start capture
- `x` - Stop
- `e` - Export results

---

## 📁 Project Structure

```
cyberdeck-interface/
├── core/                   # Core system
│   ├── main.py            # Entry point
│   ├── base_module.py     # Module API
│   ├── module_loader.py   # Dynamic module loader
│   ├── config_loader.py   # YAML config parser
│   ├── event_bus.py       # Event system
│   ├── logger.py          # Logging system
│   ├── ui_manager.py      # urwid UI framework
│   ├── battery_monitor.py # Battery monitoring
│   ├── thermal_monitor.py # Temperature monitoring
│   └── network_monitor.py # Network monitoring
│
├── modules/               # Plugins
│   ├── subghz/           # Sub-GHz module
│   ├── nfc/              # NFC module
│   ├── wifi/             # WiFi module
│   └── system/           # System utilities
│
├── config/               # Configuration
│   ├── main.yaml         # Main config
│   └── keybindings.yaml  # Hotkeys
│
├── logs/                 # Session logs
├── maps/                 # Wardriving maps
├── scripts/              # Macros
├── docs/                 # Documentation
├── tests/                # Tests
│
├── install.sh            # Installation script
├── requirements.txt      # Python dependencies
├── cyberdeck             # Launcher script
└── README.md             # This file
```

---

## ⚙️ Configuration

Edit `config/main.yaml` to configure:

```yaml
hardware:
  battery:
    enabled: true
    i2c_bus: 1
    i2c_address: 0x36

  nfc:
    enabled: true
    interface: "pn532_i2c"
    i2c_address: 0x24

  subghz:
    enabled: true
    spi_bus: 0
    default_freq: 433.92

modules:
  autoload:
    - "subghz"
    - "nfc"
    - "wifi"
    - "system"
```

---

## 🔌 Module Development

Create custom modules by extending `BaseModule`:

```python
from core.base_module import BaseModule

class MyModule(BaseModule):
    def __init__(self):
        super().__init__(
            name="My Module",
            version="1.0.0",
            priority=5
        )

    def get_menu_items(self):
        return [
            ("Action 1", self.action1),
            ("Action 2", self.action2),
        ]

    def action1(self):
        self.show_message("Action 1", "Executed!")
```

See `docs/MODULE_API.md` for complete API documentation.

---

## 📊 WiFi Attack Scenarios

### Scenario 1: Passive Monitor
- Passive handshake capture
- PMKID extraction
- No active attacks

### Scenario 2: Active Handshake Capture
- Deauthentication attacks
- WPA/WPA2 handshake capture
- Hashcat export

### Scenario 3: Dual Adapter Attack
- 2-adapter mode for efficiency
- Simultaneous passive/active

### Scenario 4: Wardriving
- GPS-synced network mapping
- Wigle CSV export
- Interactive HTML maps

### Scenario 5: Rogue AP
- Fake access point
- Captive portal
- Credential capture

### Scenario 6: PMKID Attack
- Clientless attack
- WPA2/WPA3 PMKID extraction

---

## 🗺️ Wardriving Maps

Generate interactive maps with GPS-tagged networks:

```bash
# Maps are saved to maps/ directory
# Open HTML files in browser for visualization
firefox maps/wardriving_20251117.html
```

Features:
- Color-coded by security (Open, WPA2, WPA3)
- Signal strength indicators
- Network details on click
- Distance/coverage statistics

---

## 🧪 Testing

Run the test suite:

```bash
# Activate virtual environment
source venv/bin/activate

# Run tests
pytest tests/ -v --cov=core --cov=modules
```

---

## 🔒 Security & Legal Notice

**⚠️ IMPORTANT: Use Responsibly**

This tool is designed for:
- **Authorized security testing** on networks you own or have explicit permission to test
- **Educational purposes** in controlled environments
- **CTF competitions** and security research
- **Defensive security** operations

**Illegal use is prohibited.** Unauthorized access to computer networks is a crime in most jurisdictions.

The developers assume no liability for misuse of this software.

---

## 📚 Documentation

- **User Guide**: `docs/USER_GUIDE.md`
- **Module API**: `docs/MODULE_API.md`
- **Hardware Setup**: `docs/HARDWARE_SETUP.md`
- **Development Guide**: `docs/DEVELOPMENT.md`

---

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

---

## 📜 License

[armbian-gui Custom License — No Execution or Use](LICENSE).

Copyright (c) 2025-2026 shipmarty43. This is a custom source-available license,
not the MIT License or GPL. It allows copying, modification and redistribution
subject to its terms, but does not grant permission to run, execute or use the
software or binaries. It also prohibits dealing in the project in connection
with acts that violate applicable local law.

The author describes the project as a hobby and educational toy for a narrow
circle of specialists, not as malware or equipment for covert acquisition of
information. This statement is not a legal classification or an exception to
the no-use restriction. Third-party licenses and rights already granted for
earlier copies remain unaffected. See [LICENSE](LICENSE) for the complete terms.

---

## 🛟 Support

- **Issues**: https://github.com/shipmarty43/armbian-gui/issues
- **Documentation**: See `docs/` directory for detailed guides
- **Quick Start**: `QUICKSTART.md`
- **Root Usage**: `docs/ROOT_USAGE.md`

---

## 🙏 Acknowledgments

- **Flipper Zero**: Inspiration for Sub-GHz functionality
- **hcxtools**: WiFi attack framework
- **Meshtastic**: LoRa mesh networking
- **urwid**: Python TUI framework

---

## 🗺️ Roadmap

### Verified foundation
- Core event bus, module configuration and scoped resource cleanup
- Keyboard/mouse widget tests; native Orange Pi terminal input and selection
- Minimal-profile startup and clean exit on Python 3.14.4 / kernel 6.18.57
- Live CPUFreq discovery; battery and CPU policy write tests use fixtures

### Hardware and integration work still pending
- Physical touchscreen and DFR0528 readings
- Verified GPIO backend for Python drivers and conflict-free peripheral wiring
- CC1101, PN532, nRF24 and SX1262 protocol/device acceptance
- Meshtastic/Reticulum interoperability and live GPS fixes
- SDR device validation and physical peripheral acceptance
- Bluetooth terminal control, CAN Bus and ML signal classification

The previous “Current Stable / Hardware Integration Complete” labels were not
supported by device tests. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)
for the distinction between implemented code, fixture tests and board evidence.

### v4.1 (Planned)
- 🔲 Protocol decoders (Princeton, Came, Nice, KeeLoq)
- 🔲 NDEF record parsing
- 🔲 Audio demodulation (FM/AM)
- 🔲 LTE/5G modem integration

---

**Built with ❤️ for the security research community**

*Verification status updated: 2026-10-26 | Experimental project*

## Board diagnostics and the web viewer

Choose **System Tools → Board telemetry** in the TUI for kernel, temperatures,
battery level and state, network links, GNSS freshness and module status. Start
the web viewer with the same YAML profile and OS account to see the active
TUI's loader results. With the TUI closed, the viewer still reads the OS
sensors and distinguishes profile selection from a running module.

```sh
read -rs -p 'Viewer password: ' OPI_WEB_TOKEN
export OPI_WEB_TOKEN
python3 webui_server.py --config config/opi-zero2w-minimal.yaml
```

Open localhost on port 5000, log in as `viewer`, or use the Bearer credential
for API reads. Use an SSH tunnel for access from another machine, or configure
a TLS listener with `--host`, `--tls-cert` and `--tls-key`. Absent sensors and
stale GNSS fixes are shown as unavailable.

The GPIO header action and authenticated `/api/gpio` endpoint read kernel ownership through the detected Zero 2W or Zero 3W binding.

On Zero 2W the CC1101, nRF24 and PN532 menus offer **device information**.
The probe opens the device for the duration of the action. It checks the
kernel-selected chip select, SPI mode and client clock. Optional `cs_header`
asserts the physical CS contact from the wiring. The CC1101 probe reads chip
identity, MARCSTATE and configured GDO inputs. The nRF24 probe holds CE low
and reads status, channel and the latched RPD bit. PN532 GetFirmwareVersion
checks the ACK, response length and checksum on SPI or raw I²C. The old
example assigning both radios to spidev1.1 still needs the actual wiring
resolved. These board pages perform identification and status reads only.

### Zero 2W GPIO in the Python peripheral drivers

CC1101 requests each configured GDO0/GDO2 as an input. Both default to
unwired; physical pin 25 is ground. nRF24 acquires CE with an initial level
of 0 and checks passive RX configuration before asserting it. PN532 acquires
its optional RESET output at 1 and deasserts reset after an interrupted pulse.
Chip select belongs to spidev. Releasing a driver closes its own line requests.
The venv installer accepts the local `WIRINGPI_ZERO2W_WHEEL` or uses the
binding from the installed `wiringpi-orange-gpio` Debian package.

The [ARM64 lifecycle test](tests/test_header_driver_gpio.py) uses the packaged
WiringPi library and Linux gpio-sim, with SPI/I²C responses supplied in memory.
It checks contention from another process, partial acquisition, interrupted
initialization, disconnects and reacquisition after close. Run it with a
GPIO-sim ARM64 kernel, the Python/BusyBox initramfs, the WiringPi
`python/tests/gpio-sim.dts` fixture and the Zero 2W WiringPi DEB:

```sh
tests/run_header_driver_gpio_qemu.sh "$KERNEL_IMAGE" "$PYTHON_INITRAMFS" "$GPIO_SIM_DTS" "$WIRINGPI_DEB"
```

### Three devices on the Zero 2W SPI1 header

Select `shared` in the configurator's SPI1 radio overlay menu. After boot,
`./cyberdeck --config opi-zero2w-spi1-radios.yaml` offers device information
for each of the three typed spidev clients. Loading this profile opens no
radio. Selecting a device takes its own nonblocking lock and reads its status.
The matching kernel routes are physical 40/PI3 for SX1262 CS0, 26/PH9 for
CC1101 CS1 and 24/PH5 for nRF24 CS2. The proposed wiring keeps nRF24 CE on
18/PH4. The actual wire connections still need checking on the board.

The hardware setup in `install.sh` provisions the CS lock files. Existing
installations can install `hardware/overlays/opi-spi1-peers.conf` beside
`opi-radio.conf` in the tmpfiles directory and run `systemd-tmpfiles --create`
on both files. The new configurator package also provisions both definitions.
Restart older diagnostic clients when upgrading. All cooperating SX1262
services keep the original CS0 lock inode. Linux arbitrates transfers on the
shared bus. [Routing, switching and software acceptance](https://github.com/shipmarty43/configng/tree/codex/display-controls/tests/hardware/spi1-radio-twin)

The **Видеовыход и USB0** page at `/interfaces` uses the same Zero 2W backend
as CVBS01 and USBR01. The viewer can inspect live and saved state. An operator
can select HDMI, PAL or NTSC for the next boot, restore the previous video
profile, or reconnect USB0 immediately with the selected CDC functions.
The packaged helper for this page is `/opt/armbian-config-zero2w/bin/opi-board-io`.
Sites running the dashboard under an operator service account can grant it
the same command-specific sudo permission described above for opi-bus-profile.
A viewer-only deployment can instead grant the fixed `opi-board-io cvbs status`
and `opi-board-io usb0 status` commands. USB0 can clear a saved preference
while the UDC is unavailable.
The offline web package installs `opi-board-web`. It uses the existing viewer
and operator tokens and starts on demand.
