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

## Scenario recording (#11, #12, #14)

`scenario_recording` stores a calibrated scene in `payload.scene`. The scene includes `title`, `synthetic` (true for the built-in physics examples), metre polygons `lanes`, `turning_zone` and `conflict_zone`, and up to 600 chronological `frames`. A frame has an `epoch` in seconds, `frame_fresh` and `tracks`. Each track has `track_id`, `cls`, `position_metres`, `velocity_metres_s`, `observed_at` in epoch seconds, and `confidence`. Camera recording provenance remains unverified. Events without calibrated track evidence cannot be reconstructed.

`POST /scenario-lab/evaluate` resolves one scenario ID or stored event ID. It uses the frame clock for the same transparent prediction engine used on live inputs. Lab warning timing is a modeled offset. Lab evaluation does not publish warnings, calculate delivery metrics or create acknowledgements.

## Intervention comparison (#12, #14)

`POST /intervention-lab/compare` accepts one scenario ID or stored event ID, an intervention, and the driver or site assumptions. The response contains synchronized original and alternative frames, the applied action and assumptions, conflict-zone overlap episodes, warning lead to the first overlap, and turning-vehicle delay at conflict-zone entry. Missing comparable events produce unavailable metrics. Layout changes require a feasible upstream hold point. A protected phase also requires an explicitly identified signalised design.

The alternative retains the original starting state and uses the observed path for modeled braking, holding and restart. This endpoint does not issue warnings or modify the source event. Exported simulations require engineer review and do not establish real-world safety.

## Camera playback and demonstration display (#40–#42)

`/vision/stream` is multipart MJPEG from the shared capture worker. `/vision/frame` returns the latest still. `/vision/status` distinguishes playback, conditions for inference, current frame sequence, source FPS, position, session and segment identity. For files, `media_s` is used for velocity fits; `observed_at` remains UTC ingestion time. Seek and loop discard active histories and reset the tracker. Paused and ended frames remain viewable without being fresh prediction input.

Camera warnings are evaluated by the capture worker once per frame, without a browser polling to trigger them. Operational API consumers receive operational warnings only. Recorded and synthetic demonstration outputs use separate scopes. `POST /warning/demo/pair` on the laptop issues a bearer token for a named browser display. The paired display reads `/warning/demo/state` and reports actual browser render on `/warning/demo/ack`. Duplicate event/device ACKs are idempotent. Preview panes do not ACK. A recorded warning must match the current fresh session and segment.

## Roadside display state (#3, #5, #6, #7, #14)

`GET /warning/display-state` is read-only. It returns `{state, warning}` with `unavailable` for stopped, stale or unavailable vision, `warning` for an active warning issued for the current camera during its current capture session, or `blank` when no such warning exists. The original `/warning/current` envelope remains available to existing API consumers. The browser display acknowledges a warning after it renders and records its own render timestamp. The tour reads the display state and matching acknowledgement records without issuing a warning.
