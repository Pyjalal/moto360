# MOTO360 Helmet Companion

A phone web page that relays road cautions from the MOTO360 backend to the helmet display over Bluetooth LE. It follows [`hardware/helmet-hud/firmware/PROTOCOL.md`](../hardware/helmet-hud/firmware/PROTOCOL.md).

Plain HTML, ES modules and CSS. No build step, no framework, no dependencies.

## Honest status

- **Never tested against real helmet hardware.** The Web Bluetooth code path (`ble.js`, `WebBluetoothTransport`) has not been run against any Bluetooth device at all. Treat it as unproven.
- What has been run: the Node tests below, and the page in a desktop browser with the **simulated** helmet.
- The simulated helmet is an in-page model written from PROTOCOL.md, not the firmware. It shows that the phone sends the bytes the document asks for. It does not show that a real helmet behaves the same way.
- This is a prototype. It is not certified for anything and makes no claim about preventing crashes.

## What it does

1. Polls `GET <backend>/warning/current` every 250 ms (800 ms timeout).
2. Maps the answer to a helmet state (PROTOCOL.md, "Phone side"):

   | Backend | Helmet message |
   |---|---|
   | non-expired warning, state `caution` or `conflict` | state 1 caution, `ttl_ms` = remaining lifetime, capped at 5000 |
   | `null`, or the warning has expired | state 0 monitor (blank display) |
   | unreachable, timed out, or no good answer for 1.5 s | state 2 unavailable |
   | a warning it cannot read (bad `expires_at`, unknown state) | state 2 unavailable |

3. Writes the 8-byte message immediately when the state changes, and otherwise every 750 ms as the heartbeat (the helmet needs one at least every second). `seq` increases with every message and wraps at 65535.
4. Mirrors what the helmet should show: blank, `AWAS` + arrow, or `-- X --`.

There is one amber caution. Caution and conflict look the same on the helmet. There is no green and no "all clear" state: a blank display only means no caution is being relayed.

The page never invents warnings. Everything shown comes from the backend you point it at.

## Serve it

```
cd companion
python -m http.server 8080
```

Open `http://localhost:8080/`. The backend address defaults to `http://<page-host>:8000` and can be changed on the page (it is remembered in local storage). The backend's CORS rule allows localhost and private-LAN origins.

**Web Bluetooth needs HTTPS or localhost.** Opening `http://192.168.x.x:8080/` on a phone will load the page, but the browser will refuse Bluetooth, and the page says so. Ways round that for a phone:

- Chrome port forwarding over USB (`chrome://inspect` on the computer, forward ports 8080 and 8000). The phone then uses `http://localhost:8080/` and `http://localhost:8000`, which counts as secure.
- Serving the page over HTTPS. The backend must then be HTTPS too, because an HTTPS page may not fetch from a plain-HTTP LAN address.

## Browser support

- **Works in principle:** Chrome on Android, Chrome or Edge on desktop (Windows, macOS, Linux, ChromeOS).
- **Does not work:** iOS and iPadOS. Safari has no Web Bluetooth, and Chrome on iOS uses the same engine. Firefox has none either.
- On an unsupported browser the page shows a notice and disables **Connect helmet**. The simulated helmet still runs.

## Simulated helmet

**Use simulated helmet** feeds the same bytes to an in-page model of the HUD state machine (`hud-model.js`: CRC and field checks, duplicate `seq`, 2 s heartbeat timeout, `ttl_ms` expiry). A **SIMULATED HELMET** banner stays on screen for as long as it is active. No radio is used, and the "write" time shown is a function call, not a Bluetooth measurement.

## Tests

```
node --test companion/test          # from the repo root
node --test "test/*.test.mjs"       # from companion/ (same as npm test)
```

Needs Node 20 or newer; nothing to install. Covered: CRC check value `0xF4`, the PROTOCOL.md example message, little-endian fields, field validation, status decoding, every mapping case, the HUD model (heartbeat timeout, ttl expiry, duplicates, dropped messages), and the relay loop with a fake backend and transport.

Not covered by any test: `ble.js` against a browser or a device, and the page UI.

## Timings

- **Backend fetch**: the whole HTTP request for the last successful poll, measured on the phone.
- **BLE write**: the time for the browser's write call to resolve. The app uses write-with-response when the characteristic allows it, so this is roughly one acknowledged round trip. It does not include the helmet drawing the display or sounding the tone.

These are per-message numbers on one device. On a shared hotspot they say nothing about cellular performance.

## Limits

- **Side is always "ahead" (3).** The backend warning has no side field, so the app cannot tell left from right. The arrow on the helmet does not show where the hazard is.
- **Clock skew.** `ttl_ms` is `expires_at` (backend clock) minus the phone's clock. If the two clocks disagree, a caution runs short or long by that amount, up to the 5000 ms cap. An expired warning is never sent as a caution, but "expired" is judged by the phone clock.
- **Polling, not push.** A new warning reaches the helmet up to 250 ms plus fetch and write time after the backend has it. `/ws` is not used.
- **Screen must stay on.** Browsers slow down or stop timers in background tabs and when the screen locks. The page asks for a screen wake lock while a helmet is connected. If the relay stops anyway, the helmet shows unavailable after 2 s by itself.
- **Reconnect.** After a dropped link the app retries the same device with a growing delay (0.5 s to 5 s). Untested on hardware.
- **Mirror is a prediction.** With a real helmet, the on-screen display is the HUD model fed with the messages the link accepted. The "Helmet status" line shows what the helmet itself last reported, if it sends status.
- **Idle `ttl_ms`.** PROTOCOL.md gives `ttl_ms` a meaning only for caution. Monitor and unavailable messages carry 2000.
- **Duplicate `seq`.** The model treats a duplicate as fully ignored (it does not count as a heartbeat). The firmware may differ.
- **Low battery** is not modelled.
- No authentication, same as the backend.

## Files

| File | Purpose |
|---|---|
| `protocol.js` | UUIDs, `crc8`, `encodeCaution`, `decodeCaution`, `decodeStatus`, `mapWarning` |
| `hud-model.js` | Model of the HUD state machine (used by the simulated helmet and the mirror) |
| `relay.js` | Poll, map, send, timings |
| `ble.js` | Web Bluetooth transport and the simulated transport |
| `index.html`, `app.js`, `style.css` | The page |
| `test/` | Node tests |
