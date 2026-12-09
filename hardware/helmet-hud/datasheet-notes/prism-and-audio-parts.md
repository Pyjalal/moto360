# Prism, lens, audio amp, speaker and connector parts

Research date: 2026-12-09. Evidence labels used throughout:

- **[DS]** read directly from the manufacturer datasheet / drawing (PDF opened and read)
- **[KiCad]** read from the local KiCad 10.0.8 library files
- **[snippet]** from web-search result summaries of the product page (page itself not opened; Thorlabs and LCSC pages returned no content to the fetcher)
- **[calc]** computed here
- **[memory]** not checked in this session

Prices and stock are snapshots and move; re-check before ordering.

---

## 0. Headline finding (optics)

With a 30 mm focal length lens the 11.18 x 5.58 mm OLED subtends about **21.2 x 10.7 deg**. Seen from an eye 30 mm behind a 12.7 mm cube, a 10.16 mm clear aperture only passes about **15 deg (eye centred) and about 8 deg with +/-3 mm eye movement**. A 10 mm or 12.7 mm cube with a 12.7 mm lens therefore **cannot show the whole 64x32 image at 30 mm eye relief**; the full image with a +/-3 mm eyebox needs roughly a **20 mm cube and a 21 mm clear-aperture (25.4 mm) lens**. See section 2 for numbers and options.

---

## 1. Cube beamsplitter

| | Low-cost pick | Catalogue pick |
|---|---|---|
| Part | Generic "50:50 Beam Splitter Cube 10mm K9 Optical Prism", AliExpress item 3256801130089726 | Thorlabs **BS004** (12.7 mm) / **BS010** (10 mm), 400-700 nm non-polarizing cube |
| Size | 10 x 10 x 10 mm | BS004: 12.7 mm (1/2"); BS010: 10 mm |
| Size tolerance | Sibling listing (item 2255801139981510) states +/-0.1 mm; this listing says "+/-0.01" (almost certainly a typo). Angle 3 arcmin, 60/40 scratch-dig | +0.0 / -0.2 mm (all sizes in the family) |
| Clear aperture | not published (assume 9 mm) | BS010 > 8.0 x 8.0 mm; BS004 > 10.16 x 10.16 mm |
| Split | "50:50", 400-700 nm, no tolerance or face AR coating stated | T = 47 +/-10 %, R = 47 +/-10 %, T+R > 85 %; faces AR < 0.5 % avg |
| Glass | K9 | N-BK7 |
| Price | USD 21.22 (sibling listing USD 17.04; eBay US-stock 10 mm K9 cube USD 20.69) | BS004 USD 209.72; BS010 USD 191.94 |
| URL | https://www.aliexpress.us/item/3256801130089726.html | https://www.thorlabs.com/item/BS004 , family page https://www.thorlabs.com/non-polarizing-cube-beamsplitters-400---700-nm |

All of the above is **[snippet]**. Other catalogue reference: Edmund Optics #32-601, 10.0 x 10.0 x 10.0 +/-0.10 mm, N-BK7, 50R/50T +/-5 %, 60-40, USD 213 (https://www.edmundoptics.com/p/10mm-50r50t-standard-cube-beamsplitter/2441/) [snippet].

Notes:
- The task brief called BS004 a 10 mm part; it is the 12.7 mm one. BS010 is the 10 mm one.
- Catalogue cubes are about 10x the cost of generic ones. No low-cost catalogue (Surplus Shed / Knight) cube was found in this session.
- For CAD use a nominal cube with a pocket of nominal +0.15 mm and a compliant retainer; generic cubes may also have 0.2-0.5 mm edge chamfers (not published).
- 20 mm generic K9 cubes exist in the same AliExpress "10-50 mm" listing family (price for 20 mm not captured).

---

## 2. Lens

### Chosen lens (dimensions verified, but not under USD 10)

**Thorlabs LA1289** N-BK7 plano-convex, uncoated [snippet of Thorlabs catalogue table]
- Diameter 12.7 mm (1/2"); focal length 29.9 mm (nominal 30); radius 15.5 mm
- Centre thickness 3.2 mm; edge thickness 1.8 mm; back focal length 27.8 mm
- Price USD 24.14 (LA1289-A with 350-700 nm AR: USD 36.86)
- https://www.thorlabs.com/item/LA1289 ; table https://www.thorlabs.com/n-bk7-plano-convex-lenses-uncoated?pn=LA1289
- Diameter/thickness tolerance for this size not confirmed (page lists +0.0/-0.1 mm dia and +/-0.1 mm thickness as one of two classes).

Near-equivalents with the same geometry [snippet]:
- Edmund 12.0 mm x 30.0 mm uncoated PCX: CT 3.00 +/-0.05, ET 1.79, R 15.50 (CAD 45.85)
- Edmund 12.5 mm x 30.0 mm uncoated PCX: CT 2.70 +/-0.05, ET 1.39
- Ross Optical L-PCX082: 12 mm, EFL 30, CT 3.0, ET 1.8, BFL 28.02 (quote only)
- Thorlabs LA1560 (12.7 mm, f 24.9, R 12.9, CT 3.5, ET 1.8, BFL 22.6, USD 24.54); LA1074 (f 19.9, CT 4.0, ET 1.8, BFL 17.3)

**Under-USD-10 lens: NOT FOUND with published dimensions.** Surplus Shed searches returned no 12-15 mm / 30-40 mm FL PCX. Generic 12 mm or 12.7 mm f = 30 mm K9 plano-convex lenses (AliExpress, a few USD) will have practically the same geometry as the catalogue parts above (R about 15.5 mm, CT about 3.0-3.2, ET about 1.8) because the geometry follows from diameter, focal length and index, but no specific listing was verified. Design the lens seat for 12.7 mm (+0.1) diameter, 1.8 mm edge, 3.2 mm centre and allow shimming.

### Focus distances (thin lens, f = 29.9 mm) [calc]

OLED distance s = f*L / (f + L), L = virtual image distance from the lens.

| Virtual image at | s, OLED to principal plane | OLED emitting surface to lens **plano face** (plano side facing OLED) |
|---|---|---|
| infinity | 29.90 mm | 27.80 mm (= BFL) |
| 2 m | 29.46 mm | **27.36 mm** |
| 1 m | 29.03 mm | **26.93 mm** |

- Principal plane sits CT/n = 3.2/1.517 = 2.1 mm inside the lens from the plano face, hence the 2.1 mm offset.
- Orientation: curved side toward the cube/eye, plano side toward the OLED.
- 2 m to 1 m is only 0.43 mm of travel; infinity to 2 m is 0.44 mm. Provide at least +/-1 mm of focus adjustment (lens focal tolerance about +/-1 % = +/-0.3 mm, OLED cover glass adds an unknown optical shift of about 1/3 of its thickness, plus print tolerance).
- Measuring L from the eye instead of the lens changes s by about 0.01 mm; ignore.

### Angular size of the 11.18 x 5.58 mm active area [calc]

- Horizontal: 2*atan(5.59/29.9) = **21.2 deg**
- Vertical: 2*atan(2.79/29.9) = **10.7 deg**
- Diagonal: 2*atan(6.25/29.9) = **23.6 deg**
- One pixel (0.175 mm pitch): about 0.33 deg (20 arcmin), i.e. visibly blocky but legible.

### Required apertures [calc]

Window rule: full width needed at a plane a distance D (air-equivalent) from the eye = 2*(e + D*tan(half-angle)), e = eye decentre.
Assumptions: eye 30 mm behind cube rear face; cube glass path 12.7 mm = 8.4 mm air-equivalent (n 1.517); lens 1 mm beyond the cube; half-angles 10.6 deg (H) and 5.33 deg (V).

| Plane | D | Needed H x V, e = +/-3 mm | Needed H x V, eye centred (e = 0) |
|---|---|---|---|
| Cube exit face (toward eye) | 30 mm | 17.2 x 11.6 mm | 11.2 x 5.6 mm |
| Cube lens-side face | 38.4 mm | 20.4 x 13.2 mm | 14.4 x 7.2 mm |
| Lens clear aperture | 39.4 mm | 20.7 x 13.4 mm | 14.7 x 7.4 mm |

So for the whole image with +/-3 mm eye movement: **cube about 20 mm, lens clear aperture about 21 mm (use a 25.4 mm lens)**.

What a small cube actually gives (limiting plane = lens-side face / lens):

| Cube / lens | Clear aperture | Visible field, eye centred | Visible field with +/-3 mm |
|---|---|---|---|
| 12.7 mm cube (CA 10.16) + 12.7 mm lens | 10.16 mm | 15.1 deg (of 21.2 H; all of 10.7 V with +/-1.5 mm V eyebox) | 6.2 deg |
| 10 mm cube (CA assumed 9) | 9 mm | 13.6 deg | 4.6 deg |

Options, in order of least redesign:
1. Rotate the OLED so its 5.58 mm axis is the one with the least margin, and accept that only about 70 % of the long axis is visible at once (use a 44x32 px central region for critical info) with a 12.7 mm cube.
2. Move to a 20 mm cube and a 25.4 mm lens, f = 35-40 mm (shrinks the image to about 18-16 deg H and relaxes apertures); pod grows to about 22 x 22 mm section.
3. Longer focal length with the 12.7 mm cube: to fit 10.16 mm CA with +/-1.5 mm eyebox needs f about 60 mm; with +/-3 mm needs f about 100 mm (pod too long).
4. Reduce eye relief (cube closer than 30 mm) if the visor geometry allows; every mm closer helps.

---

## 3. MAX98357A (I2S class-D amplifier, TQFN-16 3x3)

Datasheet: Maxim 19-6779 Rev 7 (2/16), read from https://cdn-shop.adafruit.com/product-files/3006/MAX98357A-MAX98357B.pdf (official: https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf , timed out here).

### Sourcing [snippet]
- **MAX98357AETE+T, LCSC C910544**, https://www.lcsc.com/product-detail/C910544.html
- Price snapshots: USD 1.33 (1+), 1.16 (10+), 1.01 (30+), 0.89 (100+). Stock snapshots disagree (925 to 30,860) but all show in stock. No alternative needed; confirm live stock.

### Pin table [DS p.15] and KiCad symbol check [KiCad]

| Pin | Datasheet name | Function | KiCad `Audio:MAX98357A` |
|---|---|---|---|
| 1 | DIN | Digital audio data in | DIN, matches |
| 2 | GAIN_SLOT | Gain select (I2S) / TDM slot | GAIN_SLOT, matches |
| 3 | GND | Ground | GND, matches |
| 4 | SD_MODE (active low) | Shutdown and channel select | ~{SD_MODE}, matches |
| 5 | N.C. | No connection | NC, matches |
| 6 | N.C. | No connection | NC, matches |
| 7 | VDD | Supply | VDD, matches |
| 8 | VDD | Supply | VDD, matches |
| 9 | OUTP | Speaker + | OUTP, matches |
| 10 | OUTN | Speaker - | OUTN, matches |
| 11 | GND | Ground | GND, matches |
| 12 | N.C. | No connection | NC, matches |
| 13 | N.C. | No connection | NC, matches |
| 14 | LRCLK | Frame clock | LRCLK, matches |
| 15 | GND | Ground | GND, matches |
| 16 | BCLK | Bit clock | BCLK, matches |
| EP (17) | EP | Not internally connected; solder to ground plane for heat | "PAD" pin 17, wire to GND |

All 16 pins of the stock KiCad symbol match the datasheet. (Symbol description says "TQFP-16", a harmless typo.)

### Footprint check
- Datasheet [DS p.35]: package code **T1633+4**, outline 21-0136, land pattern **90-0031**.
- Outline 21-0136 table [DS p.37, small print read from page image, medium confidence]: body 3.00 +/-0.10 square, pitch 0.50, lead width b 0.20-0.30, lead length L 0.30-0.50 (16L), height 0.70-0.80, exposed pad D2 = E2 = 0.95 / 1.10 / 1.25 mm for T1633-4 (T1633-5 has the same pad, L 0.25-0.45).
- KiCad `Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm` [KiCad]: generated from 21-0136 **T1633-5** / land pattern 90-0032; pads 0.825 x 0.25 at +/-1.4375, pitch 0.5, EP 1.23 x 1.23. This is the footprint the KiCad symbol already points to.
- Verdict: EP 1.23 covers the 1.25 max pad; lead pads span 1.025-1.85 mm from centre and cover the 1.1-1.5 mm lead. **Use the EP1.23x1.23 footprint** (not the EP1.6x1.6 one, which is for a Diodes part and would bridge to the leads' inner ends less safely). Land pattern 90-0031 itself was not opened (analog.com timed out) so the 90-0031 vs 90-0032 difference is unverified; since the EP is electrically unconnected the risk is low.

### SD_MODE [DS p.7, p.17-18]

Internal pulldown 100 k (92-108 k). Comparator trip points: B0 0.08 / 0.16 / 0.355 V, B1 0.65 / 0.77 / 0.825 V, B2 1.245 / 1.4 / 1.5 V (min/typ/max).

| SD_MODE voltage | Mode | Guaranteed window |
|---|---|---|
| below B0 | Shutdown | < 0.08 V |
| B0 to B1 | (Left + Right)/2 | 0.355 - 0.65 V |
| B1 to B2 | Right channel | 0.825 - 1.245 V |
| above B2 | Left channel | > 1.5 V |

Datasheet resistor formulas (series/pull-up resistor from logic level VDDIO): R_SMALL (right) = 94.0 x VDDIO - 100 k; R_LARGE (mono mix) = 222.2 x VDDIO - 100 k. Table 6: 3.3 V -> R_SMALL 210 k, R_LARGE 634 k; 1.8 V -> 69.8 k, 300 k.

Wiring values:
- **Left channel**: SD_MODE direct to a 3.3 V GPIO or to VDD (any series R below about 100 k works; datasheet suggests about 2 k series if VDDIO can exceed VDD, because abs max is VDD + 0.3 V). GPIO low = shutdown.
- **(L+R)/2 from a 3.3 V GPIO**: 634 k (datasheet value); 620 k or 680 k also inside the window.
- **(L+R)/2 from a raw 3.3-4.2 V battery rail** [calc with 92-108 k pulldown]: **680 k** gives 0.39-0.58 V across the whole range (634 k gives 0.42-0.61 V, also valid but closer to the upper limit; 750 k is too close to the lower limit). Formula values: 3.7 V -> 722 k, 4.2 V -> 833 k.
- **Right channel from 3.3-4.2 V**: 270 k (0.84-1.20 V, narrow margin); from 3.3 V GPIO: 210 k.
- Simplest: firmware writes the same mono sample to both I2S channels, SD_MODE driven straight from a GPIO (left mode), so no precision resistor is needed and the GPIO doubles as shutdown.

### GAIN_SLOT [DS p.5, p.7]

| GAIN_SLOT connection | Gain |
|---|---|
| GND through 100 k | 15 dB |
| GND | 12 dB |
| Unconnected | 9 dB |
| VDD | 6 dB |
| VDD through 100 k | 3 dB |

### Supply, decoupling, power, clocks [DS]
- VDD 2.5-5.5 V (UVLO 1.8 V typ, 2.3 V max). A 3.0-4.2 V Li-ion cell can feed it directly.
- Decoupling: 0.1 uF + 10 uF from VDD to GND at the IC; more bulk if supply traces are long. No output filter needed; speaker inductance should exceed 10 uH. Use wide OUTP/OUTN traces.
- Output power into 8 ohm + 68 uH (gain 12 dB): **0.77 W at 1 % THD+N and 0.93 W at 10 % at VDD = 3.7 V**; 1.4 W / 1.8 W at 5 V. Into 4 ohm at 5 V: 2.5 W / 3.2 W. Current limit 2.8 A typ. Efficiency 92 %.
- Quiescent 2.4 mA typ (2.85 max) at 3.7 V; 2.75 mA at 5 V.
- **BCLK stopped: automatic standby, outputs high-impedance, 340 uA typ (400 uA max).** Full shutdown (SD_MODE low): 0.6 uA typ, 2 uA max. Turn-on time 7 ms typ.
- Do not remove LRCLK while BCLK is running (can give a large DC output). Stop BCLK first or pull SD_MODE low.
- No MCLK. BCLK must be 32x, 48x or 64x LRCLK. LRCLK supports only 8, 16, 32, 44.1, 48, 88.2, 96 kHz; **11.025, 12, 22.05 and 24 kHz are not supported** (matters for voice-prompt sample rates).
- Logic thresholds: VIH 1.3 V min, VIL 0.6 V max, so 3.3 V ESP32-C3 GPIOs are fine at any VDD.
- I2S, 16/24/32-bit; MAX98357A left word when LRCLK low (standard I2S). The B version is left-justified; do not substitute.

---

## 4. Speakers

### Main pick: Visaton K 28 WP, 8 ohm (art. no. 2909) [snippet, distributor pages]
- Diameter 28 mm, overall depth 5.5 mm (includes 0.7 mm flange), magnet 16 mm, 7 g
- 8 ohm, 1 W nominal / 2 W max, 75-76 dB (1 W / 1 m, sources differ), 300 Hz-20 kHz, resonance 700 Hz, IP65, Mylar cone
- Baffle cut-out: sources conflict (21 mm vs 24 mm); check the Visaton PDF
- Price: LCSC C3311617 from USD 3.57 (out of stock in snapshot); EUR 4.01-4.44 at EU resellers; Farnell EUR 6.75; Newark USD 9.21
- https://www.lcsc.com/product-detail/C3311617.html ; datasheet https://www.visaton.de/sites/default/files/dd_product/K%2028%20WP_2909_2910_0.pdf (not opened). Art. 2910 is the 50 ohm version; do not order it.

### Larger option: Visaton K 36 WP, 8 ohm [snippet]
- Diameter 36 mm, depth 6 mm, 10 g, 1 W / 2 W max, 77 dB, resonance 550 Hz, 300 Hz-20 kHz, IP65
- JLCPCB/LCSC C3311904 (USD 1.49-3.85 range shown); RS GBP 7.24. https://jlcpcb.com/partdetail/Visaton-K_36_WP_8OHM/C3311904

Other thin 40 mm parts seen [snippet]: PUI AS04008PR-R round 40 x 6.5 mm, 0.5 W, 94 dB but 700 Hz-4.8 kHz only; PUI AS04008CO-R oval 40 x 20 x 5.8 mm, 2 W, 83 dB.

### Tiny alternative: Same Sky (CUI) CMS-15118D-L100 [snippet]
- 15 x 11 x 3.0 mm, 8 ohm, 0.7 W nominal / 1 W max, 91 dB at 0.7 W / 0.1 m (about 71 dB referred to 1 m), resonance 500 Hz, 425 Hz-10 kHz, wire leads (-SP = solder pads), needs a sealed back enclosure
- Sibling CMS-151135-078L100 is 15 x 11 x 3.5 mm; "-67" variants are IPX7
- Price not captured (DigiKey 102-4343-ND). https://www.sameskydevices.com/product/audio/speakers/miniature-(10-mm~40-mm)/cms-15118d-l100

At 3.7 V the amplifier delivers about 0.77 W, inside the rating of all of the above; with the 0.7 W tiny speaker keep gain at 6-9 dB or limit digital level.

---

## 5. JST SH 1.0 mm connectors

Drawing: JST SH catalogue https://www.jst-mfg.com/product/pdf/eng/eSH.pdf [DS, read].

| | 4-pin | 2-pin |
|---|---|---|
| Part | SM04B-SRSS-TB(LF)(SN) | SM02B-SRSS-TB(LF)(SN) |
| LCSC [snippet] | **C160404** | **C160402** |
| Price [snippet] | USD 0.215 (5+), 0.174 (50+); another snapshot 0.264 (5+) | USD 0.133 (5+), 0.110 (50+) |
| Header A (pin 1 to last pin) / B (body width) [DS] | 3.0 / 6.0 mm | 1.0 / 4.0 mm |
| Mating housing [DS] | SHR-04V-S (5.0 wide) or -S-B (7.0) | SHR-02V-S (3.0) or -S-B (5.0) |

Common side-entry dimensions [DS]: header height 2.9 mm; header depth 4.25 mm; **mated height 2.95 mm (reference)**; mated depth 6.25 mm (reference, header + housing, excluding wire bend); housing 2.8 mm high x 5.0 mm long. Rating 1.0 A (AWG 28), 50 V, wire AWG 32-28, insulation OD 0.4-0.8 mm, -25 to +85 C. Reels of 3,000.

### Footprint check against the JST PC board layout [DS vs KiCad]

| Feature | JST drawing | KiCad `JST_SH_SM0xB-SRSS-TB_1x0x-1MP_P1.00mm_Horizontal` |
|---|---|---|
| Signal pad pitch | 1.0 +/-0.05 | 1.00 |
| Signal pad size | 0.6 x 1.55 (5.55 - 4.0) | 0.6 x 1.55 |
| Mounting pad size | 1.2 x 1.8 | 1.2 x 1.8 |
| End pin centre to MP centre (x) | 0.7 + 1.2/2 = 1.3 | 4-pin: 2.8 - 1.5 = 1.3; 2-pin: 1.8 - 0.5 = 1.3 |
| Signal pad centre to MP centre (y) | (4.0 + 5.55)/2 - 0.9 = 3.875 | -2.0 to +1.875 = 3.875 |
| Pad positions | | 4-pin: pads 1-4 at x = -1.5, -0.5, +0.5, +1.5, y = -2.0; MP at (+/-2.8, +1.875). 2-pin: pads at x = -0.5, +0.5; MP at (+/-1.8, +1.875) |

**Both footprints match the JST drawing exactly.** Courtyard of the 4-pin is about 7.8 x 6.56 mm (x +/-3.9, y -3.28 to +3.28).

Pin 1: KiCad pad 1 is the most negative x pad (left) when the signal pads are at the top (-y) and the mounting tabs / cable opening are at the bottom (+y), viewed from the component side. This agrees with the JST layout's "No. 1 circuit" marker and with the triangle mark on the SHR housing.

### Ready-made 4-wire cable
- SparkFun Qwiic Cable 100 mm, **PRT-14427** (about USD 1-2.50) [snippet]; 200 mm is PRT-14428 and 50 mm PRT-14426 [memory]. Adafruit STEMMA QT equivalents: 4210 (100 mm), 4401 (200 mm) [memory].
- Colour / pin order [snippet, SparkFun Qwiic convention]: **pin 1 black = GND, pin 2 red = 3.3 V, pin 3 blue = SDA, pin 4 yellow = SCL**. Board connector per SparkFun is SM04B-SRSS-TB, cable housing SHR-04V-S.
- These cables are wired pin 1 to pin 1 [memory]; confirm with a meter before powering the OLED pod. Wire is AWG 28; SparkFun-ecosystem guidance is to stay below about 226 mA per cable, far above the OLED's needs.

---

## Unverified / open items

1. No lens under USD 10 with published dimensions was found; LA1289 (USD 24.14) is the verified reference geometry.
2. Thorlabs, Edmund, LCSC, AliExpress, Visaton and Same Sky figures are from search snippets, not the opened pages. Generic cube tolerance, coating and chamfers are effectively unknown until measured.
3. Maxim land pattern 90-0031 not opened; EP dimensions read from small print in the datasheet's outline table.
4. Visaton K 28 WP cut-out diameter (21 vs 24 mm) and SPL (75 vs 76 dB) conflict between resellers.
5. Tiny speaker price, Qwiic alternate part numbers and cable straight-through wiring are from memory.
6. OLED cover-glass thickness (affects focus offset by roughly a third of the thickness) not known.
7. The aperture calculation is geometric (point pupil); a real 3-4 mm pupil softens the window edge rather than cutting it sharply.
