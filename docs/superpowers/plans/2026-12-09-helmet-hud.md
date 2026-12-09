# Helmet HUD Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce order-ready design files for a phone-tethered ESP32-C3 helmet HUD: KiCad schematic and PCB, printable casing, Blender product model.

**Architecture:** Python generators write the KiCad schematic (symbols placed on a grid, connected by net labels on pin ends) and the PCB (pcbnew API: footprints, placement, grid router, ground pours). `kicad-cli` runs ERC and DRC as the tests. The casing is parametric OpenSCAD driven by the PCB outline and the sourced part dimensions. Blender is built through the Blender connector from the casing STL plus a stand-in helmet.

**Tech Stack:** KiCad 10.0.8 (`kicad-cli`, bundled Python 3.11 + pcbnew), Python 3.12, OpenSCAD, Blender 5.1.

**Spec:** `docs/superpowers/specs/2026-12-09-helmet-hud-design.md`

## Global Constraints

- Real parts: every part has a manufacturer part number; every footprint is checked against its datasheet (`hardware/helmet-hud/datasheet-notes/`).
- Board: 2 layers, 1.6 mm, components on the top side only, about 50 × 18 mm; minimum track and clearance 0.15 mm; via 0.6 mm pad / 0.3 mm drill.
- No copper under the ESP32-C3-MINI-1 antenna area.
- Three visible states only: dark, amber caution, unavailable. No green LED anywhere on the board.
- LiPo charge current about 130 mA (TP4056 PROG = 10 k).
- All files under `hardware/helmet-hud/`. Nothing in `docs/contracts/` changes.
- Status wording: "proposed concept, unvalidated" in the hardware README.

## Review Focus

- A battery lead wired with reversed polarity (JST-PH polarity is not standardised): the board silk must mark + and the README must warn.
- USB plugged in with no battery fitted: the unit must still power from USB (load-sharing path).
- A strapping pin (GPIO2, GPIO8, GPIO9) loaded so the module will not boot: each has a pull-up and no load that pulls low at reset.
- Copper or parts in the antenna keep-out detuning the radio: checked by DRC rule area and by eye in KiCad.
- A casing pocket sized to nominal dimensions that a real cell or OLED module will not enter: pockets use the sourced maximum dimensions plus 0.3 mm clearance.

---

### Task 1: Schematic

**Files:** Create `hardware/helmet-hud/tools/gen_sch.py`, `hardware/helmet-hud/kicad/helmet-hud.kicad_sch`, `helmet-hud.kicad_pro`, `hud.kicad_sym` (ESP32-C3-MINI-1 and FS8205A symbols), `sym-lib-table`.

**Produces:** a netlist (`kicad-cli sch export netlist`) whose component references and net names Task 2 consumes.

- [ ] Write `gen_sch.py`: a parts table (ref, library symbol, value, footprint, MPN, LCSC, pin -> net), emitted as a KiCad 10 schematic with one label per connected pin and a no-connect flag on every unused pin.
- [ ] Run `kicad-cli sch erc --exit-code-violations`. Expected: 0 errors.
- [ ] Export the netlist and check by script: every net in the parts table has at least two pins; GPIO2/8/9 and EN each have a pull-up.
- [ ] Commit.

### Task 2: PCB

**Files:** Create `hardware/helmet-hud/tools/gen_pcb.py`, `tools/router.py`, `kicad/helmet-hud.kicad_pcb`.

**Consumes:** the Task 1 netlist. **Produces:** `kicad/helmet-hud.step` (board with parts) and the board outline size for Task 3.

- [ ] Write `gen_pcb.py`: load footprints with pcbnew, assign nets from the netlist, place parts at fixed coordinates, draw the outline, add the antenna keep-out and ground pours.
- [ ] Write `router.py`: a two-layer grid maze router that respects clearance and returns tracks and vias per net.
- [ ] Run `kicad-cli pcb drc --exit-code-violations`. Expected: 0 violations, 0 unconnected items.
- [ ] Open the project in KiCad under computer use; inspect schematic, PCB and 3D view; fix anything that looks wrong; save screenshots to `renders/`.
- [ ] Export Gerbers, drill, BOM and position files to `kicad/fab/`; export STEP.
- [ ] Commit.

### Task 3: Casing

**Files:** Create `hardware/helmet-hud/casing/hud_casing.scad`, `casing/*.stl`, `renders/casing-*.png`.

- [ ] Write the parametric model: base (battery pocket, PCB ledge), lid (LED light window, optics arm with breakaway neck, lens/mirror/combiner seats), USB-C and button openings. All pockets = sourced maximum part size + 0.3 mm.
- [ ] Add a `check` mode that renders the PCB, battery and optics as solids and intersects them with the shell. Expected: the intersection is empty.
- [ ] Export STLs and preview renders with the `openscad` CLI.
- [ ] Commit.

### Task 4: Blender product model

**Files:** Create `hardware/helmet-hud/blender/helmet-hud.blend`, `renders/product-*.png`.

- [ ] Import the casing STLs and the PCB; build a stand-in full-face helmet; add materials and lighting.
- [ ] Render three views: unit in helmet (cutaway), exploded view, rider's-eye view of the amber caution.
- [ ] Look at each render and fix what reads wrong.
- [ ] Commit.

### Task 5: README, BOM and hand-back

**Files:** Create `hardware/helmet-hud/README.md`.

- [ ] Write the BOM with MPN, LCSC number and price; the status and risk notes; the battery polarity warning; how to regenerate every file.
- [ ] Re-run ERC, DRC and the casing check; record the outputs.
- [ ] Commit, push, open a PR with `Closes #26`, comment `/review` on the issue (only with the user's go-ahead).
