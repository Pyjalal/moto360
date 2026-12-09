# MOTO360 Helmet HUD — design

**Status: proposed concept, hardware extension.** Nothing here is validated. The optics, the warning timing, the battery safety and the road-safety benefit are all untested. This is a design study and product model, not a certified helmet accessory.

## Intent

MOTO360 predicts approach-turn conflicts from fixed junction cameras and today warns through a roadside display. That warning reaches the turning driver. This device carries the same caution to the **rider**: a small clip-in unit inside the helmet that lights up amber in the rider's peripheral view when the junction they are approaching has a predicted conflict.

The README currently says "No custom electronics". This is therefore a separate, optional hardware track. It does not change the P0 demo, which stays laptop + iPad + cellular.

## Goals

- A bill of materials around USD 12–15 in small quantities.
- Fits inside a full-face helmet without cutting, drilling or compressing the shell or the EPS liner.
- A KiCad project (schematic + 2-layer PCB) that passes ERC and DRC.
- A printable casing that fits the PCB, battery and optics.
- A Blender product model and renders showing the unit in a helmet.

## Non-goals

- Firmware and the phone companion app (interfaces are sketched below so the board supports them; neither is written here).
- Optical validation: focal distance, eyebox and daylight brightness are estimated, not measured.
- Changes to `docs/contracts/` or to any MOTO360 software module.
- Manufacturing files beyond Gerbers/STL (no pick-and-place tuning, no injection-mould design).

## Anti-goals

- Anything that reads as "safe to go". The unit has exactly three visible states: dark (monitor), amber caution, and unavailable. No green, ever.
- A unit that fails silently. Lost phone link, stale message or low battery must be visible.
- A unit that blocks forward vision or adds a hard object where the head or face would strike it.
- Claims of certification, crash avoidance or helmet-standard compliance.

## Constraints

- Product rules in the README apply: one amber caution; stale or offline shows `SYSTEM UNAVAILABLE`; no overclaiming.
- The ESP32 has no cellular radio. 5G comes from the rider's phone.
- Tools on this machine: KiCad 10.0.8 (`kicad-cli` available), OpenSCAD, FreeCAD, Blender 5.1 with the MCP add-on.

## Approaches

| | How 5G arrives | Added cost | Trade-off |
|---|---|---|---|
| **A. Phone-tethered (chosen by the user)** | Phone receives warnings over 5G, relays over Bluetooth LE | none | Needs the phone and a companion app; smallest, coolest, cheapest |
| B. On-board LTE Cat-1 modem | Modem + SIM in the helmet | ~USD 10–15 | Standalone, but 4G not 5G; antenna near the head; bigger battery |
| C. On-board 5G RedCap module | True 5G in the helmet | ~USD 50–80 | No longer low cost; large board, heat, large battery |

The user picked A. It also matches the README's "available cellular connection".

## System

```
junction cameras -> MOTO360 backend -> 5G -> rider's phone (companion app)
                                                   |  Bluetooth LE
                                                   v
                                            helmet HUD unit
```

The phone decides which junction the rider is approaching (GPS + heading) and forwards only relevant cautions. The HUD is a dumb, fail-visible display.

### Draft Bluetooth message (hardware-local, not a shared contract)

One GATT service, one notify characteristic, 8 bytes: `state` (0 monitor, 1 caution, 2 unavailable), `side` (0 none, 1 left, 2 right, 3 ahead), `ttl_ms` (uint16, expiry from receipt), `seq` (uint16), `flags`, `crc8`. The phone sends a heartbeat at least once per second. If the HUD receives nothing valid for 2 s it shows unavailable by itself. A caution expires on the HUD when `ttl_ms` runs out, with no further message needed.

### What the rider sees

```
 monitor       caution (amber)            unavailable
 ---------     ------------------------   ---------------------
 dark          LED bar pulsing amber      one dim amber LED, slow blink
               display:  /!\ AWAS  >      display:  -- X --
               short buzzer chirp
```

- The amber LED bar in peripheral vision is the primary warning. It needs no focusing and no reading.
- The small display adds the word `AWAS` and a side arrow. (My call: the roadside text `AWAS MOTOSIKAL` is addressed to drivers and would read oddly to the rider, so the rider sees `AWAS` plus direction. Easy to change in firmware.)
- One glove-friendly button: short press acknowledges (silences buzzer, LED stays until expiry), long press powers on/off.

## Electronics (my calls)

| Block | Part | Why |
|---|---|---|
| MCU + radio | ESP32-C3-MINI-1-N4 | Cheapest ESP32 module with Bluetooth LE 5, built-in antenna, native USB for flashing |
| Display | 0.49" 64×32 monochrome OLED, SSD1306, I2C, on a 4-pin header | About USD 1.50, tiny, bright enough behind a lens; header keeps it replaceable |
| Warning LEDs | 3 × amber 0603 LEDs on one PWM-driven transistor | Peripheral glance bar |
| Sounder | small piezo buzzer via transistor, DNP-able | Audible cue under wind noise is uncertain; optional |
| Button | one side-actuated tactile switch | ACK / power |
| Battery | 1S LiPo 502030, about 250 mAh, with its own protection PCB, JST-PH 2-pin | Small and flat; roughly 6–8 h at mostly-idle BLE |
| Charging | TP4056 at about 130 mA (0.5C) + DW01A/FS8205A second protection | Cheap, well known; slow charge for a small cell next to the head |
| Regulator | 3.3 V LDO (ME6211C33 class), 500 mA | Low dropout, low quiescent current |
| Connector | USB-C receptacle (16-pin, USB 2.0) with 5.1 k CC resistors and ESD diode array | Charge + flash |
| Battery sense | resistor divider to an ADC pin | Low-battery indication |
| Light sense | phototransistor to an ADC pin | Auto-dim at night |

Board: 2 layers, 1.6 mm, about 46 × 18 mm, components on one side, antenna overhanging a copper keep-out at one end. Programming through USB; BOOT and EN pads as test points.

## Mechanical (my calls)

- Placement: inside the **chin bar**, lower-right of the rider's view, behind the visor. Nothing is mounted to the visor or between the head and the EPS liner.
- Fixing: 3M Dual Lock / VHB pad on the chin-bar inner skin. No drilling.
- Casing: two-part printed shell (PETG or ABS), rounded everywhere, about 60 × 24 × 16 mm, with:
  - the PCB and battery side by side,
  - a short optics arm: OLED -> fold mirror -> plano-convex lens (about 12 mm diameter, f about 35 mm) -> small clear polycarbonate combiner plate tilted toward the eye,
  - a light pipe window for the amber LED bar facing the rider,
  - USB-C opening and button on the underside,
  - a breakaway neck on the optics arm so it snaps off under load instead of acting as a rigid spike.
- Modelled parametrically in OpenSCAD, exported as STL. The PCB outline is exported from KiCad (STEP) and used to check fit.

## How it gets made (my calls)

- **KiCad:** the schematic and PCB files are generated by script (reliable and reviewable), checked with `kicad-cli` ERC/DRC, then opened in the KiCad application under computer use to inspect, screenshot and fix by hand where needed. Drawing every wire by mouse clicks would be slow and error-prone.
- **Casing:** OpenSCAD source -> STL, plus a preview render.
- **Blender:** built through the Blender connector: a generic full-face helmet stand-in, the HUD unit from the casing geometry, materials, lighting, and two or three renders (in-helmet, exploded, rider's-eye view of the amber caution).
- **Files:** `hardware/helmet-hud/` with `kicad/`, `casing/`, `blender/`, `renders/`, and a `README.md` carrying the BOM and the "proposed concept" status.

## Calls made after review (mine, correct any of them)

- **Real parts (the user's decision, 2026-12-09).** Every part is a specific orderable part number. Each footprint is checked against the manufacturer's datasheet, the casing carries print tolerances, and the optics are purchasable parts. The files should be good enough to order from, though no board has been fabricated or tested.
- **Reference helmet:** a generic medium full-face helmet, modelled as a stand-in. Assumed chin-bar inner space: 70 mm long, 26 mm tall, 18 mm deep. No specific helmet model is fitted.
- **Envelope wins over optics.** The LED bar is the essential warning; the display and optics are an add-on. If the optics do not fit the envelope, they shrink or go, not the other way round.
- **Stacked layout.** The battery sits under the PCB, not beside it. Target casing about 52 × 24 × 16 mm, replacing the 60 × 24 × 16 mm side-by-side figure above.
- **The OLED stays on the board.** The optics arm holds only the mirror, lens and combiner, so it is passive and no cable crosses the breakaway neck.
- **BOM target** of USD 12–15 is for the whole unit (electronics, battery, optics, printed casing) at about 10 units.

## Changes made while building (2026-12-09)

Sourcing real parts changed several things above. The built design in `hardware/helmet-hud/` is the reference where they differ.

- **No see-through optics.** Catalogue lens, mirror and beamsplitter cost about USD 200 and gave a 10-25 cd/m2 image. Dropped under "envelope wins over optics". The amber bar is the heads-up warning; the OLED is a direct-view status screen read when stopped.
- **Display:** Raystar REA006432A, yellow, fed through a series Schottky because its limit is 3.2 V.
- **No sounder.** The only one with a verified footprint is 65 dB and being discontinued.
- **Battery on solder pads**, not a JST socket: real 502030 cells ship with bare leads.
- **Board 52 x 20 mm, casing 55.8 x 24.7 x 16.2 mm**, driven by the worst-case cell width of 21 mm.
- **Protection MOSFET:** HXY 8205A in place of the out-of-stock FS8205A.
- **Light sensor:** ALS-PT19-315C.

## Revision B (the user's decision, 2026-12-09): see-through display and speaker

The user clarified that "heads-up display" means a transparent display near the eye, like a prism on an arm, and asked for a speaker. This supersedes "No see-through optics" and "No sounder" above.

- **Optics pod** under the brow: yellow OLED -> 12.7 mm f = 30 lens -> 12.7 mm 50/50 beamsplitter cube about 30 mm from the eye, joined to the main unit by a 4-wire JST-SH cable. Generic low-cost optics, tolerances unverified.
- **Known limits:** only the central 15 degrees of the 21-degree image is visible through a 12.7 mm cube; the image is dim against a bright sky. The amber bar stays as the daylight backup.
- **Speaker:** MAX98357A I2S amplifier on the board, thin 28 mm speaker in the ear pocket.
- **Main unit** keeps the board, battery and amber bar in the chin bar; board grows to 58 x 20 mm.
- **Cost** rises from about USD 12 to about USD 37-43.
- **Eye safety** is the new top risk: hard parts 30 mm from the eye. Breakaway mount, untested.

## Left to the builder

- Exact footprints and library parts, pin assignment, routing.
- Exact casing dimensions once the PCB outline exists.
- Render composition.

## Known open risks

- The optics are a paper design. A lens at f about 35 mm puts the image only at a comfortable-ish distance; real eyebox and daylight contrast need a bench test.
- A LiPo cell inside a helmet is a real hazard. Double protection and slow charging reduce the risk; they do not remove it.
- Adding any object inside a helmet can affect its protective performance. This is not assessed.
- End-to-end latency (camera -> backend -> 5G -> phone -> BLE) is unmeasured; whether the caution arrives "in time" is the central unknown.
