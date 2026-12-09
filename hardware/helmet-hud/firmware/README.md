# Helmet HUD firmware

> **Status: proposed concept, never run on hardware.** No board exists yet. The core logic is unit-tested on a PC and the firmware compiles for the ESP32-C3, but nothing here has been flashed, powered or seen through the optics. Warning timing, visibility, audibility, battery behaviour and any road-safety benefit are unproven. This is not a certified helmet accessory.

Firmware for the ESP32-C3-MINI-1 on the [helmet HUD board](../README.md). It receives caution messages from the rider's phone over Bluetooth LE and shows them. The wire format and required behaviour are in [PROTOCOL.md](PROTOCOL.md).

| State | Cube display | Amber bar | Speaker |
|---|---|---|---|
| monitor | blank | off | silent |
| caution | `AWAS` + arrow, centred | pulsing | two short 2 kHz beeps on entry |
| unavailable | `-- X --` | slow dim blink | one 400 Hz tone on entry |

There is no green and no "safe" state. The HUD shows unavailable by itself at power-on, when no valid message has arrived for 2 s, when the link drops and when the battery is below 3.4 V.

## Layout

| Path | Contents |
|---|---|
| `lib/hudcore/` | Pure C++ with no Arduino includes: CRC-8, message validation, status encoding, the displayed-state machine (`hud::Core`) |
| `src/main.cpp` | Main loop: sensors, button, deep sleep, glue |
| `src/ble_link.*` | GATT server (NimBLE-Arduino) |
| `src/display.*` | 64x32 SSD1306 OLED (U8g2) |
| `src/led.*` | Amber bar PWM with auto-dim |
| `src/beeper.*` | I2S tones at 16 kHz |
| `src/pins.h` | GPIO map |
| `test/test_hudcore/` | Host unit tests (Unity) |

## Build, test, flash

The ESP32 platform is pinned to `espressif32@6.9.0` (Arduino core 2.0.17) in `platformio.ini`; newer platforms did not compile NimBLE-Arduino 1.4.

Needs [PlatformIO Core](https://platformio.org/install/cli) (`pip install platformio`) and, for the tests, a host `g++`.

```
cd hardware/helmet-hud/firmware
pio test -e native          # unit tests for hudcore, on the PC
pio run -e hud              # compile the firmware
pio run -e hud -t upload    # flash over the board's USB-C
pio device monitor          # state changes and dropped messages, 115200 baud
```

If `pio` is not on the PATH, use `python -m platformio` in its place.

## Pins

| GPIO | Use | Notes |
|---|---|---|
| 0 | Battery sense (ADC) | 220k / 220k divider, so battery = reading x 2 |
| 1 | Light sensor (ADC) | ALS-PT19 into 10k; brighter = higher voltage |
| 3 | Button | to ground, 10k pull-up; also the deep-sleep wake pin |
| 4 | Amber bar PWM | N-FET gate, active high, 5 kHz |
| 5 | I2S BCLK | MAX98357A |
| 6 | I2C SCL | OLED, address 0x3C |
| 7 | I2C SDA | OLED |
| 10 | Charger status | active low; logged only |
| 18, 19 | USB | serial log and flashing |
| 20 | I2S LRCLK | |
| 21 | I2S DIN | |

## Button

- **Short press:** cuts the tone that is playing. The caution stays on the display and light bar; it cannot be dismissed.
- **Hold 2 s:** deep sleep. Hold 2 s again to wake; a shorter press goes back to sleep.

## Choices the protocol leaves open

- `ttl_ms` is applied to cautions only. Monitor and phone-sent unavailable last until the next message or the heartbeat timeout.
- A duplicate `seq` is ignored completely, so it does not count as a heartbeat.
- Low battery latches until the cell is back above 3.5 V, to stop the display flapping around 3.4 V.
- A caution that changes side without leaving the caution state does not beep again.
- The mute flag also silences the tone for a phone-sent unavailable. Unavailable caused by timeout, link loss or low battery always sounds.
- The unavailable tone also sounds once at power-on, because the HUD starts unavailable.
- The status characteristic is notified on every change and every 5 s.
- The link has no pairing or encryption: any nearby device that knows the protocol could write to the HUD. Acceptable for a demo concept only.

## Not yet known

Each of these needs a real board and pod:

- Whether the image must be mirrored or rotated for the cube (`HUD_DISPLAY_ROTATION` in `src/display.cpp`), and whether the module is the `64X32_1F` SSD1306 variant U8g2 expects.
- How much of the 64x32 screen is really visible. The drawing assumes the middle 44 pixels.
- Light sensor thresholds, LED levels and tone volume (all guesses).
- Battery reading accuracy with the high-impedance divider, and the percentage curve.
- Deep-sleep current, wake behaviour and the GPIO hold on the light bar pin.
- GPIO20/21 are the chip's default UART0 pins and the ROM prints boot text on GPIO21, which is also I2S DIN. The amplifier should stay silent with no clock running, but this is unchecked.
- Bluetooth range and latency inside a helmet next to a battery.
