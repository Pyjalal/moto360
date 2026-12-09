# Helmet HUD — mechanical / optical parts research

Researched 2026-12-09. All dimensions in mm unless stated.

Evidence labels used throughout:

- **[READ]** — taken from a datasheet PDF or vendor page that was actually opened and read.
- **[SNIPPET]** — taken from a search-engine summary of the vendor page; the page itself returned HTTP 403/429 or was not opened. Treat as probably right, verify before ordering.
- **[CALC]** — computed here from READ values.
- **[EST]** — engineering estimate, no source found.

---

## 0. Three things to know before drawing the casing

1. **The lens aperture, not the OLED, limits what the rider sees.** A 12 mm lens (11 mm clear aperture) viewed from ~90 mm away subtends only ~7 deg. The 0.49" OLED through a 36 mm lens subtends ~17.6 x 8.9 deg. From one eye position only about 40 % of the display width (~25 of 64 columns) and ~80 % of the height is visible at once. See section 7.4 for options. [CALC, eye distance is EST]
2. **Brightness is low.** The OLED is ~100 cd/m2 typical and its datasheet says "Sunlight Readable: No". After a clear polycarbonate combiner (~12 %) the image is ~10 cd/m2; with a 30R/70T beamsplitter ~25 cd/m2. It will only be legible against a dark background (chin bar interior / dusk / night). [READ + CALC]
3. **The optical path OLED -> lens is ~33-35 mm and the 1 m vs 2 m focus setting differ by only 0.6 mm.** The casing needs either +/-0.2 mm control of that path or a sliding/shimmed OLED or lens seat. [CALC]

---

## 1. OLED: 0.49" 64x32, SSD1306, I2C, 4-pin

Two documented variants of "the same" module exist. They share the glass panel (14.5 x 11.6) but differ in PCB outline, PCB thickness and where the glass sits on the PCB. Draw the pocket for the one actually bought.

### 1a. Raystar REA006432A (= Winstar WEA006432A) — available in YELLOW and white

Source: datasheet PDF, contour drawing page 4 [READ]
https://www.raystar-optronics.com/upload_files/oled-display/64x32-oled-graphic-display/REA006432A-datasheet.pdf
Product page [READ]: https://www.raystar-optronics.com/oled-graphic-display-module/0.49-tiny-oled-display.html

| Item | Value |
|---|---|
| PCB outline | 14.85 +/-0.5 (W) x 16.6 +/-0.5 (H) |
| Total thickness (PCB + glass, no header) | 2.36 +/-0.3 |
| Glass panel | 14.5 +/-0.2 x 11.6 +/-0.2, sits 0.18 in from PCB left edge, top of glass 3.0 below PCB top (header) edge |
| Polariser | 13.5 +/-0.2 x 7.6 +/-0.2 |
| Viewing area (VA) | 12.58 x 6.58 |
| Active area (AA) | 11.18 x 5.58 |
| AA position | horizontally centred on PCB (AA left edge 1.66 from glass edge = 1.84 from PCB edge); AA top edge 1.51 below glass top = **4.51 below PCB top (header) edge**; AA centre = 7.43 from left, **7.30 from top** [CALC from drawing] |
| Pixel | 0.153 x 0.153 on 0.175 pitch |
| Header | 1x4, 2.54 pitch (3 x 2.54 = 7.62), row centre 1.5 from PCB top edge, first pin 3.62 from PCB side edge; pins protrude ~7.5 behind PCB (6 long + 2 body + 1.5) |
| Pin order | 1 GND, 2 VCC, 3 SCL, 4 SDA (viewed from the display side, left to right) |
| Bottom edge | 10 wide notch for the folded FPC, (2.43) each side; 2 x dia 0.8 locating holes on the back; no mounting holes |
| Unspecified tolerance | +/-0.3 |
| VCC | 2.8 min / 3.0 typ / 3.2 max (abs max 4.0 V) — **not 5 V tolerant** |
| Current | 13 mA typ, 26 mA max (50 % checkerboard, VCC = 3 V) |
| Luminance | not published in this datasheet |
| Temp | -40..+80 C operating |
| Emitting colours | **Yellow, White** (product page) |

Price: not published; distributor quote needed. Estimate USD 4-8 in small qty [EST].

### 1b. EastRising / BuyDisplay ER-OLEDM0.49-1W-I2C — white only, cheapest documented

Source: datasheet PDF, outline drawing page 6 [READ]
http://www.buydisplay.com/download/manual/ER-OLEDM0.49-1_Datasheet.pdf
Product page [READ]: https://www.buydisplay.com/i2c-white-0-49-inch-oled-display-module-64x32-arduino-raspberry-pi

| Item | Value |
|---|---|
| PCB outline | 15.0 +/-0.3 (W) x 16.0 +/-0.3 (H) |
| PCB thickness | 1.2 +/-0.15 |
| Total thickness PCB + glass | 2.8 +/-0.15 |
| Glass panel | 14.5 +/-0.2 x 11.6 +/-0.2; panel edge 2.4 +/-0.3 from PCB header edge |
| VA | 12.58 x 6.98; starts 3.21 +/-0.3 from header edge |
| AA | 11.18 x 5.58; starts **3.91 +/-0.3 from header edge**; AA centre = 7.5 from side, **6.70 from header edge** [CALC] |
| Pixel | 0.155 x 0.155 on 0.175 pitch |
| Header | 1x4, 2.54 pitch (7.62 span), 0.64 square pins, 6.0 +/-0.2 long, 2.5 plastic body, 1.5 +/-0.3 tail |
| Back-side component height | 1.8 (reference) |
| Pin order | 1 GND, 2 VCC, 3 SCL, 4 SDA |
| VDD | 3.0 min / 3.3 typ / 5.0 max (abs max 5.5 V) — has on-board regulator |
| Current | 16.5 mA typ, 20 mA max (3.3 V, 100 % pixels on); sleep 1 mA max |
| Luminance | 100 cd/m2 typ (product page); lifetime table quoted at 120 / 80 / 60 cd/m2 = 10k / 30k / 50k h |
| Temp | -40..+85 C; polariser max 80 C |
| Price | USD 2.65 (qty 1), 2.58 (10), 2.37 (100) |

### 1c. Variation summary (for a pocket that accepts either)

- PCB: 14.85-15.0 wide (tolerance up to +/-0.5) x 16.0-16.6 tall. Pocket 15.6 x 17.3 accepts both.
- Thickness PCB + glass: 2.36 +/-0.3 (Raystar, thin PCB) to 2.8 +/-0.15 (EastRising, 1.2 PCB). Allow 3.0.
- AA centre from header edge: 6.70 (EastRising) vs 7.30 (Raystar) — 0.6 mm difference, matters for optical axis alignment.
- Generic AliExpress/Amazon boards are sold as "15 x 16 x 2.5" [SNIPPET] and are most likely the EastRising-style layout; not verified.
- Bare panel (no PCB): 14.5 x 11.6 x 1.26, 14-pin 0.7-pitch solder FPC (Winstar WEO006432A) [SNIPPET]. Mounting the bare panel directly on the 50 x 18 PCB saves ~1.2-1.5 mm of stack height and the 2.54 header.
- Emitting layer is under the front glass (~0.5-0.7 glass + polariser). Apparent depth shift ~0.2 mm [EST]; covered by the focus adjustment.

### 1d. Yellow / amber

- **Yes, a yellow 0.49" 64x32 exists**: Raystar REA006432A / Winstar WEA006432A list "Yellow and White" [READ on Raystar page]. This is the direct answer; no need for a larger panel.
- Fallback, yellow 0.91" 128x32 SSD1306 I2C 4-pin: Raystar REA012832F / Winstar WEA012832F, module 35.8 x 12.0 x 2.41, AA 22.384 x 5.584, 0.175 pitch, colours white/yellow/sky blue [SNIPPET]. Generic yellow 0.91" boards are 38 x 12 [SNIPPET]. Note the AA is twice as wide, which makes the aperture problem in section 7.4 worse.
- "Yellow" PMOLED is a saturated yellow (~570-590 nm), not automotive amber.

---

## 2. Plano-convex lens

### 2a. Recommended (catalogue): Edmund Optics #33-352, 12.0 mm dia x 36.0 mm FL, uncoated N-BK7 PCX

Source [READ, UK page; US page returned 403]: https://www.edmundoptics.co.uk/p/120mm-dia-x-360mm-fl-uncoated-plano-convex-lens/3012/
US page: https://www.edmundoptics.com/p/120mm-dia-x-360mm-fl-uncoated-plano-convex-lens/3012/

| Item | Value |
|---|---|
| Diameter | 12.00 +0.0 / -0.025 |
| EFL | 36.00 @ 587.6 nm, +/-1 % |
| BFL | 34.02 (measured from the plano surface) |
| Centre thickness | 3.00 +/-0.05 |
| Edge thickness | 2.01 |
| Radius R1 | 18.61 |
| Clear aperture | 11.0 |
| Substrate | N-BK7 (n = 1.5168) |
| Price | GBP 26.20 qty 1-9 [READ]; USD 27.50 [SNIPPET] |

Premium variant: same lens with VIS 0 deg AR coating (Edmund product id 3014, https://www.edmundoptics.in/p/120mm-dia-x-360mm-fl-vis-0deg-coated-plano-convex-lens/3014/), same geometry; price not captured, expect ~USD 38-42 [EST]. AR coating gains ~7 % transmission and removes a faint ghost; not essential.

STEP/IGES files are downloadable from the Edmund page [SNIPPET].

### 2b. Alternatives at 12.7 mm (1/2")

| Part | Dia | EFL | CT | ET | BFL | Price | Evidence |
|---|---|---|---|---|---|---|---|
| Thorlabs LA1289 (N-BK7, uncoated) | 12.7 | 29.9 | 3.2 | 1.8 | 27.8 | USD 24.14 | SNIPPET (Thorlabs page would not render) |
| Edmund #37-802 (uncoated) | 12.7 | 30 | 2.7 | 1.34 | 28.22 | USD 31.75 | SNIPPET |
| Edmund #49-844 (uncoated) | 12.7 | 38.1 | 3.0 | 1.95 | 36.12 | USD 31.75 | SNIPPET |
| Thorlabs LA1304 (N-BK7) | 12.7 | 40 | not captured | not captured | not captured | ~USD 25 EST | part exists; specs NOT verified |

Thorlabs family: https://www.thorlabs.com/n-bk7-plano-convex-lenses-uncoated

### 2c. Low-cost option — NOT fully verified

No low-cost listing with a stated 12 mm diameter AND 30-40 mm focal length AND published thicknesses was found.

- AliExpress generic "K9 plano-convex experimental lens", diameters 5-12 mm, ~USD 1-3 each [SNIPPET]; and a K9 "laser focusing/collimating" listing in 8 / 10 / 12.7 mm with multiple focal lengths [SNIPPET]. Focal length options and thicknesses were not visible. https://www.aliexpress.com/w/wholesale-plano-lens.html
- Typical K9 D12-12.7 / f 30-40 geometry is CT 2.8-3.2, ET 1.8-2.0 (matches the catalogue parts above, K9 = Chinese BK7) [EST]. Diameter tolerance on generic lenses is typically +0/-0.1.
- Surplus Shed L14280: mounted PCX, 38 mm FL, 14 mm clear aperture, in an 18.5 dia x 5 thick anodised ring [SNIPPET] — too big for a 16 mm casing unless the ring is removed. https://www.surplusshed.com/pages/item/L14280.html

Recommendation: draw the lens seat for the Edmund #33-352 (12.00 dia, ET 2.01, CT 3.00) with a 12.1 bore; a generic 12 mm K9 f35-40 lens will drop into the same seat, and the focus adjustment absorbs the EFL difference.

---

## 3. Fold mirror (front-surface)

| Option | Size | Thickness | Coating | Price | Evidence |
|---|---|---|---|---|---|
| Edmund #48-406, 12.5 x 12.5 enhanced aluminium lambda/4 | 12.5 x 12.5 +/-0.25 | **2.00 +/-0.25** (Borofloat) | Ravg > 95 % 450-650 nm | GBP 51.20 qty 1-5 (~USD 60-65 EST) | READ https://www.edmundoptics.co.uk/p/125-x-125mm-enhanced-aluminum-lambda4-mirror/8654/ |
| Edmund #70-093 ultra-thin | 12.5 sq | 0.10 +/-0.01 | protected Al 400-700 nm | not captured | SNIPPET https://www.edmundoptics.com/p/125mm-sq-01mm-thick-enhanced-aluminum-ultra-thin-mirror/53433/ |
| FirstSurfaceMirror.com "Kaleidoscope" sheet, A grade | 12" x 16" sheet, cut yourself | 1 mm glass (tolerance not published) | aluminium first-surface (reflectivity not published on page; ~90-94 % typical EST) | USD 75.23 per sheet | READ https://www.firstsurfacemirror.com/product/12x16-kaleidoscope-first-surface-mirror-a-grade-1mm-thickness-glass/ |
| KaleidoscopesToYou custom cut | min side 12.7 (1/2") | 1.25 glass | first-surface | not shown | SNIPPET https://www.kaleidoscopestoyou.com/products/custom-cut-front-surface-mirror-strips |

Finding: **no catalogue 1 mm-thick ~12 mm first-surface mirror was found.** The catalogue part is 2 mm; a true 1 mm mirror is cut from kaleidoscope first-surface sheet (score lightly on the glass side, keep the film on). A 12" x 16" sheet yields several hundred 12 x 15 pieces, so cost per mirror is cents; the alternative for one-offs is a strip lot (24 x 1.125" x 5.5", USD 80.94 [SNIPPET]) or a custom-cut order.

Sizing: at 45 deg the mirror's long side must be >= 1.414 x beam height. To pass the full 11.18 x 5.58 active area the mirror needs roughly 13 x 12 (fold about the short axis) — draw the pocket for **12.5 x 15 x 1.0-2.0** and decide the thickness when the part is bought. [CALC]

---

## 4. Combiner

### 4a. Beamsplitter plate

Edmund Optics #35-932, 12.5 x 17.5 mm 30R/70T VIS plate beamsplitter [READ]
https://www.edmundoptics.co.uk/p/125-x-175mm-30-70RT-VIS-Plate-Beamsplitter/37186

| Item | Value |
|---|---|
| Size | 12.5 x 17.5, +0.0 / -0.25 |
| Thickness | 1.00 +/-0.1 |
| Substrate | N-BK7 |
| Split | 30R / 70T, +/-5 % at 550 nm, +/-10 % 400-700 nm, designed for 45 deg |
| Rear face | AR coated, Ravg <= 1 % (no ghost) |
| Price | GBP 119.20 qty 1-5 [READ]; USD 149.00 [SNIPPET] |

Economy family (float glass, 1.00 thick, 12.5 x 17.5, +/-0.38, MgF2 rear AR): #45-317 70R/30T is USD 54.50 [SNIPPET]; the 30R/70T sibling #45-315 exists per a third-party catalogue but its Edmund page and price were NOT verified. https://www.edmundoptics.com/p/125-x-175mm-70r30t-plate-beamsplitter/5799/

Low cost: "teleprompter glass" 70T/30R beamsplitter offcuts are sold cheaply but are 2-3 mm thick; not researched in detail.

### 4b. Clear polycarbonate / acrylic, 1 mm

- 1 mm clear polycarbonate (Lexan / Palsun / generic), A5 sheets from UK eBay plastics sellers, GBP 2-6 [SNIPPET]. Beeplastic lists a 100 x 100 x 1 cut at USD 19.23 (sold out) [SNIPPET]. Any local plastics supplier stocks 1 mm PC; no single definitive part number.
- Cut 15 x 20 with a scroll saw or score-and-snap; keep the protective film on until assembly. PC scratches easily; hard-coated PC ("Lexan Margard", "Makrolon AR") is better for a part near the face.

### 4c. Which is brighter [CALC]

Fresnel reflection, unpolarised (the OLED's circular polariser makes its output effectively unpolarised for this purpose):

| Combiner | Normal incidence, per surface | 45 deg, per surface | 45 deg, both surfaces |
|---|---|---|---|
| Polycarbonate n = 1.586 | 5.1 % | 6.2 % (Rs 11.2 %, Rp 1.3 %) | ~11.7 % |
| Acrylic n = 1.49 | 3.9 % | 4.9 % (Rs 9.0 %, Rp 0.8 %) | ~9.5 % |
| 30R/70T plate | — | 30 % | 30 % (rear is AR) |

- The 30R/70T beamsplitter is **~2.5x brighter than a 1 mm polycarbonate plate at 45 deg** (30 % vs ~12 %), ~3x brighter than acrylic, and ~5-7x brighter than the "4 % per surface" rule of thumb if only one surface is counted.
- Because the image is near-collimated (virtual image at 1-2 m), the front- and rear-surface reflections of a flat parallel 1 mm plate overlap: lateral offset ~0.7 mm, which is ~2.4 arcmin at 1 m and ~1.2 arcmin at 2 m — far below one display pixel (~17 arcmin). So both surfaces add usefully and there is no visible ghost, **provided the sheet is flat and parallel** (extruded PC is usually acceptable over 15 x 20; a bowed plate will blur).
- See-through: PC ~88 %, 30R/70T ~70 %.
- Shallower tilt (combiner nearer to normal incidence) reduces the PC reflection toward ~10 %; steeper increases it.
- End-to-end luminance from a 100 cd/m2 OLED, mirror 0.92, uncoated lens 0.92: ~10 cd/m2 with PC, ~25 cd/m2 with 30R/70T.

Recommendation: prototype with 1 mm PC (pennies); make the combiner slot 12.5-15 wide x 17.5-20 long x 1.0 +/-0.1 so the Edmund #35-932 drops in later.

---

## 5. LiPo 502030, ~250 mAh, with PCM

Three manufacturer datasheets were read. **None of the three datasheets ships with a JST-PH plug** — the PH 2.0 versions are retail variants of the same cells, and their polarity is not documented.

| | EEMB LP502030-PCM-LD | Jauch LP502030JH 1S1P | MikroE MLP502030 |
|---|---|---|---|
| Source | [READ] https://macrogroup.ru/upload/iblock/e3d/mn6d0finupmn2dsbdzdql60028vz1xp7/LP502030.pdf | [READ] https://www.jauch.com/downloadfile/5bf52a1a232e7aaef7e84c3116561e20c/250mah_-_lp502030jh_1s1p_2_wire_50mm.pdf | [READ] https://download.mikroe.com/documents/datasheets/MLP502030%20250mAh%203.7V.pdf |
| Max thickness | **5.3** | 5.0 as delivered, **5.4 after cycling** | 5.1 (5.0 +/-0.1) |
| Max width | 20.5 | 20.5 | 21.0 (20.0 +/-1.0) |
| Max length incl. PCM | 32.0 (cell body <= 31) | 32.0 | 33.0 (33.0 +/-1.0) |
| Capacity | 250 nominal / 230 min | 260 typ / 250 min | 250 min |
| Max charge current | 250 mA (1C) | 0.5C = 125 mA (std 0.2C = 50 mA) | 1C = 250 mA (std 0.2C) |
| Max discharge | 500 mA (2C); PCM continuous limit 0.3 A, 0.8 A peak 3 s | 1C | 1C |
| Weight | ~5 g | ~7.5 g | n/a |
| Leads | 20 +/-2 mm, UL1571 AWG28, tinned 3.0 +/-0.5, **no connector** | 50 +/-3 mm AWG26, **no connector** | 50 +/-2 mm UL1007 AWG24, **XH2.54-2P** connector |
| Polarity | red +, black - | red +, black - | red P+, black P- |
| PCM | OV 4.28 +/-0.05, OD 3.0 +/-0.1 (release 3.5), short-circuit | OV 4.28 +/-0.025, OD 3.00 +/-0.05, OC 1-6 A | present |
| Temp | charge 0..45 C, discharge -20..60 C | charge 0..45 C, discharge -20..60 C | charge 0..45 C, discharge 10..60 C |

JST-PH retail versions [SNIPPET only, pages blocked]:

- EEMB LP502030 "with JST-PHR-02" (Amazon): 20.5 x 32 x 5.3, ~5 g, 2 mm pitch, plug 5.8 wide. The listing title itself says to confirm polarity before purchase.
- Soldered "Li-Po 250 mAh 3.7 V 502030 JST": 5 x 20 x 30 nominal. https://soldered.com/products/ultra-thin-li-po-battery-250mah-3-7v-502030-jst
- Tempero Systems 502030 JST-PH 2.0 with protection: 4.8 x 19.4 x 31.5 +/-5 %, 80 mm cable; the vendor warns that cable orientation is not standardised. https://temperosystems.com.au/products/502030-3-7v-250mah-lithium-ion-polymer-battery-lipo/
- Typical retail price USD 5-9 each [EST].

**Polarity: NOT verified for any JST-PH product.** Red is positive on every datasheet, but which PH housing cavity the red wire sits in varies between sellers (the "Adafruit/SparkFun" convention and the common AliExpress convention are opposite). Check every battery with a multimeter before plugging in, and mark the PCB silkscreen. Safest design choice: buy the bare-lead cell and crimp/solder the PH plug yourself, or use PCB solder pads.

CAD pocket recommendation [CALC from the above]: **33.5 (L) x 21.5 (W) x 5.8 (T)**, i.e. worst-case max (33.0 x 21.0 x 5.4 swollen) plus ~0.4 clearance. Do not clamp the cell faces; leave the wire exit at the PCM end (PCM strip is ~2 mm of the length, 8.5 +/-1 between tabs). A PH 2.0 2-pin side-entry header is ~7.9 x 4.5 x 4.8 high and a mated PHR-2 plug adds ~5.8 wide x 4.8 high x 8 long [EST from JST PH series; not looked up here].

---

## 6. Mounting: Dual Lock / VHB

### 6a. 3M Dual Lock Low Profile SJ4570 (reclosable — best match for a "clip-in" unit)

TDS (returned 403 to the fetch tool; values below are from the search summary of the TDS plus one reseller page that was read):
https://multimedia.3m.com/mws/media/2366379O/3m-dual-lock-low-profile-reclosable-fastener-sj4570.pdf
Reseller page [READ]: https://tapecase.com/products/3m-sj4570-clear-dual-lock-reclosable-fastener

| Item | Value | Evidence |
|---|---|---|
| Thickness, one strip, unmated | 1.63 (64.5 mil) | READ (reseller) + SNIPPET (TDS) |
| Thickness, two strips engaged | **2.49 (98 mil)** | SNIPPET (TDS); one UK reseller quotes 2.31 +/-15 % |
| Liner | 0.17 | SNIPPET |
| Adhesive | 3M 300LSE acrylic (low-surface-energy plastics, ABS, PC, PP, powder coat) | READ |
| Temperature | -29 C (-20 F) to **70 C (158 F)**; "indoor use" | READ / SNIPPET |
| Closure life | ~150 cycles (low-profile to low-profile) | SNIPPET |
| Dynamic shear | 28.2 N/cm2 (41 psi) | SNIPPET (2014 TDS) |
| Mating | self-mating only; does NOT mate with standard Dual Lock | SNIPPET |
| Widths | 5/8" (16 mm), 3/4" (19 mm), 1" (25.4 mm) rolls; 1" x 5 yd small rolls sold | SNIPPET |
| Related | SJ4580 = same low profile with high-temperature acrylic adhesive | SNIPPET |

Sizing [CALC]: a 16 x 45 strip = 7.2 cm2 -> ~200 N dynamic shear capacity versus 0.25 N weight (25 g); margin is very large even at 10 g vibration. Add **2.5 mm** to the stack height for the engaged pair.

### 6b. 3M VHB 5952 (permanent)

TDS, April 2019 revision [READ] https://www.strouse.com/hubfs/3M%20VHB%205952%20TDS.pdf (3M original: https://multimedia.3m.com/mws/media/2366487O/3m-vhb-tape-5952.pdf)

| Item | Value |
|---|---|
| Thickness | 1.1 mm (0.045"), +/-10 %; black; modified acrylic adhesive on very conformable acrylic foam |
| Short-term temperature | 149 C |
| Long-term temperature | 93 C |
| Minimum application temperature | 10 C |
| Normal tensile | 480 kPa (aluminium, 72 h dwell) |
| Overlap shear | 550 kPa |
| 90 deg peel | 39 N/cm |
| Substrates | high, medium and medium/low surface-energy: metals, glass, many plastics and paints, powder coat |

### 6c. Practical notes [EST]

- Neither product bonds reliably to bare EPS foam or to the fabric/comfort liner. Bond to the hard ABS/PC chin-bar skin or a rigid trim panel, cleaned with IPA.
- A closed helmet in direct sun or a top box can exceed 60-70 C; SJ4570's 70 C limit is marginal — VHB 5952 (93 C) or SJ4580 has more headroom. PLA casings soften at ~55-60 C; use PETG/ASA/ABS.
- Glycol/solvent cleaners and adhesive primers can attack EPS and polycarbonate shells — check the helmet maker's guidance.

---

## 7. Geometry

### 7.1 Chin-bar clearance (sourced)

- ATSB (Australia) road-safety research report 2007-03 on chin-bar loading: the wearer's chin sits **35-45 mm from the chin bar** in the full-face helmets examined, with ~10 mm of that gap occupied by soft foam padding [SNIPPET — the PDF timed out when fetched; the figure appeared consistently in two independent search summaries]. https://www.infrastructure.gov.au/sites/default/files/migrated/roads/safety/publications/2007/pdf/Grant_Report200703.pdf
- Same report and Snell M2000/M2005: chin-bar deflection in test reaches ~50 mm and Snell permits up to 60 mm [SNIPPET]. https://smf.org/standards/pdf/m2000std.pdf
- IRCOBI 1987: chin-bar interior is > 270 mm from the rear of the liner in most helmets [SNIPPET]. https://www.ircobi.org/wordpress/downloads/irc1987/pdf_files/1987_2.pdf

Consequence: a 16 mm-thick rigid unit takes ~40 % of the 35-45 mm clearance, and the chin bar can deflect further than the remaining gap in an impact. Keep the unit off the centreline in front of the mouth/teeth, radius every edge, and keep the combiner as a thin breakaway part.

### 7.2 Eye to chin-bar distance (estimate — no published figure found)

No source giving eye-to-inner-chin-bar distance was found. Derived estimate:

- Menton-sellion (face length) mean 122-123 mm, 5th-95th percentile 112-134 mm, adult male (ANSUR II / NIOSH) [SNIPPET]. Pupil is ~10-12 mm below sellion, so pupil to chin ~110 mm vertically [EST].
- The upper edge of the chin bar (lower edge of the eyeport) sits roughly at nose-tip / upper-lip level, ~45-65 mm below the pupil and ~55-75 mm forward of the corneal plane [EST].
- Straight-line eye to upper inner chin-bar edge: **~80-110 mm; use 90 mm as the design value**, looking ~35-45 deg below horizontal [EST]. Measure the actual helmet with a ruler before freezing the optics.

### 7.3 Virtual image distance

- No standard for helmet HUDs was found. Automotive practice: conventional HUD virtual image ~2-2.5 m, "comfort zone" 1.5-3 m (patent GB2458898A), AR-HUD > 7-10 m [SNIPPET]. https://www.mdpi.com/2072-666X/15/4/442
- Accommodation: 1 m = 1.0 D, 2 m = 0.5 D, infinity = 0 D. A relaxed emmetropic eye looking at the road is at ~0-0.3 D; older riders (presbyopia, 45+) may not comfortably reach 1 D through distance spectacles. [general optics]
- **Design target: 2 m (0.5 D); do not go nearer than 1 m.** Never set the OLED beyond the focal plane (negative vergence cannot be focused by anyone).

### 7.4 OLED-to-lens spacing and angular size for Edmund #33-352 (f = 36.00) [CALC]

Thin-lens: object distance d = f*v / (f + v) for a virtual image at distance v from the lens (equivalent to the form image = d*f/(f - d)).

Orientation: plano face toward the OLED, convex face toward the combiner/eye (lowest spherical aberration for a near-collimated output). In that orientation the principal plane on the OLED side lies CT/n = 3.00/1.5168 = 1.98 mm inside the glass from the plano face, so
**gap from OLED emitting plane to the lens plano face = d - 1.98**, measured along the folded path (OLED -> mirror -> lens).

| Virtual image | d (to principal plane) | OLED -> plano face (path length) |
|---|---|---|
| infinity | 36.00 | 34.02 (= BFL) |
| 2 m from lens | 35.36 | **33.38** |
| 2 m from the eye (lens 90 mm from eye) | 35.33 | 33.35 |
| 1 m from lens | 34.75 | **32.77** |
| 1 m from the eye (lens 90 mm from eye) | 34.63 | 32.65 |

- 1 m -> 2 m is only 0.61 mm of travel; 2 m -> infinity is 0.64 mm. EFL tolerance (+/-1 % = +/-0.36 mm) alone is comparable. Provide >= +/-1 mm of focus adjustment (slotted OLED carrier or lens shims) rather than relying on printed dimensions.
- Total folded path to budget in CAD: ~33.4 mm air + 3.0 mm lens centre thickness.

Angular size of the 11.18 x 5.58 active area:

| Setting | Horizontal | Vertical |
|---|---|---|
| Collimated (2*atan(h/2f)) | 17.6 deg | 8.9 deg |
| 2 m image, eye 90 mm behind lens | 17.2 deg | 8.6 deg |
| 1 m image, eye 90 mm behind lens | 16.8 deg | 8.4 deg |

One pixel (0.175 mm) = 4.9 mrad = ~17 arcmin, so a 5x7 font is ~1.4 x 2.0 deg — large and easy to read.

**Aperture limit (important).** The eye sees the display only through the lens clear aperture (11 mm). At 90 mm eye distance the aperture subtends 2*atan(5.5/90) = **7.0 deg**. So of the 17.6 x 8.9 deg image, only ~7 x 7 deg is visible from one eye position: ~25 of the 64 columns and ~25 of the 32 rows. Moving the head scans the window across the display. Options:

1. Accept it and render only into a ~24 x 24 px central window (an arrow or two digits).
2. Longer focal length to shrink the image into the aperture: the full 11.18 width fits a 7 deg window at f ~ 91 mm — far too long for a 55 mm casing.
3. Bigger aperture: a 25 mm lens edged down to a ~24 x 12 rectangle (e.g. f = 50) gives ~15 x 7.6 deg of window against a 12.8 x 6.4 deg image — the whole display visible, but the folded path grows to ~47 mm.
4. Mount the lens closer to the eye (longer optics arm): at 50 mm eye distance a 12 mm lens gives 12.5 deg.

This trade-off should be settled before the casing is drawn; the pockets in this file assume option 1 with the 12 mm lens.

---

## 8. Not verified / open items

- US prices for Edmund parts (pages return 403 to the fetch tool; UK prices were read, US prices are from search summaries).
- Thorlabs LA1289 / LA1304 dimensions and prices (page would not render) — from search summaries only; LA1304 dimensions not found at all.
- A low-cost 12 mm, f 30-40 lens with published thicknesses — not found.
- Edmund #45-315 (economy 30R/70T, 1 mm) page and price — not found; inferred from sibling #45-317.
- 3M SJ4570 TDS itself (403) — thickness, temperature and adhesive confirmed on a reseller page; engaged thickness 2.49 and cycle life from search summary only.
- ATSB chin-clearance figure (35-45 mm) — PDF timed out; from search summaries.
- Eye-to-chin-bar distance — estimate only.
- JST-PH pin polarity for any retail 502030 battery — not documented by any source read.
- Price and luminance of the yellow Raystar/Winstar 0.49" module — not published.
- First-surface mirror sheet reflectivity and thickness tolerance — not published on the page read.
