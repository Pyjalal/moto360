Revision B of the helmet HUD product model. The design changed: it is now a see-through heads-up display, like a small glass prism on an arm in front of one eye, plus a speaker. Update `build_product_model.py` (same folder) and re-render. Keep everything from the first brief that is not changed here: same rules (amber/yellow light only, never green/red/blue; screen text is `AWAS` plus an arrow; no real brand logos; no claims such as "certified"), same units (true-size millimetres), same studio look, same script requirements, same output folders.

The product now has three connected pieces inside a full-face helmet:

## 1. Optics pod (new, the hero of the scene)

A small dark-graphite printed pod that sits at the upper edge of the visor opening on the rider's right side, tube running horizontally along the brow, ending in a clear glass cube in front of the rider's right eye, about 30 mm from the eye. The rider looks straight through the cube at the road; the cube's diagonal half-mirror reflects the display image toward the eye, so a yellow `AWAS` and arrow appear to float over the road only when there is a caution. When idle the cube is just clear glass.

Pod frame: X along the tube from the rear cap toward the cube, Y horizontal across (the eye is on the -Y side, the road on +Y), Z up.

- Total length 52.5 mm.
- Rear section (X 0 to 8.5): rounded rectangle 18.6 wide (Y) x 20.3 tall (Z), 1.2 mm corner radius, closed by a 1.4 mm rear cap with a small slot where a thin cable leaves.
- Taper (X 8.5 to 30): smoothly narrows to a 15.9 x 15.9 mm rounded square.
- Nose (X 30 to 52.5): an 18.7 x 18.7 mm collar 6 mm long, then two thin flat plates (1.6 mm thick, 18.7 wide), one above and one below, that grip the glass cube like a fork, with a tiny lip at the far end.
- Glass cube: 12.7 x 12.7 x 12.7 mm, clear optical glass with slightly bevelled edges, held between the fork plates at the very end (X 39 to 51.7), centred on the tube axis. Its four side faces are open: one faces the lens inside the tube, one faces the eye (-Y), one faces the road (+Y), one faces the far end. Give it a real glass material (transmission 1, IOR 1.52) and a thin semi-reflective diagonal plane inside (corner to corner, vertical, at 45 degrees between the tube axis and the eye axis) so it reads as a beamsplitter.
- Inside the tube (visible only in the exploded view): a 14.85 x 16.6 x 2.36 mm black display module with a 14.5 x 11.6 mm glass panel at the rear, and a 12.7 mm diameter, 3.2 mm thick plano-convex glass lens 27 mm in front of it, just behind the cube.
- Mount: on top (+Z) of the rear section, a 24 x 16 x 2 mm rounded foot plate raised 3 mm on two thin 2 x 2 mm pillars (a deliberate breakaway joint), with a black hook-and-loop pad on its top face. The foot sticks to the helmet's inner shell just above the visor opening.
- A thin black 4-wire cable (about 2.5 mm overall) runs from the rear cap around the inside of the helmet, down the cheek area, to the main unit in the chin bar.

## 2. Main unit (changed)

Same style of rounded dark-graphite box in the chin bar, now 61.8 x 24.7 x 14.5 mm, 2 mm edge fillets, base tub plus a 1.2 mm lid.

- Keep the amber light bar on the lid: 15.6 x 2.6 mm, 0.4 mm proud, at X 3.7 to 19.3, Y 2.55 to 5.15 (same frame as before: X from the USB end, Y from the upper long edge).
- Remove the display window from the lid entirely. Keep the small debossed `MOTO360`, now centred around X 40, Y 12.
- Keep the USB-C port (short end at X = 0, slot 9.5 x 3.9 centred at Y 12.35, Z 9.5) and the side button (X 16.4, Z 8.9, on the Y = 24.7 side).
- Add a small notch 7.2 mm wide in the upper long side wall (Y = 0 side) at X 25.9, just under the lid, where the pod cable plugs in.
- Add a thin 2-wire speaker lead leaving the far short end (X = 61.8).
- Internals for the exploded view: PCB now 58 x 20 x 1.6 mm; radio module at the far end (PCB X 41.4 to 58); a tiny 3 x 3 mm audio amplifier chip near PCB X 36, Y 4; a small cream 4-pin cable socket on the upper edge at PCB X 24; three amber LEDs as before; no display on this board any more; battery 33 x 21 x 5.4 mm underneath as before.

## 3. Speaker (new)

A thin round helmet speaker, 28 mm diameter x 5.5 mm, black with a fine mesh face, sitting in the right ear pocket of the helmet liner, connected to the main unit by its thin lead.

## Helmet

Improve the stand-in helmet so it reads clearly as a modern full-face motorcycle helmet: rounded shell, a proper eye-port opening, a clear (not smoked) visor shown raised or semi-transparent, chin bar, dark padded liner with a visible cheek pad and ear pocket. Still generic and unbranded.

## Renders (replace the four PNGs in the renders folder, same file names)

1. `product-hero.png`: the optics pod in the foreground, three-quarter view, cube catching the light with a faint yellow `AWAS` arrow visible inside it; the main unit behind it with its amber bar lit; the cable joining them; the speaker beside them.
2. `product-exploded.png`: exploded optics pod along its axis: rear cap, display module, tube body, lens, nose, glass cube; and below it the exploded main unit as before without the display.
3. `product-in-helmet.png`: view into the helmet's eye-port from the front-left, visor raised, showing the pod under the brow on the rider's right with the cube hanging in front of where the right eye would be, the cable, and the main unit in the chin bar with the amber bar lit. This should resemble a real photo of a prism display fitted inside a helmet.
4. `product-rider-view.png`: from the rider's right-eye position looking forward through the visor at a simple road junction in daylight-dusk lighting; the glass cube occupies the upper-right part of the view and is transparent, with the road visible through it and a glowing yellow `AWAS` and arrow floating inside it; the rest of the view is unobstructed; the amber bar glows at the bottom edge.

Also save the updated `helmet-hud.blend`. Look at each render and fix the script until all four look right. Only create or change files inside `hardware\helmet-hud\blender` and `hardware\helmet-hud\renders`; do not touch anything else, and do not commit or push.
