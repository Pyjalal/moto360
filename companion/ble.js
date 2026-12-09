// Helmet transports. Both expose the same interface:
//   kind, label, connected, connect(), disconnect(), write(bytes),
//   onState(state, detail), onStatus(decodedStatus)

import { HudModel } from "./hud-model.js";
import { CAUTION_CHAR_UUID, SERVICE_UUID, STATUS_CHAR_UUID, decodeStatus } from "./protocol.js";

/** Can this browser use Web Bluetooth here? Returns { supported, reason }. */
export function bluetoothSupport(nav = globalThis.navigator, secure = globalThis.isSecureContext) {
  const ua = (nav && nav.userAgent) || "";
  const isIOS = /iPad|iPhone|iPod/.test(ua) || (/Macintosh/.test(ua) && nav && nav.maxTouchPoints > 1);
  if (isIOS) {
    return {
      supported: false,
      reason:
        "iOS and iPadOS browsers (Safari, and Chrome on iOS) do not support Web Bluetooth. Use Chrome on Android or on a desktop computer.",
    };
  }
  if (secure === false) {
    return {
      supported: false,
      reason:
        "Web Bluetooth only works on HTTPS or localhost. This page was loaded over plain HTTP from another address.",
    };
  }
  if (!nav || !nav.bluetooth) {
    return {
      supported: false,
      reason:
        "This browser does not support Web Bluetooth. Use Chrome on Android or Chrome / Edge on a desktop computer.",
    };
  }
  return { supported: true, reason: "" };
}

class TransportBase {
  constructor() {
    this.connected = false;
    this.state = "disconnected";
    this.onState = () => {};
    this.onStatus = () => {};
  }

  _setState(state, detail = "") {
    this.state = state;
    this.connected = state === "connected";
    this.onState(state, detail);
  }
}

/** Real helmet over Web Bluetooth. Never tested against real hardware. */
export class WebBluetoothTransport extends TransportBase {
  constructor() {
    super();
    this.kind = "bluetooth";
    this.label = "Helmet (Bluetooth LE)";
    this.writeMode = null; // "with-response" or "without-response"
    this.deviceName = "";
    this._device = null;
    this._caution = null;
    this._wanted = false;
    this._retryTimer = null;
    this._onDisconnected = () => this._handleDisconnect();
    this._onNotify = (event) => {
      const status = decodeStatus(event.target.value);
      if (status) this.onStatus(status);
    };
  }

  /** Must be called from a user gesture (the browser shows a device chooser). */
  async connect() {
    this._wanted = true;
    this._setState("connecting");
    try {
      this._device = await navigator.bluetooth.requestDevice({
        filters: [{ services: [SERVICE_UUID] }],
      });
      this.deviceName = this._device.name || "";
      this._device.addEventListener("gattserverdisconnected", this._onDisconnected);
      await this._open();
    } catch (error) {
      this._wanted = false;
      this._setState("disconnected", String(error?.message ?? error));
      throw error;
    }
  }

  async _open() {
    const server = await this._device.gatt.connect();
    const service = await server.getPrimaryService(SERVICE_UUID);
    this._caution = await service.getCharacteristic(CAUTION_CHAR_UUID);
    // Prefer an acknowledged write: its duration is a real round trip to the helmet.
    this.writeMode = this._caution.properties.write ? "with-response" : "without-response";
    try {
      const status = await service.getCharacteristic(STATUS_CHAR_UUID);
      status.addEventListener("characteristicvaluechanged", this._onNotify);
      await status.startNotifications();
      const first = decodeStatus(await status.readValue());
      if (first) this.onStatus(first);
    } catch {
      // Status is optional for relaying; the mirror then falls back to the local model.
    }
    this._setState("connected");
  }

  _handleDisconnect() {
    this._caution = null;
    if (!this._wanted) {
      this._setState("disconnected");
      return;
    }
    this._setState("reconnecting");
    this._retry(500);
  }

  _retry(delayMs) {
    clearTimeout(this._retryTimer);
    this._retryTimer = setTimeout(async () => {
      if (!this._wanted || !this._device) return;
      try {
        await this._open();
      } catch (error) {
        this._setState("reconnecting", String(error?.message ?? error));
        this._retry(Math.min(delayMs * 2, 5000));
      }
    }, delayMs);
  }

  async write(bytes) {
    if (!this.connected || !this._caution) throw new Error("helmet not connected");
    if (this.writeMode === "with-response") {
      await this._caution.writeValueWithResponse(bytes);
    } else {
      await this._caution.writeValueWithoutResponse(bytes);
    }
  }

  disconnect() {
    this._wanted = false;
    clearTimeout(this._retryTimer);
    if (this._device) {
      this._device.removeEventListener("gattserverdisconnected", this._onDisconnected);
      if (this._device.gatt.connected) this._device.gatt.disconnect();
    }
    this._caution = null;
    this._setState("disconnected");
  }
}

/**
 * SIMULATED helmet. No radio is involved: the same 8 bytes the real transport
 * would write are fed to an in-page model of the HUD state machine.
 * Write times measured on this transport say nothing about Bluetooth.
 */
export class SimulatedTransport extends TransportBase {
  constructor({ now = () => performance.now() } = {}) {
    super();
    this.kind = "simulated";
    this.label = "SIMULATED HELMET";
    this.writeMode = "simulated";
    this.deviceName = "in-page model";
    this.model = new HudModel();
    this._now = now;
    this._timer = null;
    this._lastStatusKey = "";
  }

  async connect() {
    this.model.reset();
    this._setState("connected");
    this._timer = setInterval(() => this._notifyIfChanged(), 100);
    this._notifyIfChanged();
  }

  async write(bytes) {
    if (!this.connected) throw new Error("simulated helmet not connected");
    this.model.receive(Uint8Array.from(bytes), this._now());
    this._notifyIfChanged();
  }

  _notifyIfChanged() {
    const bytes = this.model.statusBytes(this._now());
    const key = bytes.join(",");
    if (key === this._lastStatusKey) return;
    this._lastStatusKey = key;
    this.onStatus(decodeStatus(bytes));
  }

  disconnect() {
    clearInterval(this._timer);
    this._timer = null;
    this._lastStatusKey = "";
    this.model.linkDropped();
    this._setState("disconnected");
  }
}
