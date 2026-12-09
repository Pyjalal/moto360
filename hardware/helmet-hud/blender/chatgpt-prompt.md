Write one complete, self-contained Blender Python script (bpy, Blender 5.1) that builds a product model of a small helmet-mounted warning display and renders it. Return only the script in a single code block, with no placeholders and nothing left for me to fill in. It must run unchanged from Blender's Scripting tab and with `blender --background --python script.py`.

## What the product is

A clip-in caution light for a motorcycle helmet, part of a road-safety concept called MOTO360. Junction cameras predict a vehicle turning across a motorcyclist's path; the rider's phone relays the warning over Bluetooth to this unit, which lights an amber bar in the rider's peripheral vision. It sits inside the chin bar of a full-face helmet, facing the rider.

Hard rules for the visuals:
- The only light colour anywhere is amber/yellow (about #FFB000). Never green, never red, never blue.
- The small screen shows the word `AWAS` in yellow with a small arrow. No other text on the screen.
- No brand names or logos of real companies. A small debossed `MOTO360` on the lid is fine.
- Do not add captions such as "certified", "safe" or "world first".

## Units and layout

Work in millimetres: set the scene unit scale to 0.001 with length unit millimetres, and build at true size.

Unit coordinate frame: X along the length (0 at the USB end), Y across the width (0 at the long edge that faces up toward the rider's eye), Z up from the flat mounting face (Z = 0) to the lid (Z = 16.2).

### Casing (matte dark graphite plastic, #2B2F36, slightly rough, like printed PETG)
- Outer size 55.8 x 24.7 x 16.2 mm, every edge rounded with a 2 mm fillet.
- Two parts with a visible 0.2 mm seam: a base tub (Z 0 to 15.0) and a lid (Z 15.0 to 16.2).
- Wall 1.6 mm, floor 1.2 mm, lid 1.2 mm (matters only for the exploded view).

### Features on the lid (top face, Z = 16.2)
- Amber light bar: a translucent amber light-guide strip 15.6 x 2.6 mm, standing 0.4 mm proud, occupying X 3.7 to 19.3 and Y 2.55 to 5.15. It should glow (emission, amber #FFB000) and be the brightest thing in the scene.
- Display window: a clear glossy pane 15.0 x 10.0 mm, flush with the lid, centred at X 27.83, Y 10.15. Behind it a black screen with a lit active area 11.18 x 5.58 mm centred on the same point, showing `AWAS` and a right-pointing arrow in yellow (#FFC400), drawn as chunky pixel-style text as on a 64 x 32 pixel OLED. Use text objects or a generated image texture; do not rely on external files or fonts that may be missing (use Blender's built-in font).
- Small debossed `MOTO360` text, 2 mm high, near X 44, Y 12, on the lid.

### Features on the sides
- USB-C port on the short end at X = 0: a rounded slot 9.5 wide x 3.9 tall (in Y and Z), centred at Y 12.35, Z 11.23, inside a shallow recess 12.6 x 6.8 mm, 0.9 mm deep. Show a bright metal receptacle shell inside the slot.
- Button on the long side at Y = 24.7: a cap 5.6 x 2.2 mm, centred at X 16.4, Z 10.5, standing 0.6 mm proud, slightly lighter grey (#3A3F47).
- Mounting face (Z = 0): a 40 x 18 mm black hook-and-loop style pad, 1.6 mm thick, centred under the unit.

### Internals (only visible in the exploded view)
- PCB: 52 x 20 x 1.6 mm, corners rounded 1.5 mm, dark green solder mask (#1F5A34), sitting with its underside at Z 8.0 and its X = 0 end 1.9 mm in from the casing's USB end, centred in Y.
- On the PCB top: a radio module 16.6 x 13.2 x 2.4 mm at the far end (PCB X 35.4 to 52), drawn as a silver metal can covering the first 11 mm with a bare 5.4 mm dark-green antenna strip at the very end; a USB-C receptacle 7.3 x 8.94 x 3.26 mm at the near end, protruding 0.5 mm past the PCB edge; three tiny amber LEDs (1.6 x 0.8 x 0.6 mm) at PCB X 4.0, 10.2, 15.5 and PCB Y 1.5; a handful of small black chips (about 3 x 3 x 1 mm and 5 x 4 x 1.5 mm) and tiny tan/grey passives scattered between PCB X 9 and 33.
- Display module: 14.85 x 16.6 x 2.36 mm black board with a 14.5 x 11.6 mm glass panel, standing 2.5 mm above the PCB on a 4-pin header, its corner at PCB X 18.5, PCB Y 0.5.
- Battery: a silver pouch cell 33.0 x 21.0 x 5.4 mm with a yellow Kapton-tape end and thin red and black leads, lying under the PCB on the casing floor.

## Helmet (stand-in, generic)

Model a generic full-face motorcycle helmet with no branding, roughly 260 mm wide, 340 mm front to back, 250 mm tall: a smooth rounded shell (matte white or light grey), a visor opening across the front, a dark smoked transparent visor, a visible chin bar below the opening, a dark inner liner. It only needs to read clearly as a full-face helmet; keep it clean rather than detailed. Organise it in its own collection.

Place the unit inside the chin bar, slightly to the rider's right of centre, with its mounting face against the inner chin-bar surface, its lid facing the rider's face, its long axis horizontal, and the light-bar edge (Y = 0) uppermost, so the amber bar sits just below the bottom edge of the visor opening.

## Scene, cameras and renders

- Collections: `HUD_Unit`, `HUD_Internals`, `Helmet`, `Stage`.
- Dark studio look: near-black seamless backdrop, one large soft key light, one rim light, subtle floor reflection. The amber bar's glow should spill slightly onto nearby surfaces.
- Render engine: Cycles at 128 samples with denoising if a GPU or CPU is available; otherwise EEVEE (in Blender 5.x the engine name is `BLENDER_EEVEE`). Output 1920 x 1080 PNG.
- Create four named cameras and render each to PNG:
  1. `Cam_Hero`: three-quarter product shot of the closed unit alone on the backdrop, lid and light bar toward camera, amber bar lit.
  2. `Cam_Exploded`: exploded view along Z: base, battery, PCB with parts, display module, lid, light guide and window pane separated by 8 to 15 mm, in that order from bottom to top.
  3. `Cam_Helmet`: the helmet from the front three-quarter with the visor raised or made mostly transparent so the unit is visible inside the chin bar, amber bar lit.
  4. `Cam_RiderView`: from the rider's eye position inside the helmet looking forward out of the visor opening, with the amber bar glowing at the bottom of the field of view and a simple dark road-junction backdrop outside (plain shapes only).
- For the exploded render, offset duplicates or use a separate collection so the assembled unit stays intact in the file.

## Script requirements

- Start by clearing the default scene. Use only bpy, bmesh and mathutils.
- Put `OUT_DIR = bpy.path.abspath("//")` at the top, falling back to the user's home directory when the file is unsaved; save `helmet-hud.blend` there and write the four PNGs as `product-hero.png`, `product-exploded.png`, `product-in-helmet.png`, `product-rider-view.png`.
- Build rounded boxes with a bevel modifier or bmesh bevel so fillets are real geometry; apply smooth shading with sensible auto-smooth/weighted normals.
- Name every object and material clearly. Give each material Principled BSDF settings (colour, roughness, metallic, transmission/emission where relevant).
- Keep helper functions small and put all dimensions in constants at the top so they are easy to change.
- Avoid operators that need a UI context where a data-API call works, so the script runs in background mode.
- Print the output paths at the end.
