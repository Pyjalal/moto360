# Shared contracts

These are initial integration contracts for issues #3, #4, #5, #6, #7, #8 and #9. They describe planned module messages; the scaffold does not yet generate detections or warnings. Changes require a PR identifying affected issues.

## Decisions

JSON object: `state` is one of `monitor`, `caution`, `conflict`, `unavailable`; `reasons` is a non-empty array of explanatory strings. `unavailable` is required when inputs are stale, visibility is inadequate, required tracks are lost, or the system is offline. An absence of conflicts must not be inferred from missing data.

## Warning event

Fields: `event_id` (UUID string), `sequence` (positive integer, monotonically increasing within the issuing event store), `created_at` and `expires_at` (UTC ISO 8601 timestamps), `junction_id` and `camera_id` (non-empty strings), `state` (`caution` or `conflict`), and `reasons` (non-empty string array). Expiry must be later than creation. Consumers must discard expired warnings, including on reconnect, and must not infer clearance from message absence. Both warning states display the same amber `AWAS MOTOSIKAL`; neither grants permission to turn. `unavailable` is displayed as `SYSTEM UNAVAILABLE`. Delivery, acknowledgement, clock synchronization and offline detection are future module work, not implemented by this scaffold.

## Track and observation

An observation contains `camera_id`, `observed_at` (UTC ISO 8601), `track_id` (identifier scoped to camera and tracking session), `class` (e.g. motorcycle or vehicle), `confidence` (0–1), and `bbox_px` (`[left, top, right, bottom]` pixel coordinates in the source frame). A track comprises its camera/session-scoped identifier and time-ordered observations. Calibrated positions, lane geometry, confidence semantics, and session identifiers must be agreed by the vision, calibration and prediction issues before use; pixel coordinates must not be treated as metres.

## Event store envelope

`POST /events` accepts `event_type` and a JSON-object `payload`. The store assigns `event_id`, `sequence`, and UTC `recorded_at`; `GET /events?after=0&limit=100` returns ascending records, exclusively after the supplied sequence. The envelope stores arbitrary event data and does not validate or implement warning delivery. It is a local development API without authentication; do not expose it to untrusted networks.
