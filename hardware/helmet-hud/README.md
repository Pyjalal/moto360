# MOTO360 Helmet HUD (revision B: see-through display + speaker)

> **Status: proposed concept, unvalidated.** No board has been fabricated, no part printed, nothing bench-tested. Warning timing, daylight visibility, optical alignment, battery safety inside a helmet and any road-safety benefit are all unproven. This is not a certified helmet accessory and it must not be described as one.

A low-cost heads-up caution display for a full-face helmet. When MOTO360's junction cameras predict a vehicle turning across a motorcyclist's path, the rider's phone receives the caution over 5G and relays it over Bluetooth LE. The rider then sees a yellow `AWAS` and arrow floating in a small glass cube in front of one eye, hears a tone, and sees an amber bar light in the chin bar. When there is no caution the cube is clear glass.

```
junction cameras -> MOTO360 backend -> 5G -> rider's phone -> Bluetooth LE -> helmet HUD
```

This is an optional hardware extension ([issue #26](https://github.com/Pyjalal/moto360/issues/26)). The P0 demo stays laptop + iPad + cellular with no custom electronics.

Design: [docs/superpowers/specs/2026-12-09-helmet-hud-design.md](../../docs/superpowers/specs/2026-12-09-helmet-hud-design.md)

## The three pieces

| Piece | Where | What it holds |
|---|---|---|
| **Optics pod** | under the brow, at the upper edge of the visor opening | yellow 0.49" OLED -> lens -> 12.7 mm 50/50 beamsplitter cube about 30 mm in front of the eye |
| **Main unit** | inside the chin bar | board (radio, charger, audio amplifier), battery, amber light bar, USB-C, button |
| **Speaker** | left ear pocket of the liner | thin 28 mm, 8 ohm speaker |

The pod joins the main unit with a 4-wire JST-SH (Qwiic-style) cable; the speaker with a 2-wire lead.

| State | Cube | Amber bar | Speaker |
|---|---|---|---|
| Monitor | clear | dark | silent |
| Caution | `AWAS` + side arrow | pulsing amber | short tone |
| Unavailable (no valid message for 2 s, expired, low battery) | `-- X --` | one LED, slow dim blink | one low tone |

There is no green or "safe" state. One side button acknowledges or powers the unit.

## What is here

| Folder | Contents |
|---|---|
| `kicad/` | KiCad 10 project: schematic, 2-layer PCB, project libraries, `fab/` outputs, ERC and DRC reports |
| `casing/` | `hud_casing.scad` (main unit) and `hud_pod.scad` (optics pod), with STLs |
| `blender/` | `build_hud_revb.py` (with `revb_detail.py`) builds the revision B product model (`helmet-hud-revB.blend`) and renders `renders/hud-*.png`. The older `build_product_model.py`, `helmet-hud.blend` and `renders/product-*.png` came from the ChatGPT desktop app and are not the reference |
| `renders/` | Board, casing, pod and product images |
| `datasheet-notes/` | Part-by-part datasheet and footprint verification |
| `firmware/` | ESP32-C3 firmware (PlatformIO) and `PROTOCOL.md`, the Bluetooth LE protocol. Builds, 28 host tests pass, never run on hardware |
| `tools/` | Generators: `parts.py`, `gen_sch.py`, `placement.py`, `gen_pcb.py`, `router.py`, `gen_bom.py` |

## Board

- 58 x 20 mm, 2 layers, 1.6 mm. Parts on the top side, including the two speaker wire pads beside the amplifier; battery wire pads and four test pads underneath at the radio end.
- ESP32-C3-MINI-1 with its antenna over a copper-free keep-out; USB-C at the other end.
- 1S LiPo, TP4056 charging at about 130 mA, DW01A + 8205A second protection, load sharing, ME6211 3.3 V regulator.
- MAX98357A I2S amplifier from the battery rail: about 0.77 W into 8 ohm at 3.7 V. `SD_MODE` through 680 k selects the mono mix; gain pin left open (9 dB). The amplifier idles at about 340 uA when the I2S clock stops.
- Display cable connector: JST-SH 4-pin, Qwiic order (GND, supply, SDA, SCL). The OLED supply passes through a Schottky diode because the module's limit is 3.2 V.

Pin use: GPIO18/19 USB, GPIO6 SCL, GPIO7 SDA, GPIO4 amber bar PWM, GPIO3 button, GPIO0 battery sense, GPIO1 light sensor, GPIO10 charge status, GPIO5 I2S BCLK, GPIO20 I2S LRCLK, GPIO21 I2S DIN. Use 16 kHz or 32/44.1/48 kHz audio; the amplifier does not accept 22.05 kHz. Strapping pins GPIO2, GPIO8 and GPIO9 have 10 k pull-ups.

## Optics, honestly

- Lens: 12.7 mm plano-convex, f = 29.9 mm (Thorlabs LA1289 dimensions). OLED to lens flat face 27.36 mm puts the image at 2 m.
- The display's active area spans about 21 x 11 degrees, but a 12.7 mm cube 30 mm from the eye passes only about 15 degrees with the eye centred and less as the eye moves. **Firmware must draw the caution in the middle of the screen.** Showing the full screen would need a 20 mm cube and a 25 mm lens.
- A 50/50 cube passes half the OLED's light, so the image is around 50 cd/m2. It will be visible at dusk, at night and against dark backgrounds, and weak against a bright sky. The amber bar and the speaker are the daylight backups.
- The low-cost cube and lens are generic parts whose tolerances I could not read from a datasheet. The pod is dimensioned from catalogue equivalents.

## Bill of materials

Board parts with LCSC numbers: `kicad/fab/bom.csv`. Prices are small-quantity figures from 2026-12-09; many are from search snippets or estimates, as marked in `datasheet-notes/`.

| Item | Part | USD |
|---|---|---|
| Radio module | ESP32-C3-MINI-1-N4 | about 2.20 (estimate) |
| Display | Raystar REA006432A, yellow 0.49" | about 3 (estimate) |
| Beamsplitter cube | generic K9 50/50, 10-12.7 mm | about 15-21 (snippet); catalogue Thorlabs BS004 is about 210 |
| Lens | generic K9 12.7 mm f = 30 | about 3 (unverified); catalogue Thorlabs LA1289 is about 24 |
| Audio | MAX98357AETE+T + Visaton K 28 WP speaker | about 4.90 |
| Battery | 502030 LiPo, 250 mAh, protected | about 2.50 (estimate) |
| Other board parts | charger, protection, regulator, USB-C, LEDs, connectors, passives | about 1.80 |
| Cable | JST-SH 4-wire, 100-200 mm | about 1.50 |
| PCB, printed parts, mounting pads | | about 3 (estimate) |
| **Total** | | **about 37-43 with generic optics** |

The see-through optics roughly triple the cost of the light-bar-only revision A (about USD 12).

## Things to check before ordering

1. **Eye safety.** The pod puts hard plastic and a glass cube about 30 mm from the eye inside a helmet. The mounting foot has a breakaway joint, but nothing has been tested. Do not ride with a printed prototype.
2. **Battery polarity.** Cells ship with bare leads. Red to `BAT+`, black to `BAT-` (underside, radio end). Check with a meter; a reversed cell is a fire risk.
3. **OLED supply** should measure about 3.0-3.1 V at the pod on the first board.
4. **Optical focus.** Allow +/-1 mm: shim the display in the pod until the image is sharp at 1-2 m.
5. **Not read from a datasheet:** the generic cube and lens, the DW01A package drawing, AO3400A/AO3401A pin numerals, the ESP32 module's LCSC number, the 680 k resistor's LCSC number, speaker dimensions (reseller pages disagree on the cut-out).
6. **Autorouted board.** Tracks were placed by the script's own router and pass KiCad's rule check, but nobody has reviewed the layout for RF, audio noise, charging current paths or assembly. No output filter is fitted on the speaker lead; keep it short or add ferrite beads.
7. **USB-C plug depth** and **print fits**: try real parts in the first prints.

## Casings

- Main unit: 61.8 x 24.7 x 14.5 mm, 2 mm rounded edges. Cable notch in the upper long wall, speaker-lead hole in the far end. Dual Lock pad on the chin bar skin.
- Optics pod: about 52 mm long, 18.6 x 20.3 mm at the display end tapering to the cube fork. Three printed parts: body with mounting foot, rear cap, nose. Sticks above the visor opening.

Do not drill, cut or compress the helmet shell or liner. Adding objects inside a helmet can change how it protects; that has not been assessed.

Both models have a `check` mode that intersects the shell with worst-case part envelopes. It must come back empty:

```
openscad -D 'part="check"' -o check.stl hud_casing.scad     # expect: "Current top level object is empty."
openscad -D 'part="check"' -o check.stl hud_pod.scad
```

## Regenerating

```
cd hardware/helmet-hud/tools
python gen_sch.py                               # schematic + hud.kicad_sym
<kicad>/bin/python.exe gen_pcb.py               # place, route (25-35 minutes), pour, save
<kicad>/bin/python.exe fix_vias.py              # merge duplicate vias the router leaves behind
python gen_bom.py
cd ../kicad
kicad-cli sch erc --severity-all helmet-hud.kicad_sch
kicad-cli pcb drc --severity-all --schematic-parity helmet-hud.kicad_pcb
```

The product model: `blender -b --python blender/build_hud_revb.py -- --render`. The helmet in it is a rough stand-in, not a real helmet model.

`gen_pcb.py` overwrites the board. If you edit the board by hand in KiCad, do not rerun it.

## Bluetooth message (draft, local to this hardware)

One notify characteristic, 8 bytes: `state` (0 monitor, 1 caution, 2 unavailable), `side` (0 none, 1 left, 2 right, 3 ahead), `ttl_ms` (uint16), `seq` (uint16), `flags`, `crc8`. The phone sends a heartbeat at least once a second. Firmware is in `firmware/` and the phone relay app in `/companion`; neither has been run against real hardware. The authoritative protocol is `firmware/PROTOCOL.md`. This is not a shared contract and nothing in `docs/contracts/` depends on it.
