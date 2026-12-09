import assert from "node:assert/strict";
import { test } from "node:test";

import { HudModel } from "../hud-model.js";
import {
  crc8,
  decodeCaution,
  decodeStatus,
  encodeCaution,
  mapWarning,
  toHex,
} from "../protocol.js";

const ascii = (text) => Uint8Array.from(text, (ch) => ch.charCodeAt(0));
const NOW = Date.parse("2026-01-01T00:00:00.000Z");
const warning = (overrides = {}) => ({
  event_id: "11111111-1111-4111-8111-111111111111",
  sequence: 7,
  created_at: "2026-01-01T00:00:00+00:00",
  expires_at: "2026-01-01T00:00:03+00:00",
  junction_id: "J1",
  camera_id: "C1",
  state: "caution",
  reasons: ["test"],
  ...overrides,
});

// --- CRC and encoding -------------------------------------------------------

test("crc8 check value for 123456789 is 0xF4", () => {
  assert.equal(crc8(ascii("123456789")), 0xf4);
});

test("crc8 of nothing is the init value 0x00", () => {
  assert.equal(crc8(new Uint8Array(0)), 0x00);
});

test("PROTOCOL.md example: caution, right, 3000 ms, seq 1, flags 0", () => {
  const bytes = encodeCaution({ state: 1, side: 2, ttlMs: 3000, seq: 1, flags: 0 });
  assert.equal(bytes.length, 8);
  assert.equal(toHex(bytes.subarray(0, 7)), "01 02 B8 0B 01 00 00");
  // 0xB4 was computed independently (Python) for these seven bytes.
  assert.equal(bytes[7], 0xb4);
  assert.equal(bytes[7], crc8(bytes.subarray(0, 7)));
});

test("ttl and seq are little-endian uint16", () => {
  const bytes = encodeCaution({ state: 1, side: 3, ttlMs: 0x1234, seq: 0xabcd, flags: 1 });
  assert.deepEqual([...bytes.subarray(2, 7)], [0x34, 0x12, 0xcd, 0xab, 0x01]);
  const max = encodeCaution({ state: 0, side: 0, ttlMs: 0xffff, seq: 0xffff });
  assert.deepEqual([...max.subarray(2, 6)], [0xff, 0xff, 0xff, 0xff]);
});

test("encodeCaution rejects fields the HUD would drop", () => {
  const ok = { state: 1, side: 3, ttlMs: 1000, seq: 1, flags: 0 };
  assert.throws(() => encodeCaution({ ...ok, state: 3 }), RangeError);
  assert.throws(() => encodeCaution({ ...ok, side: 4 }), RangeError);
  assert.throws(() => encodeCaution({ ...ok, ttlMs: 0 }), RangeError);
  assert.throws(() => encodeCaution({ ...ok, ttlMs: 65536 }), RangeError);
  assert.throws(() => encodeCaution({ ...ok, seq: 65536 }), RangeError);
  assert.throws(() => encodeCaution({ ...ok, seq: 1.5 }), RangeError);
  assert.throws(() => encodeCaution({ ...ok, flags: 2 }), RangeError);
  assert.doesNotThrow(() => encodeCaution({ state: 0, side: 0, ttlMs: 0, seq: 0 }));
});

test("decodeCaution round-trips and rejects bad length, CRC and fields", () => {
  const bytes = encodeCaution({ state: 1, side: 1, ttlMs: 2500, seq: 300, flags: 1 });
  assert.deepEqual(decodeCaution(bytes), { state: 1, side: 1, ttlMs: 2500, seq: 300, flags: 1, muted: true });
  assert.equal(decodeCaution(bytes.subarray(0, 7)), null);
  const badCrc = Uint8Array.from(bytes);
  badCrc[7] ^= 0x01;
  assert.equal(decodeCaution(badCrc), null);
  const badState = Uint8Array.from([3, 0, 1, 0, 1, 0, 0, 0]);
  badState[7] = crc8(badState.subarray(0, 7));
  assert.equal(decodeCaution(badState), null);
  const zeroTtl = Uint8Array.from([1, 3, 0, 0, 1, 0, 0, 0]);
  zeroTtl[7] = crc8(zeroTtl.subarray(0, 7));
  assert.equal(decodeCaution(zeroTtl), null);
});

test("decodeStatus reads state, battery and little-endian seq", () => {
  assert.deepEqual(decodeStatus(Uint8Array.from([1, 87, 0x34, 0x12])), { state: 1, battery: 87, lastSeq: 0x1234 });
  assert.deepEqual(decodeStatus(Uint8Array.from([2, 255, 0, 0])), { state: 2, battery: null, lastSeq: 0 });
  const view = new DataView(Uint8Array.from([9, 9, 0, 100, 0x02, 0x01]).buffer, 2, 4);
  assert.deepEqual(decodeStatus(view), { state: 0, battery: 100, lastSeq: 0x0102 });
  assert.equal(decodeStatus(Uint8Array.from([1, 2, 3])), null);
  assert.equal(decodeStatus(Uint8Array.from([3, 50, 0, 0])), null);
});

// --- Phone-side mapping -----------------------------------------------------

test("mapping: caution -> state 1, side ahead, ttl = remaining lifetime", () => {
  const m = mapWarning(warning(), NOW, true);
  assert.deepEqual([m.state, m.side, m.ttlMs], [1, 3, 3000]);
});

test("mapping: conflict maps to the same single caution state", () => {
  const m = mapWarning(warning({ state: "conflict" }), NOW + 1000, true);
  assert.deepEqual([m.state, m.side, m.ttlMs], [1, 3, 2000]);
});

test("mapping: ttl is capped at 5000 ms", () => {
  const m = mapWarning(warning({ expires_at: "2026-01-01T00:00:10+00:00" }), NOW, true);
  assert.equal(m.ttlMs, 5000);
});

test("mapping: backend isoformat with microseconds parses", () => {
  const m = mapWarning(warning({ expires_at: "2026-01-01T00:00:01.500000+00:00" }), NOW, true);
  assert.deepEqual([m.state, m.ttlMs], [1, 1500]);
});

test("mapping: expired warning -> monitor", () => {
  assert.equal(mapWarning(warning(), NOW + 3000, true).state, 0);
  assert.equal(mapWarning(warning(), NOW + 60000, true).state, 0);
});

test("mapping: null (nothing current) -> monitor, side none", () => {
  const m = mapWarning(null, NOW, true);
  assert.deepEqual([m.state, m.side], [0, 0]);
});

test("mapping: backend down -> unavailable even with a live warning", () => {
  assert.equal(mapWarning(warning(), NOW, false).state, 2);
  assert.equal(mapWarning(null, NOW, false).state, 2);
});

test("mapping: unreadable warning -> unavailable (fail visible)", () => {
  assert.equal(mapWarning(warning({ expires_at: "soon" }), NOW, true).state, 2);
  assert.equal(mapWarning(warning({ expires_at: undefined }), NOW, true).state, 2);
  assert.equal(mapWarning(warning({ state: "monitor" }), NOW, true).state, 2);
  assert.equal(mapWarning("warning", NOW, true).state, 2);
});

test("every mapping result encodes to a message the HUD accepts", () => {
  const cases = [
    mapWarning(warning(), NOW, true),
    mapWarning(warning(), NOW + 2999.5, true),
    mapWarning(null, NOW, true),
    mapWarning(null, NOW, false),
  ];
  cases.forEach((m, i) => {
    const decoded = decodeCaution(encodeCaution({ ...m, seq: i, flags: 0 }));
    assert.notEqual(decoded, null);
    assert.equal(decoded.state, m.state);
  });
});

// --- Simulated HUD state machine -------------------------------------------

const msg = (state, seq, ttlMs = 2000, side = 0) => encodeCaution({ state, side, ttlMs, seq, flags: 0 });

test("HUD: unavailable before the first valid message", () => {
  const hud = new HudModel();
  assert.equal(hud.display(0).state, 2);
  assert.equal(hud.display(10000).state, 2);
});

test("HUD: heartbeat timeout after 2000 ms without a valid message", () => {
  const hud = new HudModel();
  assert.equal(hud.receive(msg(0, 1), 1000), "accepted");
  assert.equal(hud.display(1000).state, 0);
  assert.equal(hud.display(2999).state, 0);
  assert.equal(hud.display(3000).state, 2);
  hud.receive(msg(0, 2), 3500);
  assert.equal(hud.display(3600).state, 0);
});

test("HUD: caution ends at ttl and returns to monitor while heartbeat is alive", () => {
  const hud = new HudModel();
  hud.receive(msg(1, 1, 1500, 2), 0);
  assert.deepEqual(hud.display(100), { state: 1, side: 2 });
  hud.receive(msg(0, 2), 900); // heartbeat does not cancel... it replaces the state
  assert.equal(hud.display(950).state, 0);
  hud.receive(msg(1, 3, 1500, 3), 1000);
  assert.deepEqual(hud.display(2499), { state: 1, side: 3 });
  assert.deepEqual(hud.display(2500), { state: 0, side: 0 });
  assert.equal(hud.display(3000).state, 2); // and no heartbeat since 1000 -> unavailable
});

test("HUD: a long caution with no further message becomes unavailable at 2000 ms", () => {
  const hud = new HudModel();
  hud.receive(msg(1, 1, 5000, 3), 0);
  assert.equal(hud.display(1999).state, 1);
  assert.equal(hud.display(2000).state, 2);
});

test("HUD: bad CRC, bad length and invalid fields are dropped and never displayed", () => {
  const hud = new HudModel();
  const bad = msg(1, 1, 3000, 3);
  bad[7] ^= 0xff;
  assert.equal(hud.receive(bad, 0), "dropped");
  assert.equal(hud.receive(msg(1, 1).subarray(0, 5), 0), "dropped");
  assert.equal(hud.display(10).state, 2);
  hud.receive(msg(0, 5), 100);
  assert.equal(hud.receive(bad, 200), "dropped");
  assert.equal(hud.display(300).state, 0);
});

test("HUD: duplicate seq is ignored, any different seq is accepted", () => {
  const hud = new HudModel();
  hud.receive(msg(0, 9), 0);
  assert.equal(hud.receive(msg(1, 9, 3000, 3), 100), "duplicate");
  assert.equal(hud.display(150).state, 0);
  assert.equal(hud.receive(msg(1, 3, 3000, 3), 200), "accepted"); // lower seq still accepted
  assert.equal(hud.display(250).state, 1);
});

test("HUD: link drop shows unavailable; explicit unavailable is shown", () => {
  const hud = new HudModel();
  hud.receive(msg(1, 1, 3000, 3), 0);
  hud.linkDropped();
  assert.equal(hud.display(10).state, 2);
  hud.receive(msg(2, 2), 20);
  assert.equal(hud.display(30).state, 2);
  assert.deepEqual([...hud.statusBytes(30)], [2, 255, 2, 0]);
});
