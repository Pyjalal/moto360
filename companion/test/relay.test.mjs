import assert from "node:assert/strict";
import { test } from "node:test";

import { HudModel } from "../hud-model.js";
import { decodeCaution } from "../protocol.js";
import { Relay, defaultBaseUrl } from "../relay.js";

function harness() {
  const clock = { t: 0, wall: Date.parse("2026-01-01T00:00:00Z") };
  const sent = [];
  const transport = {
    connected: true,
    async write(bytes) {
      sent.push(Uint8Array.from(bytes));
    },
  };
  const backend = { body: null, fail: false, urls: [] };
  const relay = new Relay({
    baseUrl: "http://backend.test:8000/",
    transport,
    now: () => clock.t,
    wallNow: () => clock.wall + clock.t,
    fetchImpl: async (url) => {
      backend.urls.push(url);
      if (backend.fail) throw new Error("network down");
      return { ok: true, status: 200, json: async () => backend.body };
    },
  });
  const advance = async (ms) => {
    clock.t += ms;
    await relay.tick();
  };
  return { relay, clock, sent, transport, backend, advance };
}

const liveWarning = (id, expiresInMs, wall) => ({
  event_id: id,
  sequence: 1,
  state: "conflict",
  junction_id: "J1",
  expires_at: new Date(wall + expiresInMs).toISOString(),
});

test("default base URL is the page host on port 8000", () => {
  assert.equal(defaultBaseUrl({ hostname: "192.168.1.20" }), "http://192.168.1.20:8000");
});

test("polls /warning/current and sends a monitor heartbeat with rising seq", async () => {
  const h = harness();
  await h.relay.tick();
  assert.equal(h.backend.urls[0], "http://backend.test:8000/warning/current");
  // Before the first backend answer the relay does not know the backend is up,
  // so the very first message is unavailable; monitor follows the first good poll.
  assert.deepEqual(h.sent.map((b) => decodeCaution(b).state), [2, 0]);
  await h.advance(250);
  await h.advance(250);
  assert.equal(h.sent.length, 2); // unchanged state, heartbeat not yet due
  await h.advance(250);
  assert.equal(h.sent.length, 3);
  assert.deepEqual(h.sent.map((b) => decodeCaution(b).seq), [1, 2, 3]);
});

test("a new warning is sent on the same tick, without waiting for the heartbeat", async () => {
  const h = harness();
  await h.relay.tick();
  h.backend.body = liveWarning("a", 3000, h.clock.wall + 250);
  await h.advance(250);
  const last = decodeCaution(h.sent.at(-1));
  assert.deepEqual([last.state, last.side, last.ttlMs], [1, 3, 3000]);
  assert.equal(h.sent.length, 3); // unavailable, monitor, then caution at 250 ms
});

test("backend failure becomes unavailable once the last good fetch is stale", async () => {
  const h = harness();
  await h.relay.tick();
  h.backend.fail = true;
  for (let i = 0; i < 8; i += 1) await h.advance(250);
  assert.equal(decodeCaution(h.sent.at(-1)).state, 2);
  assert.equal(h.relay.backendOk, false);
  assert.match(h.relay.stats.backendError, /network down/);
});

test("nothing is written and seq does not advance while the helmet is disconnected", async () => {
  const h = harness();
  h.transport.connected = false;
  await h.relay.tick();
  await h.advance(1000);
  assert.equal(h.sent.length, 0);
  assert.equal(h.relay.seq, 0);
  h.transport.connected = true;
  await h.advance(250);
  assert.ok(h.sent.length >= 1);
});

test("relay output keeps a HUD model alive and expires a caution by ttl", async () => {
  const h = harness();
  const hud = new HudModel();
  const feed = () => {
    while (h.sent.length) hud.receive(h.sent.shift(), h.clock.t);
  };
  h.backend.body = liveWarning("a", 1000, h.clock.wall);
  await h.relay.tick();
  feed();
  assert.equal(hud.display(h.clock.t).state, 1);
  for (let i = 0; i < 12; i += 1) {
    if (i === 2) h.backend.body = null; // backend drops the warning
    await h.advance(250);
    feed();
    assert.notEqual(hud.display(h.clock.t).state, 2, `heartbeat lost at ${h.clock.t} ms`);
  }
  assert.equal(hud.display(h.clock.t).state, 0);
});

test("timings are recorded per poll and per write", async () => {
  const h = harness();
  await h.relay.tick();
  assert.equal(typeof h.relay.stats.fetchMs, "number");
  assert.equal(typeof h.relay.stats.bleWriteMs, "number");
  assert.equal(h.relay.stats.lastBytes.length, 8);
});
