// MOTO360 pitch deck generator.  node build_deck.js  (needs: npm install pptxgenjs)
// Every number on a slide is either sourced (see pitch/claims.md) or produced by
// backend/validation (simulated / loopback) and labelled as such.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const R = (f) => path.join(ROOT, "hardware", "helmet-hud", "renders", f);
const V = (f) => path.join(ROOT, "docs", "validation", f);
const acc = JSON.parse(fs.readFileSync(V("accuracy.json")));
const lat = JSON.parse(fs.readFileSync(V("latency.json")));
const tc = acc.true_conflicts;
const hud = lat.helmet_hud_budget_modelled.total_ms;

const THEME = {
  name: "MOTO360 Amber",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: { dk1: "0B0F14", lt1: "EEF1F5", dk2: "161D26", lt2: "93A0B1", accent1: "FFB020", accent2: "C98200",
            accent3: "FF5A4D", accent4: "5B6675", accent5: "2A3442", accent6: "FFFFFF", hlink: "FFB020", folHlink: "C98200" },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";            // 13.33 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "MOTO360: the junction that warns the rider";
const C = pres.SchemeColor;
const BG = C.text1, INK = C.background1, CARD = C.text2, MUTED = C.background2, AMBER = C.accent1, RED = C.accent3;
const FOOT = "MOTO360  |  proposed concept  |  simulated results are not road-safety validation";

pres.defineSlideMaster({
  title: "CONTENT", background: { color: BG },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 1.0, fontSize: 34, bold: true, color: INK, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: FOOT, options: { x: 0.6, y: 7.02, w: 9, h: 0.3, fontSize: 10, color: MUTED, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.02, w: 0.6, h: 0.3, fontSize: 10, color: MUTED, align: "right" },
});
pres.defineSlideMaster({ title: "HERO", background: { color: BG }, objects: [] });

const T = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, margin: 0, color: INK, fontSize: 16, valign: "top" }, o));
const card = (s, x, y, w, h, name) => s.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.12, fill: { color: CARD }, line: { color: CARD }, objectName: name || "card" });
function stat(s, x, y, w, big, label, sub, color) {
  card(s, x, y, w, 2.25, "stat card");
  T(s, big, { x: x + 0.3, y: y + 0.2, w: w - 0.6, h: 1.0, fontSize: 46, bold: true, color: color || AMBER, fontFace: THEME.headFontFace, valign: "middle" });
  T(s, label, { x: x + 0.3, y: y + 1.22, w: w - 0.6, h: 0.45, fontSize: 16, bold: true });
  T(s, sub, { x: x + 0.3, y: y + 1.66, w: w - 0.6, h: 0.5, fontSize: 12, color: MUTED });
}
const src = (s, text) => T(s, text, { x: 0.6, y: 6.6, w: 12.1, h: 0.32, fontSize: 10, color: MUTED });
function content(section, title) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}
const pctTxt = (v) => (v * 100).toFixed(v > 0.9995 || v < 0.0005 ? 0 : 1) + "%";

// ---------------------------------------------------------------- 1 title
pres.addSection({ title: "Opening" });
{
  const s = pres.addSlide({ masterName: "HERO", sectionTitle: "Opening" });
  s.addImage({ path: R("hud-rider-view.png"), x: 0, y: 0, w: 13.33, h: 7.5, objectName: "rider view render" });
  s.addShape(pres.ShapeType.rect, { x: 0, y: 3.9, w: 13.33, h: 3.6, fill: { color: BG, transparency: 18 }, line: { color: BG, transparency: 100 }, objectName: "title scrim" });
  T(s, "MOTO360", { x: 0.7, y: 4.15, w: 8, h: 1.0, fontSize: 60, bold: true, color: AMBER, fontFace: THEME.headFontFace });
  T(s, "The junction sees the rider. Now the rider sees the junction.", { x: 0.7, y: 5.2, w: 11.5, h: 0.6, fontSize: 26, bold: true });
  T(s, "Existing cameras predict a car turning across a motorcycle. 5G carries the caution into the helmet in about 0.2 s.", { x: 0.7, y: 5.9, w: 11.5, h: 0.5, fontSize: 16, color: MUTED });
  T(s, "AI NXT 2026  |  Challenge 02: Safer Urban Mobility and Incident Detection  |  Proposed concept, rendered product model", { x: 0.7, y: 6.75, w: 12, h: 0.3, fontSize: 11, color: MUTED });
  s.addNotes("MARIAH-style opening: Meet Shah. He is late on a delivery, going straight through a junction. A car opposite starts to turn across him. The driver never saw him. This time a yellow AWAS lights up in front of his eye and a tone sounds in his ear, three seconds before he gets there.");
}

// ---------------------------------------------------------------- 2 problem
pres.addSection({ title: "Problem" });
{
  const s = content("Problem", "Two of every three road deaths in Malaysia are on a motorcycle");
  stat(s, 0.6, 1.7, 3.85, "4,542", "motorcyclists and pillions killed", "of 6,581 road deaths in one year");
  stat(s, 4.74, 1.7, 3.85, "RM25 bn", "cost of road accidents, 2023", "598,635 accidents recorded");
  stat(s, 8.88, 1.7, 3.85, "112", "p-hailing riders killed", "in 1,242 recorded crashes, 2018 to 2022", RED);
  card(s, 0.6, 4.25, 12.13, 2.1, "pattern card");
  T(s, "The pattern we target", { x: 0.9, y: 4.42, w: 5, h: 0.4, fontSize: 18, bold: true, color: AMBER });
  T(s, "A vehicle turns right across the path of a motorcycle going straight. The driver looks, and does not see the bike. The rider has right of way and no warning.", { x: 0.9, y: 4.88, w: 7.4, h: 1.3, fontSize: 17 });
  T(s, [{ text: "No airbag. No crumple zone.", options: { breakLine: true } }, { text: "No blind-spot radar.", options: { breakLine: true } }, { text: "Only what the rider can see." }], { x: 8.8, y: 4.75, w: 3.7, h: 1.4, fontSize: 18, bold: true });
  src(s, "Sources: Transport Minister, Dewan Rakyat, 21 Oct 2026 (Bernama); written parliamentary reply reported Jul 2024 (paultan.org / The Star); Transport Ministry reply reported Apr 2023 (MalaysiaNow).");
  s.addNotes("4,542 of 6,581 is 69 percent; the minister described it as about two-thirds. Say 'two of every three'. The 112 deaths are p-hailing riders in 1,242 crashes from 2018 to May 2022. These numbers describe the national problem; they do not say how many are approach-turn crashes.");
}

// ---------------------------------------------------------------- 3 inequality
{
  const s = content("Problem", "The Safety Inequality Gap");
  card(s, 0.6, 1.7, 5.9, 4.6, "premium card");
  T(s, "Premium rider", { x: 0.9, y: 1.9, w: 5.3, h: 0.5, fontSize: 22, bold: true });
  T(s, [{ text: "Radar, cornering ABS and collision alerts built into the bike", options: { bullet: true, breakLine: true } }, { text: "Smart helmets with displays sold as lifestyle accessories", options: { bullet: true, breakLine: true } }, { text: "Safety arrives as a luxury feature", options: { bullet: true } }], { x: 0.9, y: 2.55, w: 5.3, h: 2.2, fontSize: 17, paraSpaceAfter: 10 });
  T(s, "Protected by price", { x: 0.9, y: 5.4, w: 5.3, h: 0.5, fontSize: 20, bold: true, color: MUTED });
  card(s, 6.83, 1.7, 5.9, 4.6, "kapcai card");
  T(s, "Kapcai rider", { x: 7.13, y: 1.9, w: 5.3, h: 0.5, fontSize: 22, bold: true, color: AMBER });
  T(s, [{ text: "Students, parents, delivery riders on small bikes", options: { bullet: true, breakLine: true } }, { text: "The bike has no electronics to retrofit", options: { bullet: true, breakLine: true } }, { text: "The junction already has a camera that could see the danger", options: { bullet: true } }], { x: 7.13, y: 2.55, w: 5.3, h: 2.2, fontSize: 17, paraSpaceAfter: 10 });
  T(s, "Put the intelligence in the junction, not the bike", { x: 7.13, y: 5.4, w: 5.3, h: 0.7, fontSize: 20, bold: true, color: AMBER });
  s.addNotes("YA WEN-style beat: since when did safety become something only people on expensive bikes deserve? Our answer moves the expensive part, the sensing and the AI, off the motorcycle and into infrastructure that already exists. SDG 3.6: halve road deaths and injuries.");
}

// ---------------------------------------------------------------- 4 solution flow
pres.addSection({ title: "Solution" });
{
  const s = content("Solution", "One caution, end to end, in about a fifth of a second");
  const steps = [["1", "See", "Existing junction CCTV. YOLO detection and tracking."], ["2", "Predict", "Path forecast in metres. Will the turn cross the rider?"],
                 ["3", "Send", "Caution over 5G to the phone of the approaching rider."], ["4", "Relay", "Phone passes it on over Bluetooth LE."], ["5", "Warn", "Yellow AWAS in the eye, tone in the ear, amber bar."]];
  steps.forEach((st, i) => {
    const x = 0.6 + i * 2.47;
    card(s, x, 1.75, 2.25, 2.6, "step card");
    s.addShape(pres.ShapeType.ellipse, { x: x + 0.25, y: 1.95, w: 0.6, h: 0.6, fill: { color: AMBER }, line: { color: AMBER }, objectName: "step number" });
    T(s, st[0], { x: x + 0.25, y: 1.95, w: 0.6, h: 0.6, fontSize: 20, bold: true, color: BG, align: "center", valign: "middle" });
    T(s, st[1], { x: x + 1.0, y: 1.95, w: 1.2, h: 0.6, fontSize: 20, bold: true, valign: "middle" });
    T(s, st[2], { x: x + 0.25, y: 2.75, w: 1.8, h: 1.5, fontSize: 14, color: MUTED });
  });
  s.addImage({ path: V("latency_budget.png"), x: 0.6, y: 4.5, w: 5.8, h: 2.06, objectName: "latency budget chart" });
  T(s, "The same decision also lights the roadside sign for the driver: AWAS MOTOSIKAL.", { x: 6.6, y: 4.6, w: 6.1, h: 0.8, fontSize: 18, bold: true });
  T(s, "One amber caution. Never a green light, never permission to turn. If the link drops or data goes stale, both displays say SYSTEM UNAVAILABLE.", { x: 6.6, y: 5.45, w: 6.1, h: 1.0, fontSize: 15, color: MUTED });
  s.addNotes("This is the end-to-end answer to the mentor's comment. Camera, AI, 5G, phone, helmet: sound and display. The roadside iPad sign warns the driver with the same decision.");
}

// ---------------------------------------------------------------- 5 product
{
  const s = content("Solution", "A see-through display that is only there when it matters");
  s.addImage({ path: R("hud-in-helmet.png"), x: 0.6, y: 1.65, w: 6.6, h: 3.71, objectName: "in-helmet render" });
  T(s, "Rendered product model. Helmet is a stand-in.", { x: 0.6, y: 5.42, w: 6.6, h: 0.3, fontSize: 11, color: MUTED });
  const rows = [["See", "A glass cube by the brow shows a yellow AWAS and an arrow. Clear glass the rest of the time."], ["Hear", "A short tone from a thin speaker in the ear pocket."], ["Glance", "An amber bar in the chin bar as daylight backup."], ["Fail visible", "No valid message for 2 s: the unit shows unavailable by itself."]];
  rows.forEach((r, i) => {
    const y = 1.65 + i * 1.18;
    card(s, 7.5, y, 5.23, 1.03, "feature card");
    T(s, r[0], { x: 7.75, y: y + 0.12, w: 1.6, h: 0.8, fontSize: 18, bold: true, color: AMBER, valign: "middle" });
    T(s, r[1], { x: 9.3, y: y + 0.1, w: 3.3, h: 0.85, fontSize: 13, valign: "middle" });
  });
  T(s, "ESP32-C3 with Bluetooth LE. 5G comes from the phone the rider already carries.", { x: 0.6, y: 5.85, w: 6.6, h: 0.6, fontSize: 16, bold: true });
  s.addNotes("SHAH: sound AND display, as the mentors asked. The display is a beamsplitter cube: the rider looks through it at the road. It is dim in bright daylight, which is why the amber bar and the tone exist.");
}

// ---------------------------------------------------------------- 6 AI accuracy
pres.addSection({ title: "Evidence" });
{
  const s = content("Evidence", "The AI, stress-tested on " + acc.encounters.toLocaleString("en-US") + " simulated encounters");
  stat(s, 0.6, 1.65, 2.9, pctTxt(tc.recall), "of true conflicts warned", tc.warned_before_arrival.toLocaleString("en-US") + " of " + tc.count.toLocaleString("en-US") + ", none missed");
  stat(s, 3.72, 1.65, 2.9, tc.lead_time_s.p50.toFixed(1) + " s", "median lead time", "before the rider reaches the conflict point");
  stat(s, 0.6, 4.12, 2.9, pctTxt(acc.no_conflict.no_turner.amber_rate), "false alerts", "on through traffic; was 16.5% before the fix");
  stat(s, 3.72, 4.12, 2.9, pctTxt(tc.warned_with_at_least_s["1.5"]), "get 1.5 s or more", "of warning before the conflict point");
  s.addImage({ path: V("lead_time.png"), x: 6.95, y: 1.65, w: 5.78, h: 2.95, objectName: "lead time histogram" });
  T(s, [{ text: "Transparent, road-aware predictor: every decision logs its reasons.", options: { bullet: true, breakLine: true } }, { text: "Cautious by design: a car waiting in the turn pocket still shows amber.", options: { bullet: true, breakLine: true } }, { text: "Decision time " + acc.predictor_compute_ms.p50.toFixed(2) + " ms per frame.", options: { bullet: true } }], { x: 6.95, y: 4.75, w: 5.78, h: 1.6, fontSize: 14, paraSpaceAfter: 6 });
  src(s, "Synthetic physics model: 30-80 km/h, 10 fps, 0.25 m position noise, 5% missed detections. Reproduce: python -m validation.monte_carlo. Not real-world accuracy.");
  s.addNotes("Be exact: these are simulated encounters with known ground truth. The honest story is strong: the stress test found that 16.5 percent of straight-through cars raised a false conflict, we fixed the predictor, and it is now zero in the same test. " + pctTxt(acc.no_conflict.turn_clear.amber_rate) + " of cars that clear early still get an early caution; that is by design.");
}

// ---------------------------------------------------------------- 7 latency
{
  const s = content("Evidence", "Is it in time? Latency, measured and modelled");
  stat(s, 0.6, 1.65, 3.85, Math.round(hud.p50) + " ms", "camera frame to helmet, median", "modelled end to end; p99 " + Math.round(hud.p99) + " ms");
  stat(s, 4.74, 1.65, 3.85, lat.deliver_post_ms[0].p50.toFixed(0) + " ms", "warning API, measured", lat.deliver_post_ms[1].throughput_per_s.toFixed(0) + " warnings/s under load, 0 errors");
  stat(s, 8.88, 1.65, 3.85, (tc.lead_time_s.p50 - hud.p99 / 1000).toFixed(1) + " s", "left for the rider to react", "median lead time minus worst-case delay");
  const hops = lat.helmet_hud_budget_modelled.mean_by_hop_ms;
  const cell = (t, o) => ({ text: t, options: Object.assign({ color: INK, fontSize: 13, fill: { color: CARD }, border: { type: "solid", color: "2A3442", pt: 1 } }, o || {}) });
  const head = (t) => cell(t, { bold: true, color: AMBER });
  s.addTable([
    [head("Hop"), head("Mean"), head("Basis")],
    [cell("Camera frame + detection and tracking"), cell(hops.sense.toFixed(0) + " ms"), cell("10 fps; 29 ms vision latency measured on the dev laptop")],
    [cell("Decision + warning store"), cell(hops.decide.toFixed(0) + " ms"), cell("Measured")],
    [cell("5G, backend to phone"), cell(hops.cellular.toFixed(0) + " ms"), cell("Assumed: median 30 ms, p99 150 ms")],
    [cell("Phone relay + Bluetooth LE"), cell((hops.phone + hops.ble).toFixed(0) + " ms"), cell("Assumed: 30 ms connection interval")],
    [cell("Helmet light, tone, display"), cell(hops.hud.toFixed(0) + " ms"), cell("Assumed")],
  ], { x: 0.6, y: 4.15, w: 12.13, colW: [4.6, 1.5, 6.03], rowH: 0.38, objectName: "latency table" });
  src(s, "API measured over loopback on one laptop: not cellular proof. Radio hops are assumptions to be replaced by field measurements. Reproduce: python -m validation.latency_stress.");
  s.addNotes("Answer to 'how fast, give numbers'. Say clearly which are measured and which are modelled. The stress test also found a database bottleneck under 16 simultaneous senders (p99 3.4 s); write-ahead logging cut it to 0.5 s with zero errors.");
}

// ---------------------------------------------------------------- 8 hardware / frugal
pres.addSection({ title: "Product and business" });
{
  const s = content("Product and business", "Frugal innovation: every part is real and orderable");
  s.addImage({ path: R("hud-exploded.png"), x: 0.6, y: 1.65, w: 6.9, h: 3.88, objectName: "exploded render" });
  T(s, "Rendered product model with part prices. Board passes KiCad rule checks; nothing fabricated yet.", { x: 0.6, y: 5.6, w: 6.9, h: 0.3, fontSize: 11, color: MUTED });
  const cell = (t, o) => ({ text: t, options: Object.assign({ color: INK, fontSize: 13, fill: { color: CARD }, border: { type: "solid", color: "2A3442", pt: 1 } }, o || {}) });
  const head = (t) => cell(t, { bold: true, color: AMBER });
  s.addTable([
    [head("Part"), head("USD")],
    [cell("ESP32-C3 radio module"), cell("2.20")], [cell("Yellow 0.49 in OLED"), cell("3.00")], [cell("Beamsplitter cube + lens"), cell("18-24")],
    [cell("I2S amplifier + speaker"), cell("4.90")], [cell("LiPo cell, charger, protection, USB-C, LEDs"), cell("4.30")], [cell("Cable, PCB, printed casings"), cell("4.50")],
    [cell("Total", { bold: true }), cell("37-43", { bold: true, color: AMBER })],
  ], { x: 7.8, y: 1.65, w: 4.93, colW: [3.83, 1.1], rowH: 0.36, objectName: "bom table" });
  card(s, 7.8, 4.75, 4.93, 1.6, "price card");
  T(s, "BOM about RM 180", { x: 8.05, y: 4.88, w: 4.4, h: 0.4, fontSize: 18, bold: true });
  T(s, "Target price RM 299", { x: 8.05, y: 5.3, w: 4.4, h: 0.4, fontSize: 18, bold: true, color: AMBER });
  T(s, "About 40% gross margin. Junction side adds no new roadside sensor.", { x: 8.05, y: 5.74, w: 4.4, h: 0.5, fontSize: 12, color: MUTED });
  src(s, "Small-quantity prices on 9 Dec 2026, several are estimates (see hardware/helmet-hud/datasheet-notes). RM at about 4.45 per USD. Price and margin are targets, not validated.");
  s.addNotes("DEAN-style beat: the secret is where the cost sits. The rider's unit is a Bluetooth light, tone and display. The expensive intelligence runs once per junction on cameras that are already there. The glass cube is half the BOM; a light-bar-only version is about USD 12.");
}

// ---------------------------------------------------------------- 9 prototype
{
  const s = content("Product and business", "What already works today");
  const items = [["Vision", "YOLOv8 + ByteTrack on video or RTSP, 29 ms a frame"], ["Junction Studio", "Pixel-to-metre calibration and lane zones"], ["Prediction", "monitor / caution / conflict / unavailable, with reasons"],
                 ["Roadside display", "iPad page: AWAS MOTOSIKAL, expiry, render ACK"], ["5G Control Centre", "Per-warning latency and delivery log"], ["Operator workflow", "Incident review with full audit trail"]];
  items.forEach((it, i) => {
    const x = 0.6 + (i % 2) * 3.55, y = 1.65 + Math.floor(i / 2) * 1.55;
    card(s, x, y, 3.35, 1.35, "module card");
    T(s, it[0], { x: x + 0.25, y: y + 0.15, w: 2.9, h: 0.4, fontSize: 16, bold: true, color: AMBER });
    T(s, it[1], { x: x + 0.25, y: y + 0.58, w: 2.9, h: 0.7, fontSize: 12 });
  });
  s.addImage({ path: path.join(__dirname, "assets", "pcb-crop.png"), x: 7.9, y: 1.65, w: 4.83, h: 2.72, objectName: "pcb render" });
  T(s, "Helmet board: 58 x 20 mm, 2 layers, routed, 0 rule violations", { x: 7.9, y: 4.5, w: 4.83, h: 0.35, fontSize: 12, color: MUTED });
  stat(s, 7.9, 4.95, 2.3, "54", "backend tests", "plus 19 frontend");
  stat(s, 10.43, 4.95, 2.3, "66", "board parts", "all with part numbers");
  T(s, "One full-stack app (React + FastAPI). The helmet unit is designed, not yet built.", { x: 0.6, y: 6.35, w: 7.0, h: 0.3, fontSize: 13, bold: true });
  s.addNotes("Prototype is 35 percent of the score. Demo the software live: video in, tracks, decision, roadside iPad lights up, latency logged. Then show the helmet hardware as the designed next step.");
}

// ---------------------------------------------------------------- 10 impact / market
{
  const s = content("Product and business", "Who it protects first, and how it scales");
  const ph = [["Phase 1", "Pilot", "3 junctions, 50 volunteer riders, 8 weeks. Measure real latency and false alerts."], ["Phase 2", "Fleets", "P-hailing platforms co-fund units for riders: fewer crashes, lower claims, safer workforce."], ["Phase 3", "Cities", "Councils switch on junctions that already have cameras. Riders buy the unit direct."]];
  ph.forEach((p, i) => {
    const x = 0.6 + i * 4.14;
    card(s, x, 1.65, 3.85, 2.55, "phase card");
    T(s, p[0], { x: x + 0.3, y: 1.8, w: 3.2, h: 0.35, fontSize: 13, bold: true, color: MUTED });
    T(s, p[1], { x: x + 0.3, y: 2.15, w: 3.2, h: 0.55, fontSize: 26, bold: true, color: AMBER });
    T(s, p[2], { x: x + 0.3, y: 2.8, w: 3.25, h: 1.3, fontSize: 14 });
  });
  stat(s, 0.6, 4.4, 3.85, "0", "new roadside sensors", "software on existing CCTV");
  stat(s, 4.74, 4.4, 3.85, "RM 299", "target price per rider", "one-off, no bike modification");
  stat(s, 8.88, 4.4, 3.85, "SDG 3.6", "halve road deaths and injuries", "also SDG 11: safer cities");
  s.addNotes("MAX-style scalability beat from the winning pitch: B2C direct, then B2B fleet partnerships where the platform subsidises half the device, then city roll-out. The gig workforce is the first beneficiary. Do not quote a crash-reduction percentage: we have none.");
}

// ---------------------------------------------------------------- 11 limits
pres.addSection({ title: "Close" });
{
  const s = content("Close", "What we have not proven yet");
  const L = ["Accuracy on real footage, at night and in rain", "Latency over a real 5G network and real Bluetooth", "That riders react in time, or that crashes fall", "Eye safety of a display pod 30 mm from the eye", "Demand, price and the cost per junction"];
  L.forEach((t, i) => {
    const y = 1.7 + i * 0.86;
    s.addShape(pres.ShapeType.ellipse, { x: 0.6, y: y + 0.08, w: 0.44, h: 0.44, fill: { color: CARD }, line: { color: AMBER, width: 1.5 }, objectName: "open item" });
    T(s, t, { x: 1.3, y, w: 6.2, h: 0.6, fontSize: 18, valign: "middle" });
  });
  card(s, 7.9, 1.7, 4.83, 4.0, "next card");
  T(s, "Next 90 days", { x: 8.2, y: 1.9, w: 4.2, h: 0.5, fontSize: 22, bold: true, color: AMBER });
  T(s, [{ text: "Build 5 helmet units, bench-test optics and audio", options: { bullet: true, breakLine: true } }, { text: "Measure the cellular and Bluetooth hops for real", options: { bullet: true, breakLine: true } }, { text: "Score the predictor on authorised real footage", options: { bullet: true, breakLine: true } }, { text: "Closed-course trial before any road use", options: { bullet: true } }], { x: 8.2, y: 2.5, w: 4.3, h: 3.0, fontSize: 15, paraSpaceAfter: 10 });
  s.addNotes("Judges trust a team that knows its limits. No 'world first', no claim of avoided crashes, no certification claim.");
}

// ---------------------------------------------------------------- 12 close
{
  const s = pres.addSlide({ masterName: "HERO", sectionTitle: "Close" });
  s.addImage({ path: R("hud-hero.png"), x: 7.1, y: 1.75, w: 6.23, h: 3.5, objectName: "product render" });
  T(s, "Is the life of a kapcai rider worth less than the life of a premium rider?", { x: 0.7, y: 1.3, w: 6.1, h: 2.3, fontSize: 30, bold: true, fontFace: THEME.headFontFace });
  T(s, "No.", { x: 0.7, y: 3.7, w: 4, h: 1.1, fontSize: 66, bold: true, color: AMBER, fontFace: THEME.headFontFace });
  T(s, "MOTO360: assess cameras, predict conflicts, warn in time.", { x: 0.7, y: 5.1, w: 6.0, h: 0.5, fontSize: 18, bold: true });
  T(s, "Help us close the Safety Inequality Gap.", { x: 0.7, y: 5.6, w: 6.0, h: 0.5, fontSize: 18, color: MUTED });
  T(s, FOOT, { x: 0.7, y: 7.02, w: 9, h: 0.3, fontSize: 10, color: MUTED });
  s.addNotes("MARIAH close, word for word from the winning pitch structure: we started with a moral question. Our answer is an emphatic no.");
}

(async () => {
  const out = path.join(__dirname, "MOTO360-pitch.pptx");
  await pres.writeFile({ fileName: out });
  const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
  await applyTheme(out, THEME);
  console.log("wrote", out);
})();
