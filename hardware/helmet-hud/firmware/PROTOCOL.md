# Helmet HUD Bluetooth LE protocol (v1)

Local to the helmet hardware. Not a shared MOTO360 contract. The firmware and the phone companion app must both follow this file exactly.

## GATT

| Item | Value |
|---|---|
| Advertised name | `MOTO360-HUD` |
| Service UUID | `6d360001-4d4f-544f-3336-300000000001` |
| Caution characteristic (write, write-without-response) | `6d360002-4d4f-544f-3336-300000000001` |
| Status characteristic (read, notify) | `6d360003-4d4f-544f-3336-300000000001` |

The phone is the GATT client. It writes an 8-byte caution message to the caution characteristic.

## Caution message: 8 bytes

| Byte | Field | Meaning |
|---|---|---|
| 0 | `state` | 0 monitor, 1 caution, 2 unavailable. Any other value is invalid. |
| 1 | `side` | 0 none, 1 left, 2 right, 3 ahead |
| 2-3 | `ttl_ms` | uint16 little-endian. How long the state is valid from receipt. 0 is invalid for state 1. |
| 4-5 | `seq` | uint16 little-endian, increments per message, wraps |
| 6 | `flags` | bit 0: mute tone. Other bits must be 0 and are ignored. |
| 7 | `crc8` | CRC-8 over bytes 0-6: polynomial 0x07, init 0x00, no reflection, no final XOR |

CRC check value: CRC-8 of ASCII `123456789` is `0xF4`.

Example: caution, right, 3000 ms, seq 1, flags 0 -> `01 02 B8 0B 01 00 00` + CRC.

## Status message: 4 bytes (HUD to phone)

| Byte | Field |
|---|---|
| 0 | current displayed state (0, 1, 2) |
| 1 | battery percent 0-100, 255 unknown |
| 2-3 | last accepted `seq`, little-endian |

## HUD behaviour (fail visible)

- A message with a bad length, bad CRC or invalid field is dropped and never displayed.
- **Heartbeat:** the phone sends a message (state 0 when idle) at least once a second. If no valid message arrives for 2000 ms, or the link drops, the HUD shows **unavailable** by itself.
- **Expiry:** a caution ends when `ttl_ms` runs out, with no further message. The HUD then returns to monitor if the heartbeat is alive, otherwise unavailable.
- A message whose `seq` equals the last accepted `seq` is ignored (duplicate). Older-or-newer is not judged: any different `seq` is accepted.
- Before the first valid message after power-on, the HUD shows unavailable.
- Low battery (below 3.4 V) shows unavailable.

## What the rider gets

| State | Cube display | Amber bar | Speaker |
|---|---|---|---|
| monitor | blank | off | silent |
| caution | `AWAS` + arrow for `side`, centred | pulsing | two short 2 kHz beeps on entry (unless muted) |
| unavailable | `-- X --` | one LED level, slow dim blink | one low 400 Hz tone on entry |

There is no green and no "safe" state. Never display anything that could read as permission to go.

## Phone side

The phone receives warnings from the MOTO360 backend (`GET /warning/current` or `/ws`), and maps a non-expired warning of state `caution` or `conflict` to HUD state 1 with `ttl_ms` = remaining lifetime capped at 5000. Backend unreachable or stale -> state 2. Nothing current -> state 0.
