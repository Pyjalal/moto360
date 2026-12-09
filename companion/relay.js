// Relay loop: poll the MOTO360 backend, map the warning to a HUD message and
// write it to the helmet transport. No DOM access; fetch and clock are
// injectable so the loop can be tested in Node.

import { encodeCaution, mapWarning, FLAG_MUTE_TONE } from "./protocol.js";

export function defaultBaseUrl(loc = globalThis.location) {
  const host = loc && loc.hostname ? loc.hostname : "localhost";
  return `http://${host}:8000`;
}

export class Relay {
  constructor({
    baseUrl = defaultBaseUrl(),
    transport = null,
    pollMs = 250,
    timeoutMs = 800, // a fetch slower than this is abandoned
    staleMs = 1500, // no successful fetch for this long -> backend counts as down
    heartbeatMs = 750, // resend interval; with the 250 ms tick this stays under 1 s
    fetchImpl = (...args) => globalThis.fetch(...args),
    now = () => performance.now(),
    wallNow = () => Date.now(),
    onUpdate = () => {},
  } = {}) {
    Object.assign(this, { transport, pollMs, timeoutMs, staleMs, heartbeatMs, onUpdate });
    this.setBaseUrl(baseUrl);
    this._fetch = fetchImpl;
    this._now = now;
    this._wallNow = wallNow;
    this.muteTone = false;
    this.seq = 0;
    this.running = false;
    this._timer = null;
    this._polling = false;
    this._writing = false;
    this._lastKey = null;
    this._lastSentAt = null;
    this._lastOkAt = null;
    this.warning = null;
    this.stats = {
      polls: 0,
      pollFailures: 0,
      backendError: null,
      fetchMs: null, // duration of the last successful GET /warning/current
      sent: 0,
      writeFailures: 0,
      writeError: null,
      bleWriteMs: null, // duration of the last transport write
      lastBytes: null,
      lastMessage: null,
      lastSentWallMs: null,
    };
  }

  setBaseUrl(baseUrl) {
    this.baseUrl = String(baseUrl).trim().replace(/\/+$/, "");
    this._lastOkAt = null;
    this.warning = null;
  }

  setTransport(transport) {
    this.transport = transport;
    this._lastKey = null;
  }

  get backendOk() {
    return this._lastOkAt !== null && this._now() - this._lastOkAt <= this.staleMs;
  }

  /** The message the relay would send right now. */
  currentMapping() {
    return mapWarning(this.warning, this._wallNow(), this.backendOk);
  }

  start() {
    if (this.running) return;
    this.running = true;
    this._timer = setInterval(() => this.tick(), this.pollMs);
    this.tick();
  }

  stop() {
    this.running = false;
    clearInterval(this._timer);
    this._timer = null;
  }

  /** One loop step: start a poll if none is in flight, then send if due. */
  tick() {
    const poll = this._polling ? null : this._poll();
    const send = this._maybeSend();
    return Promise.all([poll, send]);
  }

  async _poll() {
    this._polling = true;
    const started = this._now();
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    this.stats.polls += 1;
    try {
      const response = await this._fetch(`${this.baseUrl}/warning/current`, {
        signal: controller.signal,
        cache: "no-store",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const body = await response.json();
      if (body !== null && (typeof body !== "object" || Array.isArray(body))) {
        throw new Error("unexpected response body");
      }
      this.warning = body;
      this._lastOkAt = this._now();
      this.stats.fetchMs = this._lastOkAt - started;
      this.stats.backendError = null;
    } catch (error) {
      this.stats.pollFailures += 1;
      this.stats.backendError =
        error && error.name === "AbortError" ? `timeout after ${this.timeoutMs} ms` : String(error?.message ?? error);
    } finally {
      clearTimeout(timer);
      this._polling = false;
    }
    await this._maybeSend(); // send immediately when the poll changed the state
    this.onUpdate();
  }

  async _maybeSend() {
    const transport = this.transport;
    if (!transport || !transport.connected) {
      this._lastKey = null; // force an immediate message after (re)connect
      return;
    }
    if (this._writing) return;
    const mapping = this.currentMapping();
    const flags = this.muteTone ? FLAG_MUTE_TONE : 0;
    const eventId = mapping.state === 1 ? this.warning?.event_id ?? "" : "";
    const key = `${mapping.state}|${mapping.side}|${flags}|${eventId}`;
    const now = this._now();
    const due =
      key !== this._lastKey || this._lastSentAt === null || now - this._lastSentAt >= this.heartbeatMs;
    if (!due) return;

    this.seq = (this.seq + 1) & 0xffff;
    const message = { state: mapping.state, side: mapping.side, ttlMs: mapping.ttlMs, seq: this.seq, flags };
    const bytes = encodeCaution(message);
    this._writing = true;
    const started = this._now();
    try {
      await transport.write(bytes);
      const done = this._now();
      this.stats.bleWriteMs = done - started;
      this.stats.sent += 1;
      this.stats.writeError = null;
      this.stats.lastBytes = bytes;
      this.stats.lastMessage = { ...message, reason: mapping.reason };
      this.stats.lastSentWallMs = this._wallNow();
      this._lastKey = key;
      this._lastSentAt = done;
    } catch (error) {
      this.stats.writeFailures += 1;
      this.stats.writeError = String(error?.message ?? error);
    } finally {
      this._writing = false;
    }
    this.onUpdate();
  }
}
