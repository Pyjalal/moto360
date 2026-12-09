# Parts verification — helmet HUD PCB

Checked 2026-12-09 against the stock KiCad libraries in `scoop\apps\kicad\current\share\kicad`
(pad data read directly from the `.kicad_mod` / `.kicad_sym` files) and against datasheets fetched from
LCSC / manufacturers. Prices and stock are from the LCSC product API on the same day (USD; the price
tier nearest qty 10 is given). "JLC basic" flags are from a JLCPCB parts mirror and should be re-checked at order time.

Legend for the **Evidence** line in each table:
- **READ** = I opened that datasheet and read the value from it.
- **NOT READ** = value is from general knowledge / a search snippet / a JEDEC standard, not from the part's own datasheet.

## Summary of problems and substitutions

| # | Issue | Action |
|---|---|---|
| 3 | Fortune FS8205A (C16052) is **out of stock** at LCSC | Use HXY **8205A** TSSOP-8, **C5148694** (same pinout, read from its datasheet), or TECH PUBLIC 8205A C7419210 (datasheet not read) |
| 3 | No stock KiCad symbol has the 8205A pinout | Draw a symbol (pinout below). `Q_Dual_NMOS_S1G1S2G2D2D2D1D1` is **wrong** for this part |
| 1 | TP4056 datasheet (TopPower rev 2.4) gives the formula as **x1100**, not x1200 | Use the datasheet table: 10 k -> 130 mA. Result is the same as you assumed |
| 2 | DW01A: Fortune DW01+G (C14213) is out of stock | Use PUOLOP DW01A **C351410** (datasheet read) |
| 8 | Genuine JST S2B-PH-SM4-TB (C295747) shows **0 stock** at LCSC (about 1.2 k at JLCPCB) | Clone XYECONN XY-S2B-PH-SM4-TB **C54582899** is in stock (drawing is image-only, not dimension-checked) |
| 10 | Everlight LED datasheet numbers the **anode as terminal 1**; KiCad `LED_0603` pad 1 is the **cathode** | No electrical problem; just place by the cathode mark, do not trust "pin 1" across the two |
| 12 | Murata PKMCS0909E4000-R1: only 583 in stock at LCSC, flagged "to be discontinued" by Murata (search result, not verified on Murata's site) | Footprint matches. Buy spares or accept risk. It is quiet (65 dB min at +/-1.5 V, 10 cm) |
| 13 | **No stock footprint or symbol** for TEMT6000X01 or ALS-PT19 | Either Osram SFH 3710 with stock `OptoDevice:Osram_SFH3710` (exact match, about $1.42), or ALS-PT19-315C on stock `LED_SMD:LED_0603_1608Metric` (near match, about $0.09) |
| 11 | SKRTLAE010 footprint has `MP` pads; `Switch:SW_Push` has no MP pin | Leave MP pads unconnected, or use a symbol with an MP pin and tie to GND |

## 1. TP4056 charger (ESOP-8)

| Item | Value |
|---|---|
| MPN | TP4056-42-ESOP8 (NanJing Top Power ASIC) |
| LCSC | **C16581**, stock about 127 k, $0.185 @5, $0.146 @50. JLC "preferred extended" |
| Pinout (READ) | 1 TEMP, 2 PROG, 3 GND, 4 VCC, 5 BAT, 6 /STDBY, 7 /CHRG, 8 CE, exposed pad -> solder to **GND** |
| KiCad symbol | `Battery_Management:TP4056-42-ESOP8` — pins 1-8 identical, pad 9 = EPAD. **MATCH** |
| KiCad footprint | `Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm` (symbol default is the `_ThermalVias` variant). **MATCH** |
| Footprint check (READ) | Datasheet ESOP8: body 3.8-4.0 x 4.8-5.0, lead span 5.8-6.2, pitch 1.27, exposed pad 3.302 (along body length) x 2.413. KiCad: pitch 1.27, pad centres +/-2.475 x 1.95 long, EP 2.41 (x) x 3.3 (y, along the pin rows). The 2.41x3.3 variant is the right one |
| Charge current (READ) | Text formula: I_BAT = (V_PROG / R_PROG) x **1100**, V_PROG = 1.0 V typ. Table: 30 k -> 50 mA, 20 k -> 70 mA, **10 k -> 130 mA**, 5 k -> 250 mA, 4 k -> 300 mA, 3 k -> 400 mA. The table does not follow the formula exactly (10 k would give 110 mA); expect roughly 110-130 mA |
| Other (READ) | VCC 4.0-8.0 V operating, 8 V abs max. Float 4.2 V +/-1 %. Termination at C/10. 10 uF on VCC and on BAT in the application circuits. TEMP: ground it to disable temperature sensing. CE: tie to VCC. /CHRG and /STDBY are open-drain, LED + 1 k to VCC |
| Max height | 1.60 body + 0.09 standoff = about **1.7 mm** (READ) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/d328ee101cbb1f3719611cd61db479c2.pdf?productCode=C16581 |

## 2. DW01A battery protection (SOT-23-6)

| Item | Value |
|---|---|
| MPN | DW01A (PUOLOP) |
| LCSC | **C351410**, stock about 62 k, $0.025 @20. (Fortune DW01+G C14213: stock 0. YONGYUTAI DW01A C2927799: 12 k, not read) |
| Pinout (READ) | 1 OD (discharge FET gate), 2 CS/VM (current sense, via R2), 3 OC (charge FET gate), 4 TD (test pin, leave open), 5 VCC (via R1), 6 GND |
| KiCad symbol | `Battery_Management:DW01A` — 1 OD, 2 CS, 3 OC, 4 TD (no-connect), 5 VCC, 6 GND. **MATCH** |
| KiCad footprint | `Package_TO_SOT_SMD:SOT-23-6` (pitch 0.95, pad centres +/-1.1375, pads 1.325 x 0.6). **MATCH by package name only** — the PUOLOP PDF has no outline drawing, so dimensions were not compared (NOT READ) |
| Reference circuit (READ) | **R1 = 100 ohm** from BAT+ to VCC, **C1 = 0.1 uF** VCC-GND, **R2 = 1 k** from CS/VM to pack negative (BATT-). M1 (gate = OD) has its source on the cell negative; M2 (gate = OC) has its source on BATT-; drains common |
| Thresholds (READ) | Overcharge 4.30 V +/-50 mV (release 4.10), overdischarge 2.50 V +/-0.1 (release 2.90), overcurrent 150 mV +/-20 mV across both FETs, short 1.36 V. Iq 3 uA typ. VDD abs max 10 V |
| Max height | about 1.45 mm for SOT-23-6 (NOT READ for this vendor) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/0d2b2b5e8d1207bf276387cb4ff3a495.pdf?productCode=C351410 |

With 150 mV and two 8205A FETs in series (about 2 x 30 mohm at 2.5-4.5 V drive), overcurrent trips at roughly 2.5 A.

## 3. FS8205A dual N-MOSFET, common drain (TSSOP-8)

| Item | Value |
|---|---|
| MPN (original) | FS8205A (Fortune Semiconductor), **C16052 — stock 0** at LCSC ($0.18) |
| Substitute | **8205A (HXY MOSFET), C5148694**, TSSOP-8, stock about 9.6 k, $0.083 @10. Also TECH PUBLIC 8205A C7419210, stock about 28 k, $0.071 @10 (datasheet NOT READ) |
| Pinout, Fortune (READ) | 1 D12, 2 S1, 3 S1, 4 G1, 5 G2, 6 S2, 7 S2, 8 D12 (pins 1 and 8 are the common drain) |
| Pinout, HXY (READ) | 1 D1, 2 S1, 3 S1, 4 G1, 5 G2, 6 S2, 7 S2, 8 D2 — same arrangement; tie pins 1 and 8 together on the PCB |
| KiCad symbol | **None.** No `FS8205`/`8205A` symbol. `Transistor_FET:Q_Dual_NMOS_S1G1S2G2D2D2D1D1` has 1 S, 2 G, 3 S, 4 G, 5-8 D — wrong. `DMG9926UDM` is common-drain but SOT-23-6 with a different pinout. Draw a custom 2-unit symbol: unit A G=4, S=2,3, D=1; unit B G=5, S=6,7, D=8 |
| KiCad footprint | `Package_SO:TSSOP-8_4.4x3mm_P0.65mm`. **MATCH** |
| Footprint check (READ) | Fortune drawing (JEDEC MO-153 AA): D 2.83-3.03, E1 4.30-4.50, E (lead span) 6.20-6.60, e 0.65, b 0.20-0.28, L 0.45-0.75. KiCad: pitch 0.65, pad centres +/-2.8625, pads 1.475 x 0.4 (outer span 7.2, inner 4.25) |
| Ratings (READ) | 20 V, 6 A, Vgs +/-12 V. Rds(on) 28 mohm max @4.5 V, 37 mohm max @2.5 V. Vgs(th) 0.45-1.2 V (HXY: 0.5 / 0.7 / 1.2 V) |
| Max height | **1.20 mm** (READ) |
| Wiring with DW01A | S1 (2,3) -> cell negative, G1 (4) <- OD; S2 (6,7) -> system GND / BATT-, G2 (5) <- OC; 1 and 8 joined, no other connection |
| Sources | https://www.ic-fortune.com/upload/Download/FS8205A-DS-17_EN.pdf , https://datasheet.lcsc.com/datasheet/pdf/f8b494ffd8de2b5a4c1492bbbc5c99e8.pdf?productCode=C5148694 |

## 4. ME6211C33M5G-N 3.3 V LDO (SOT-23-5)

| Item | Value |
|---|---|
| MPN | ME6211C33M5G-N (Microne) |
| LCSC | **C82942**, stock about 234 k, $0.055 @10 |
| Pinout (READ) | 1 VIN, 2 VSS (GND), 3 CE, 4 NC, 5 VOUT |
| KiCad symbol | `Regulator_Linear:ME6211C33M5` — 1 VIN, 2 VSS, 3 CE, 4 NC, 5 VOUT. **MATCH** |
| KiCad footprint | `Package_TO_SOT_SMD:SOT-23-5` (pitch 0.95, pad centres +/-1.1375). **MATCH** (datasheet: D 2.7-3.1, E 2.2-3.2, E1 1.3-1.8, e 0.95) |
| Input voltage (READ) | Absolute max **6.5 V**; operating range **2.0-6.0 V** |
| Dropout, 3.3 V version (READ) | 120 mV typ @100 mA, 260 mV typ @200 mA (front page says 100 mV @100 mA) |
| Output current (READ) | 500 mA max (VIN = 4.3 V, VOUT = 3.3 V). Supply current 40 uA typ on the front page (the C33 table reads about 60), standby 0.1 uA |
| Capacitors (READ) | **CIN = 1 uF, CL = 1 uF** ceramic (test condition and application circuit) |
| CE (READ, from garbled table text — re-check) | High >= 1.0 V, low <= 0.5 V. "C" version: no internal pull stated; the application circuit ties CE to VIN. Do not leave it floating |
| Max height | **1.45 mm** (READ) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/d15331d096a848ac81a26b001a32d4e3.pdf?productCode=C82942 |

Note: at a cell voltage below about 3.45 V and 100 mA the output drops out of regulation (dropout 120 mV).

## 5. USBLC6-2SC6 (SOT-23-6)

| Item | Value |
|---|---|
| MPN | USBLC6-2SC6 (STMicroelectronics) |
| LCSC | **C7519**, stock about 9.4 k, $0.175 @5, $0.138 @50 |
| Pinout (READ) | 1 I/O1, 2 GND, 3 I/O2, 4 I/O2, 5 VBUS, 6 I/O1 (1-6 and 3-4 are the same line, pass-through) |
| KiCad symbol | `Power_Protection:USBLC6-2SC6` (extends USBLC6-2P6) — same numbers and names, footprint field SOT-23-6. **MATCH** |
| KiCad footprint | `Package_TO_SOT_SMD:SOT-23-6`. **MATCH** (ST: D 2.80-3.05, E 1.50-1.75, H 2.60-3.00, e 0.95; ST land pattern 0.60 wide pads at 0.95 pitch, 3.50 overall) |
| Max height | **1.45 mm** (READ) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/0d3a2ab954b34651a0695e7ccf534db0.pdf?productCode=C7519 |

## 6. AO3400A (N) and AO3401A (P), SOT-23

| Item | AO3400A | AO3401A |
|---|---|---|
| LCSC | **C20917**, stock about 352 k, $0.079 @5, JLC basic | **C15127**, stock about 330 k, $0.080 @5, JLC basic |
| Vds / Id (READ) | 30 V / 5.7 A | -30 V / -4.0 A |
| Vgs max (READ) | +/-12 V | +/-12 V |
| Vgs(th) (READ) | 0.65 / 1.05 / 1.45 V | -0.5 / -0.9 / -1.3 V |
| Rds(on) (READ) | <32 mohm @4.5 V, <48 mohm @2.5 V | <60 mohm @-4.5 V, <85 mohm @-2.5 V |
| Pinout | 1 G, 2 S, 3 D | 1 G, 2 S, 3 D |
| KiCad symbol | `Transistor_FET:AO3400A` (extends Q_NMOS_GSD: 1 G, 2 S, 3 D) | `Transistor_FET:AO3401A` (extends TP0610T: 1 G, 2 S, 3 D) |
| KiCad footprint | `Package_TO_SOT_SMD:SOT-23` | same |

Evidence: the AOS datasheets show G and S on the two-lead side and D on the single lead, but print **no pin numerals**. Pin 1 = G, 2 = S, 3 = D follows from JEDEC TO-236 numbering (1 and 2 on the two-lead side, 3 alone), which is what the KiCad footprint uses (pads 1, 2 at x = -0.94, pad 3 at x = +0.94). Package dimensions and height were NOT READ from an AOS document; SOT-23 is nominally up to about 1.25 mm tall.

Both are fully specified at |Vgs| = 2.5 V, so they are suitable for 3.3 V GPIO drive and for gate drive from a 3.0-4.2 V cell.

Sources: https://datasheet.lcsc.com/datasheet/pdf/130876b936da464599428c58fd8de8f6.pdf?productCode=C20917 , https://datasheet.lcsc.com/datasheet/pdf/fee353dd1e9e0bc90b295f14f381aa4c.pdf?productCode=C15127

## 7. USB-C receptacle HRO TYPE-C-31-M-12

| Item | Value |
|---|---|
| MPN | TYPE-C-31-M-12 (Korean Hroparts) |
| LCSC | **C165948**, stock about 212 k, $0.189 @5, $0.149 @50 |
| Pin table (READ) | A1 GND, A4 VBUS, A5 CC1, A6 DP1, A7 DN1, A8 SBU1, A9 VBUS, A12 GND, B1 GND, B4 VBUS, B5 CC2, B6 DP2, B7 DN2, B8 SBU2, B9 VBUS, B12 GND |
| KiCad symbol | `Connector:USB_C_Receptacle_USB2.0_16P` — pins A1, A4, A5, A6, A7, A8, A9, A12, B1, B4, B5, B6, B7, B8, B9, B12, **SH** (SHIELD). Functions match the HRO table |
| KiCad footprint | `Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12` — pads A1, A4, A5, A6, A7, A8, A9, A12, B1, B4, B5, B6, B7, B8, B9, B12, 4x **SH**, 2 unnamed NPTH. Every symbol pin has a pad of the same name. **MATCH** |
| Footprint check (READ) | HRO land pattern: 8 x 0.30 pads on 0.50 pitch; 4 x 0.60 wide pads at +/-2.40 and +/-3.20; shell slots at +/-4.325, front-to-rear 4.18; pegs 2 x dia 0.60 NPTH at +/-2.89. KiCad: 0.3 pads at +/-0.25, 0.75, 1.25, 1.75; 0.6 pads at **+/-2.45 and +/-3.25**; SH at +/-4.32, 4.18 apart; NPTH dia 0.65 at +/-2.89. The wide pads sit 0.05 mm further out than the drawing (within pad tolerance, gives more clearance to the 0.3 pads) |
| Notes | A1/B12, A4/B9, B4/A9, B1/A12 are separate same-position pads in the footprint, so all eight power pins must be wired in the schematic. Fit 5.1 k from CC1 and from CC2 to GND. D+ = A6 + B6, D- = A7 + B7 |
| Max height | **3.26 mm** above the PCB (READ) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/9e56b777c022540fcce7c7f67825f55e.pdf?productCode=C165948 |

## 8. JST PH 2-pin SMD side entry S2B-PH-SM4-TB

| Item | Value |
|---|---|
| MPN | S2B-PH-SM4-TB(LF)(SN) (JST) |
| LCSC | **C295747** — LCSC stock 0, JLCPCB about 1.2 k; $0.21 @5. Clone XY-S2B-PH-SM4-TB (XYECONN) **C54582899**, stock about 4.4 k, $0.047 @10 (drawing image-only, NOT dimension-checked) |
| KiCad footprint | `Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal` — pads 1, 2 (1.0 x 3.5 at x = -1 / +1) and 2 x MP (1.5 x 3.4 at x = +/-3.35). **MATCH** |
| Footprint check (READ) | JST land pattern: 2.0 pitch, signal lands 1 mm min wide, mounting lands 1.5 x 3.4, 1.6 from the mounting land inner edge to the first circuit centre (-> MP centre 3.35 from the middle of a 2-way) |
| Pin 1 | KiCad pad 1 = JST "Circuit No.1". In the footprint's default orientation (signal pads at the top, mating opening at the bottom) pad 1 is on the **left**, which agrees with the JST drawing rotated 180 degrees |
| Polarity convention | **Not standardised.** SparkFun's tutorial and a Hackaday article say the Adafruit/SparkFun-style cells have **+ (red) on pin 1** and - on pin 2; many unbranded cells are reversed. An Adafruit forum reply numbers the same wiring the other way round ("pin 1 = GND"). Physical description (DigiKey forum): looking into the cable plug's mating face with the key rib up, red is on the right. Recommendation: BAT+ on pad 1, print + / - on silkscreen, and check every cell with a meter |
| Symbol | `Connector_Generic_MountingPin:Conn_01x02_MountingPin` (pins 1, 2, MP) fits the footprint |
| Max height | **5.5 mm** above the PCB; 7.6 mm deep plus about 1 mm overhang (READ) |
| Sources | https://datasheet.lcsc.com/datasheet/pdf/2474e9261ed7c5f86b55d373e724589d.pdf?productCode=C295747 , https://hackaday.com/2022/10/03/lithium-ion-batteries-are-easy-to-find/ , https://forum.digikey.com/t/polarity-standard-for-jst-ph-connectors-on-lipo-batteries/64548 |

## 9. Schottky diode for load sharing

| Item | Value |
|---|---|
| MPN | B5819WS (MDD) |
| LCSC | **C64886**, stock about 425 k, $0.025 @50, JLC preferred. Alternative 1N5819WS (Hottech) **C191023**, JLC basic, stock about 3.9 M, $0.011 @50 (datasheet NOT READ) |
| Ratings (READ) | 40 V, **1 A** average, Vf <= 0.6 V @1 A (0.9 V @3 A), Ir <= 1 mA @40 V 25 C, 250 mW |
| KiCad symbol | `Diode:1N5819WS` (footprint field `Diode_SMD:D_SOD-323`), or `Device:D_Schottky`: **pin 1 = K, pin 2 = A** |
| KiCad footprint | `Diode_SMD:D_SOD-323` — pad 1 at x = -1.05, pad 2 at x = +1.05, 0.6 x 0.45. **Pad 1 = cathode** (KiCad diode convention, matches the symbols above). **MATCH** (datasheet: body 1.40-1.80 x 1.10-1.45, lead span 2.50-2.80, lead width 0.20-0.40) |
| Max height | **1.10 mm** (READ) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/eaf5c2f6bac84f09aa7fa91daf61fc91.pdf?productCode=C64886 |

Power limit: 250 mW means keep the continuous current to roughly 0.5 A in SOD-323. Use `D_SOD-123` with B5819W (C8598, JLC basic, NOT READ) if you want more margin.

## 10. Yellow 0603 LED

| Item | Value |
|---|---|
| MPN | 19-213/Y2C-CQ2R2L/5T (Everlight) |
| LCSC | **C2986025**, stock about 25 k, $0.020 @20. (C72038, the /3T reel of the same LED, and KENTO KT-0603Y C2287 are both out of stock) |
| Optical (READ) | Dominant wavelength **585.5-591.5 nm**, peak 591 nm, 90-180 mcd @20 mA. This is yellow, at the short end of the 590-605 nm request |
| Electrical (READ) | **Vf 1.70-2.30 V @20 mA**, IF max 25 mA. For an indicator run 2-5 mA: from 3.3 V use 680 ohm (about 2 mA) to 330 ohm (about 4 mA) |
| KiCad footprint | `LED_SMD:LED_0603_1608Metric` — pad 1 at x = -0.7875, pad 2 at +0.7875, 0.875 x 0.95. **MATCH** (Everlight suggests pads about 0.75 x 0.9, marked "reference only"; body 1.6 x 0.8) |
| Cathode | KiCad **pad 1 = cathode (K)**, pad 2 = anode; `Device:LED` pin 1 = K, pin 2 = A. The Everlight drawing calls the **anode "1"** and the cathode "2" (cathode mark on the underside). Place by the cathode mark and check the JLCPCB placement preview |
| Max height | 0.6 +/-0.1 -> **0.7 mm** (READ) |
| Source | https://www.everlighteurope.com/custom/files/datasheets/DSE-0025638.pdf |

## 11. Side-actuated tactile switch

| Item | Value |
|---|---|
| MPN | SKRTLAE010 (Alps Alpine) |
| LCSC | **C110293**, stock about 19 k, $0.145 @5, $0.118 @50 |
| Specs (READ) | Side push, 1.6 N, 0.2 mm travel, 50 mA 12 V DC max, 100,000 cycles, with guide bosses |
| Terminals (READ) | Terminals 1 and 3 (outer) are internally common; terminal 2 (centre) is the other contact |
| KiCad footprint | `Button_Switch_SMD:SW_Push_1P1T-MP_NO_Horizontal_Alps_SKRTLAE010` — pads **"1"** (two outer pads, x = +/-1.225, 0.75 x 1.8), **"2"** (centre, 0.6 x 1.8), **"MP"** x 2 (x = +/-1.85, 1.3 x 0.9), 2 x NPTH dia 0.9 at +/-2.125. **MATCH** |
| Footprint check (READ) | Alps land drawing: outer signal lands 0.75 wide, 3.2 over the outside; centre land 0.6; all 1.8 long; boss holes 2 x dia 0.9 on 4.25 pitch level with the end of the signal lands; frame lands 1.3 wide, 5.0 over the outside, bottom edge 1.5 from the signal lands. Only difference: KiCad frame pads are 0.9 tall where the drawing shows 1.2, which keeps copper clear of the boss holes |
| Symbol | `Switch:SW_Push` (pins 1, 2). MP pads get no net unless you pick a symbol with an MP pin |
| Size / height | 4.5 x 3.4 footprint (3.55 with plunger), **3.3 mm** tall, plunger axis 1.7 mm above the PCB; bosses go 0.45 mm into the board (READ) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/776a4001117146b9aca9bcb4d41038c0.pdf?productCode=C110293 |

## 12. SMD sounder

| Item | Value |
|---|---|
| MPN | PKMCS0909E4000-R1 (Murata), piezo, external drive |
| LCSC | **C910763**, stock **583**, $0.74 @10. A search result says Murata lists it as "to be discontinued" (not checked on Murata's site) |
| Specs (READ) | 9.0 x 9.0 x **1.9 mm max**, 65 dB min @ +/-1.5 Vo-p, 4.0 kHz square, 10 cm; max input +/-12.5 Vo-p; -40 to +85 C |
| KiCad footprint | `Buzzer_Beeper:Buzzer_Murata_PKMCS0909E` — pads 1 and 2 at x = +/-4.35, 1.3 x 3.4. **MATCH** (Murata land pattern: 10.0 over the outside, 7.4 between, 3.4 tall) |
| Symbol | `Device:Buzzer` (1 = +, 2 = -); the piezo element is not polarised |
| Drive (Murata sounder FAQ, READ via page summary) | **Direct from a GPIO is allowed**: series resistor about **470 ohm to 1 k** between the pin and the sounder, other terminal to GND, drive with a 4 kHz square wave. No flyback diode is needed (it is a capacitive, not an inductive, load). For more volume use a transistor/FET switch to VBAT with a **680 ohm to 1 k resistor in parallel** with the sounder to discharge it; an optional Zener across it protects the transistor. Do not leave DC across it |
| Louder option | Two GPIOs driven in antiphase (bridge) doubles the swing to about 6.6 Vpp without extra parts |
| Not verified | CUI CMT-8504-100-SMT (stock footprint `MagneticBuzzer_CUI_CMT-8504-100-SMT`, 4 pads at +/-3.5, 2.5 x 2.5): not found on LCSC, datasheet NOT READ, and it is taller than 3 mm as far as I know. A magnetic type would need an NPN/NMOS switch plus a flyback diode. Huaneng MLT-8530 (C94599, 8.5 x 8.5 mm, stock 74 k, $0.16) is the common cheap magnetic part but has no stock footprint and was not checked |
| Sources | https://datasheet.lcsc.com/datasheet/pdf/68ecee76a59241f9b49d94957d1d10cd.pdf?productCode=C910763 , https://www.murata.com/en-us/support/faqs/sound/sounder/char/sch0001 |

## 13. Ambient light sensor (analog phototransistor)

The KiCad library has no footprint or symbol for TEMT6000X01 (4 x 2 x 1.05 mm, C94098, $0.85 @10) or ALS-PT19. Two workable options:

### Option A — Osram SFH 3710 (exact stock footprint)

| Item | Value |
|---|---|
| MPN | SFH 3710 (LCSC lists "SFH3710-Z") |
| LCSC | **C129152**, stock about 4.9 k, $1.42 @10 |
| KiCad footprint | `OptoDevice:Osram_SFH3710` — pads 1, 2 at x = +/-1.1, 1.0 x 1.25. **MATCH** (Osram recommended pad: 1.0 x 1.25, 3.2 over the outside) |
| Pinout (READ) | Two terminals, the datasheet has **no pin numbers**, only a "collector mark" on one end. The KiCad footprint does not label which pad is the collector. Use `Device:Q_Photo_NPN` (1 = C, 2 = E) and place the collector-marked end on pad 1 |
| Electrical (READ) | Vce max 5.5 V, Ic max 20 mA, peak sensitivity 570 nm. Photocurrent @1000 lx (std. light A, 5 V): 220 / 350 / 570 uA typ for groups -2 / -3 / -4 |
| Load resistor | Collector to 3.3 V, emitter to ADC and RL to GND. 4.7 k gives about 1.0-2.7 V at 1000 lx depending on group; 10 k for more indoor sensitivity (saturates near 600-1500 lx). Add 100 nF across RL |
| Max height | **0.95 mm** (READ) |
| Source | https://datasheet.lcsc.com/datasheet/pdf/ac335a0405c03dfdb8ff31531f76b279.pdf?productCode=C129152 |

### Option B — Everlight ALS-PT19-315C/L177/TR8 (cheap, near-match stock footprint)

| Item | Value |
|---|---|
| LCSC | **C146233**, stock about 8.6 k (JLCPCB about 22 k), $0.112 @5, $0.088 @50 |
| Pinout (READ) | **1 = collector** (end with the collector mark / green paint), **2 = emitter** |
| Package (READ) | 1.7 x 0.8 x 0.6 mm. Recommended pads: two 0.8 x 0.8 lands on **1.5 mm centres** |
| KiCad footprint | No dedicated one. `LED_SMD:LED_0603_1608Metric` (0.875 x 0.95 pads on 1.575 centres) is within 0.04 mm per side of the recommendation and is usable. For an exact pattern draw two 0.8 x 0.8 pads at x = +/-0.75 |
| Symbol | `Device:Q_Photo_NPN` (1 = C, 2 = E) |
| Electrical (READ) | VCC 2.5-5.5 V. Light current 15 uA typ @100 lx, 150 uA typ @1000 lx (white LED / fluorescent), 520 uA typ @1000 lx incandescent. Output saturates at about VCC - 0.4 V. Peak 630 nm, range 390-700 nm |
| Load resistor | Collector to 3.3 V, emitter to ADC and RL to GND. **RL = 10 k** gives about 0.15 V @100 lx and 1.5 V @1000 lx. Use 4.7 k if it must not saturate in sunlight-heavy conditions. 100 nF across RL |
| Max height | **0.6 mm** (READ) |
| Source | https://en.everlight.com/wp-content/plugins/ItemRelationship/product_files/pdf/ALS-PT19-315C-L177-TR8_V8.pdf |

## 14. Passives

Footprints `Resistor_SMD:R_0402_1005Metric` (pads 0.54 x 0.64 at +/-0.51), `Capacitor_SMD:C_0402_1005Metric` (0.56 x 0.62 at +/-0.48) and `Capacitor_SMD:C_0603_1608Metric` (0.9 x 0.95 at +/-0.775) are the standard IPC-7351 nominal patterns and are appropriate. All C-numbers below were confirmed against the LCSC API (MPN and package returned as shown). Part datasheets were NOT READ; heights are typical values.

| Value | Package | MPN | LCSC | Stock | Price | JLC |
|---|---|---|---|---|---|---|
| 10 k 1 % | 0402 | 0402WGF1002TCE (UNI-ROYAL) | **C25744** | 9.5 M | $0.0010 @100 | basic |
| 5.1 k 1 % | 0402 | 0402WGF5101TCE | **C25905** | 2.7 M | $0.0008 @100 | basic |
| 100 k 1 % | 0402 | 0402WGF1003TCE | **C25741** | 3.8 M | $0.0010 @100 | basic |
| 220 k 1 % | 0402 | 0402WGF2203TCE | **C25767** | 138 k | $0.0013 @100 | preferred (not basic) |
| 1 k 1 % | 0402 | 0402WGF1001TCE | **C11702** | 12 M | $0.0010 @100 | basic |
| 68 ohm 1 % | 0402 | 0402WGF680JTCE | **C25131** | 136 k | $0.0011 @100 | not confirmed |
| 4.7 k 1 % | 0402 | 0402WGF4701TCE | **C25900** | 4.9 M | $0.0012 @100 | basic |
| 100 nF 16 V X7R | 0402 | CL05B104KO5NNNC (Samsung) | **C1525** | 9.6 M | $0.0021 @100 | basic |
| 1 uF 25 V X5R | 0402 | CL05A105KA5NQNC | **C52923** | 340 k | $0.0054 @100 | basic |
| 10 uF 10 V X5R | 0603 | CL10A106KP8NNNC | **C19702** | 856 k | $0.0114 @20 | basic |

Typical heights: 0402 resistor 0.35 mm, 0402 capacitor 0.5-0.55 mm, 0603 10 uF 0.8-0.9 mm.

Derating reminder: a 10 uF 0603 X5R 10 V part loses a large share of its capacitance at 4-5 V bias; the TP4056 circuit shows 10 uF on both VCC and BAT.

## Height budget (tallest first)

| Part | Height (mm) |
|---|---|
| JST S2B-PH-SM4-TB | 5.5 |
| SKRTLAE010 | 3.3 |
| HRO TYPE-C-31-M-12 | 3.26 |
| PKMCS0909E4000-R1 | 1.9 |
| TP4056 ESOP-8 | 1.7 |
| SOT-23-5 / SOT-23-6 parts | 1.45 |
| SOT-23 FETs | about 1.25 (not read) |
| 8205A TSSOP-8 | 1.2 |
| B5819WS SOD-323 | 1.1 |
| SFH 3710 / ALS-PT19 | 0.95 / 0.6 |
| LED 0603 | 0.7 |

## What was not verified

- DW01A (PUOLOP) package outline: the PDF contains no mechanical drawing.
- AO3400A / AO3401A pin numerals and package height: the AOS datasheets label G/S/D on the outline but give no pin numbers or dimensions.
- ME6211 CE thresholds: read from badly extracted table text.
- TECH PUBLIC 8205A, 1N5819WS (Hottech), B5819W SOD-123, XYECONN JST clone, YONGYUTAI DW01A, CUI CMT-8504-100-SMT, MLT-8530, TEMT6000X01 land pattern: datasheets not read or not dimension-checked.
- Murata discontinuation status and the JLCPCB "basic" flags come from third-party pages.
- JST PH battery polarity: sources disagree on pin numbering; the physical orientation given above is from a forum post, not from a battery vendor's drawing.
- SFH 3710: which KiCad pad corresponds to the collector is not marked in the footprint.
