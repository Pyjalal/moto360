// Helmet HUD Bluetooth LE protocol v1.
// Source of truth: hardware/helmet-hud/firmware/PROTOCOL.md. Pure functions only.

export const DEVICE_NAME = "MOTO360-HUD";
export const SERVICE_UUID = "6d360001-4d4f-544f-3336-300000000001";
export const CAUTION_CHAR_UUID = "6d360002-4d4f-544f-3336-300000000001";
export const STATUS_CHAR_UUID = "6d360003-4d4f-544f-3336-300000000001";

export const STATE_MONITOR = 0;
export const STATE_CAUTION = 1;
export const STATE_UNAVAILABLE = 2;

export const SIDE_NONE = 0;
export const SIDE_LEFT = 1;
export const SIDE_RIGHT = 2;
export const SIDE_AHEAD = 3;

export const FLAG_MUTE_TONE = 0x01;

export const MESSAGE_LENGTH = 8;
export const STATUS_LENGTH = 4;
export const HEARTBEAT_TIMEOUT_MS = 2000;
export const MAX_CAUTION_TTL_MS = 5000;
// ttl_ms sent with monitor/unavailable messages. PROTOCOL.md only gives ttl a
// meaning for caution; this matches the HUD heartbeat window.
export const IDLE_TTL_MS = 2000;

/** CRC-8: polynomial 0x07, init 0x00, no reflection, no final XOR. */
export function crc8(bytes) {
  let crc = 0;
  for (const byte of bytes) {
    crc ^= byte & 0xff;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = crc & 0x80 ? ((crc << 1) ^ 0x07) & 0xff : (crc << 1) & 0xff;
    }
  }
  return crc;
}

function isInt(value, min, max) {
  return Number.isInteger(value) && value >= min && value <= max;
}

/** Build the 8-byte caution message. Throws on any field the HUD would reject. */
export function encodeCaution({ state, side = SIDE_NONE, ttlMs, seq, flags = 0 }) {
  if (!isInt(state, 0, 2)) throw new RangeError("state must be 0, 1 or 2");
  if (!isInt(side, 0, 3)) throw new RangeError("side must be 0 to 3");
  if (!isInt(ttlMs, 0, 0xffff)) throw new RangeError("ttlMs must be 0 to 65535");
  if (state === STATE_CAUTION && ttlMs === 0) throw new RangeError("ttlMs 0 is invalid for caution");
  if (!isInt(seq, 0, 0xffff)) throw new RangeError("seq must be 0 to 65535");
  if (!isInt(flags, 0, 0xff) || (flags & ~FLAG_MUTE_TONE) !== 0) {
    throw new RangeError("only flag bit 0 (mute tone) may be set");
  }
  const bytes = new Uint8Array(MESSAGE_LENGTH);
  bytes[0] = state;
  bytes[1] = side;
  bytes[2] = ttlMs & 0xff;
  bytes[3] = ttlMs >> 8;
  bytes[4] = seq & 0xff;
  bytes[5] = seq >> 8;
  bytes[6] = flags;
  bytes[7] = crc8(bytes.subarray(0, 7));
  return bytes;
}

/**
 * Parse a caution message the way the HUD does. Returns null for a bad length,
 * bad CRC or invalid field (the HUD drops those).
 */
export function decodeCaution(bytes) {
  if (!bytes || bytes.length !== MESSAGE_LENGTH) return null;
  if (crc8(bytes.subarray(0, 7)) !== bytes[7]) return null;
  const state = bytes[0];
  const side = bytes[1];
  const ttlMs = bytes[2] | (bytes[3] << 8);
  const seq = bytes[4] | (bytes[5] << 8);
  const flags = bytes[6];
  if (state > 2 || side > 3) return null;
  if (state === STATE_CAUTION && ttlMs === 0) return null;
  return { state, side, ttlMs, seq, flags, muted: (flags & FLAG_MUTE_TONE) !== 0 };
}

/** Parse the 4-byte status message. Returns null if it is not a valid status. */
export function decodeStatus(input) {
  let bytes = input;
  if (input instanceof DataView) {
    bytes = new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  if (!bytes || bytes.length !== STATUS_LENGTH) return null;
  const state = bytes[0];
  if (state > 2) return null;
  const raw = bytes[1];
  const battery = raw <= 100 ? raw : null; // 255 (or anything out of range) = unknown
  return { state, battery, lastSeq: bytes[2] | (bytes[3] << 8) };
}

/**
 * PROTOCOL.md "Phone side" mapping.
 *
 *   backend unreachable or stale        -> unavailable (2)
 *   non-expired caution or conflict     -> caution (1), ttl = remaining lifetime capped at 5000
 *   nothing current (null or expired)   -> monitor (0)
 *
 * A warning that cannot be understood (bad expires_at, unknown state) maps to
 * unavailable: fail visible rather than guess.
 *
 * The backend warning has no side field, so a caution is always sent as "ahead".
 */
export function mapWarning(warning, nowMs, backendOk) {
  const idle = (state, reason) => ({ state, side: SIDE_NONE, ttlMs: IDLE_TTL_MS, reason });
  if (!backendOk) return idle(STATE_UNAVAILABLE, "backend unreachable or stale");
  if (warning === null || warning === undefined) return idle(STATE_MONITOR, "no current warning");
  if (typeof warning !== "object") return idle(STATE_UNAVAILABLE, "unreadable warning");
  const expiresMs = typeof warning.expires_at === "string" ? Date.parse(warning.expires_at) : NaN;
  if (!Number.isFinite(expiresMs)) return idle(STATE_UNAVAILABLE, "warning has no valid expires_at");
  if (warning.state !== "caution" && warning.state !== "conflict") {
    return idle(STATE_UNAVAILABLE, "warning has an unknown state");
  }
  const remaining = Math.floor(expiresMs - nowMs);
  if (remaining <= 0) return idle(STATE_MONITOR, "warning expired");
  return {
    state: STATE_CAUTION,
    side: SIDE_AHEAD,
    ttlMs: Math.min(remaining, MAX_CAUTION_TTL_MS),
    reason: `backend ${warning.state}`,
  };
}

export function toHex(bytes) {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0").toUpperCase()).join(" ");
}

export const STATE_NAMES = ["monitor", "caution", "unavailable"];
export const SIDE_NAMES = ["none", "left", "right", "ahead"];
