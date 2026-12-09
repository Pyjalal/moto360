import { SimulatedTransport, WebBluetoothTransport, bluetoothSupport } from "./ble.js";
import { HudModel } from "./hud-model.js";
import { Relay, defaultBaseUrl } from "./relay.js";
import { SIDE_NAMES, STATE_CAUTION, STATE_MONITOR, STATE_NAMES, toHex } from "./protocol.js";

const $ = (id) => document.getElementById(id);
const STORAGE_KEY = "moto360.companion.baseUrl";
const ARROWS = ["", "←", "→", "↑"]; // none, left, right, ahead

let transport = null;
let lastStatus = null;
let lastStatusAt = null;
let helmetDetail = "";
let wakeLock = null;

// Model of the real helmet, fed with every message the helmet link accepted.
const predicted = new HudModel();

// The relay writes through this tap so the mirror sees exactly the bytes sent.
const tap = {
  get connected() {
    return Boolean(transport && transport.connected);
  },
  async write(bytes) {
    await transport.write(bytes);
    if (transport.kind === "bluetooth") predicted.receive(bytes, performance.now());
  },
};

function savedBaseUrl() {
  try {
    return localStorage.getItem(STORAGE_KEY) || defaultBaseUrl();
  } catch {
    return defaultBaseUrl();
  }
}

const relay = new Relay({ baseUrl: savedBaseUrl(), transport: tap, onUpdate: render });

const support = bluetoothSupport();
if (!support.supported) {
  $("unsupported").hidden = false;
  $("unsupported-reason").textContent = support.reason;
  $("btn-connect").disabled = true;
}

function ms(value) {
  return value === null || value === undefined ? "-" : `${value.toFixed(value < 10 ? 1 : 0)} ms`;
}

function setChip(el, tone, text) {
  el.className = `chip chip-${tone}`;
  el.textContent = text;
}

function showError(message) {
  $("action-error").hidden = !message;
  $("action-error").textContent = message || "";
}

function renderHud() {
  const hud = $("hud");
  const now = performance.now();
  let shown;
  let caption;
  if (!transport || !transport.connected) {
    shown = { state: 2, side: 0 };
    caption =
      transport && transport.state === "reconnecting"
        ? "Helmet link lost, reconnecting. With no link the helmet shows unavailable by itself."
        : "Helmet not connected. With no link the helmet shows unavailable by itself.";
  } else if (transport.kind === "simulated") {
    shown = transport.model.display(now);
    caption = "SIMULATED: in-page model of the helmet, fed the same bytes.";
  } else {
    shown = predicted.display(now);
    caption = "Predicted from the messages the helmet link accepted (not a camera on the real display).";
  }
  hud.className = `hud hud-${STATE_NAMES[shown.state]}`;
  if (shown.state === STATE_CAUTION) {
    $("hud-text").textContent = "AWAS";
    $("hud-arrow").textContent = ARROWS[shown.side];
    hud.setAttribute("aria-label", `Caution: AWAS, ${SIDE_NAMES[shown.side]}`);
  } else if (shown.state === STATE_MONITOR) {
    $("hud-text").textContent = "";
    $("hud-arrow").textContent = "";
    hud.setAttribute("aria-label", "Display blank (monitoring)");
  } else {
    $("hud-text").textContent = "-- X --";
    $("hud-arrow").textContent = "";
    hud.setAttribute("aria-label", "System unavailable");
  }
  $("hud-caption").textContent = caption;
}

function render() {
  const s = relay.stats;

  // Backend link
  if (relay.backendOk) {
    const w = relay.warning;
    setChip($("backend-chip"), "monitor", "CONNECTED");
    $("backend-detail").textContent = w
      ? `warning #${w.sequence} (${w.state}) at ${w.junction_id}`
      : "no current warning";
  } else {
    setChip($("backend-chip"), "unavailable", "SYSTEM UNAVAILABLE");
    $("backend-detail").textContent = s.backendError ? `${relay.baseUrl}: ${s.backendError}` : relay.baseUrl;
  }

  // Helmet link
  const sim = Boolean(transport && transport.kind === "simulated");
  $("sim-banner").hidden = !sim;
  const state = transport ? transport.state : "disconnected";
  if (state === "connected") {
    setChip($("helmet-chip"), sim ? "sim" : "monitor", sim ? "SIMULATED" : "CONNECTED");
    $("helmet-detail").textContent = sim
      ? "in-page model, no radio"
      : `${transport.deviceName || "unnamed device"}, write ${transport.writeMode}`;
  } else if (state === "connecting" || state === "reconnecting") {
    setChip($("helmet-chip"), "unavailable", state.toUpperCase());
    $("helmet-detail").textContent = helmetDetail;
  } else {
    setChip($("helmet-chip"), "unavailable", "NOT CONNECTED");
    $("helmet-detail").textContent = helmetDetail;
  }
  const active = Boolean(transport);
  $("btn-connect").hidden = active;
  $("btn-simulate").hidden = active;
  $("btn-disconnect").hidden = !active;

  // Last message
  if (s.lastBytes) {
    const m = s.lastMessage;
    $("hex").textContent = toHex(s.lastBytes);
    $("m-state").textContent = `${m.state} ${STATE_NAMES[m.state]}`;
    $("m-side").textContent = `${m.side} ${SIDE_NAMES[m.side]}`;
    $("m-ttl").textContent = `${m.ttlMs} ms`;
    $("m-seq").textContent = String(m.seq);
    $("m-reason").textContent = m.reason;
  }
  $("m-count").textContent = String(s.sent);

  // Timings
  $("t-fetch").textContent = ms(s.fetchMs);
  $("t-write").textContent = ms(s.bleWriteMs);
  $("t-write-label").textContent = sim ? "Simulated write" : "BLE write";
  $("t-pollfail").textContent = `${s.pollFailures} of ${s.polls}`;
  $("t-writefail").textContent = s.writeError ? `${s.writeFailures} (${s.writeError})` : String(s.writeFailures);
  $("t-note").textContent = sim
    ? "Simulated write time is an in-page function call. It is not a Bluetooth measurement."
    : "Backend fetch is the full HTTP request. BLE write is the time for the browser's write call to resolve; it does not include the helmet drawing the display.";

  // Helmet status
  if (lastStatus && transport) {
    const age = ((performance.now() - lastStatusAt) / 1000).toFixed(0);
    const battery = lastStatus.battery === null ? "battery unknown" : `battery ${lastStatus.battery}%`;
    $("status-line").textContent =
      `${sim ? "SIMULATED. " : ""}Shows ${STATE_NAMES[lastStatus.state]}, ${battery}, last accepted seq ${lastStatus.lastSeq} (${age} s ago).`;
  } else {
    $("status-line").textContent = "No status received.";
  }

  renderHud();
}

async function holdWakeLock() {
  try {
    if ("wakeLock" in navigator && !wakeLock) {
      wakeLock = await navigator.wakeLock.request("screen");
      wakeLock.addEventListener("release", () => {
        wakeLock = null;
      });
    }
  } catch {
    // Not fatal: the relay still runs while the page is visible.
  }
}

async function attach(next) {
  showError("");
  lastStatus = null;
  helmetDetail = "";
  predicted.reset();
  transport = next;
  transport.onState = (state, detail) => {
    helmetDetail = detail || "";
    if (state !== "connected") predicted.linkDropped();
    render();
  };
  transport.onStatus = (status) => {
    lastStatus = status;
    lastStatusAt = performance.now();
    render();
  };
  render();
  try {
    await transport.connect();
    holdWakeLock();
  } catch (error) {
    transport = null;
    // Closing the device chooser is not an error worth shouting about.
    showError(error && error.name === "NotFoundError" ? "No helmet selected." : `Could not connect: ${error?.message ?? error}`);
  }
  render();
}

$("btn-connect").addEventListener("click", () => attach(new WebBluetoothTransport()));
$("btn-simulate").addEventListener("click", () => attach(new SimulatedTransport()));
$("btn-disconnect").addEventListener("click", () => {
  if (transport) transport.disconnect();
  transport = null;
  lastStatus = null;
  if (wakeLock) wakeLock.release();
  render();
});

$("base-url").value = relay.baseUrl;
$("base-url").addEventListener("change", (event) => {
  const value = event.target.value.trim() || defaultBaseUrl();
  relay.setBaseUrl(value);
  event.target.value = relay.baseUrl;
  try {
    localStorage.setItem(STORAGE_KEY, relay.baseUrl);
  } catch {
    // storage may be blocked; the address still applies for this session
  }
  render();
});

$("mute").addEventListener("change", (event) => {
  relay.muteTone = event.target.checked;
});

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && transport && transport.connected) holdWakeLock();
});

relay.start();
setInterval(render, 200); // keeps ttl expiry and heartbeat timeout visible between messages
render();
