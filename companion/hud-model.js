// In-page model of the helmet HUD state machine described in PROTOCOL.md
// ("HUD behaviour"). This is a model written from the document, not the
// firmware. It is used by the SIMULATED transport and by the on-screen mirror.
// Time is always passed in, so the model is deterministic and testable.

import {
  decodeCaution,
  HEARTBEAT_TIMEOUT_MS,
  STATE_CAUTION,
  STATE_MONITOR,
  STATE_UNAVAILABLE,
  SIDE_NONE,
} from "./protocol.js";

export class HudModel {
  constructor() {
    this.reset();
  }

  /** Power-on state: unavailable until the first valid message. */
  reset() {
    this.lastValidAt = null;
    this.lastSeq = null;
    this.commanded = STATE_UNAVAILABLE;
    this.side = SIDE_NONE;
    this.cautionUntil = 0;
    this.muted = false;
    this.accepted = 0;
    this.dropped = 0;
    this.duplicates = 0;
  }

  /** The link dropped: the HUD shows unavailable by itself. */
  linkDropped() {
    this.lastValidAt = null;
    this.commanded = STATE_UNAVAILABLE;
    this.side = SIDE_NONE;
  }

  /**
   * Feed one write to the caution characteristic.
   * Returns "accepted", "duplicate" or "dropped".
   * A duplicate is ignored completely; it does not count as a heartbeat here
   * (the stricter reading of PROTOCOL.md).
   */
  receive(bytes, nowMs) {
    const message = decodeCaution(bytes);
    if (!message) {
      this.dropped += 1;
      return "dropped";
    }
    if (this.lastSeq !== null && message.seq === this.lastSeq) {
      this.duplicates += 1;
      return "duplicate";
    }
    this.lastSeq = message.seq;
    this.lastValidAt = nowMs;
    this.commanded = message.state;
    this.muted = message.muted;
    if (message.state === STATE_CAUTION) {
      this.side = message.side;
      this.cautionUntil = nowMs + message.ttlMs;
    } else {
      this.side = SIDE_NONE;
    }
    this.accepted += 1;
    return "accepted";
  }

  /** What the HUD shows at nowMs. */
  display(nowMs) {
    const heartbeatAlive =
      this.lastValidAt !== null && nowMs - this.lastValidAt < HEARTBEAT_TIMEOUT_MS;
    if (!heartbeatAlive) return { state: STATE_UNAVAILABLE, side: SIDE_NONE };
    if (this.commanded === STATE_CAUTION) {
      if (nowMs < this.cautionUntil) return { state: STATE_CAUTION, side: this.side };
      return { state: STATE_MONITOR, side: SIDE_NONE }; // ttl ran out, heartbeat alive
    }
    return { state: this.commanded, side: SIDE_NONE };
  }

  /** 4-byte status message. Battery is 255 (unknown): the model has no battery. */
  statusBytes(nowMs) {
    const seq = this.lastSeq ?? 0;
    return new Uint8Array([this.display(nowMs).state, 255, seq & 0xff, seq >> 8]);
  }
}
