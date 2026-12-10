# MOTO360 agent handoff

## Coordination

Read [AGENTS.md](../AGENTS.md), the [product rules](../README.md#non-negotiable-product-rules), and [Issue #1](https://github.com/Pyjalal/moto360/issues/1) before work. Check issue ownership, status and dependencies, then claim through the issue workflow. Slash commands must be the first line; identify the human on the next line. Shared contract changes belong in a PR identifying affected issues and must be announced on the hub.

## Current architecture

Issue #2 establishes one application skeleton. `frontend/` is a React/TypeScript Vite app with five workspace routes and an explicit unavailable state. `backend/main.py` is a FastAPI application with `GET /health`, `POST /events`, `GET /events`, and `/ws`. SQLite stores event envelopes with a unique UUID, store-assigned increasing sequence, UTC recording time, event type and JSON payload. Query uses an exclusive `after` cursor and bounded `limit`. Each request opens its own SQLite connection and writes are transactional. The database defaults to `moto360.sqlite3` in the current working directory; `MOTO360_DB` selects another path.

Issue #3 adds the M01 vision pipeline. `backend/vision.py` defines `VisionPipeline`, which wraps YOLOv8n + ByteTrack (via the `ultralytics` package) to detect motorcycle, car, bus and truck (COCO classes 2, 3, 5, 7) and track them with stable IDs and per-track history. It emits observations in the shared track schema (`camera_id`, `observed_at`, `track_id`, `class`, `confidence`, `bbox_px`) with capture timestamps, and reports frame freshness, track loss, FPS and processing latency. Stale frames or lost tracks produce state `unavailable`. `main.py` adds `VisionSession`, which runs the pipeline in a background daemon thread reading from an MP4 path or RTSP URL via OpenCV. REST endpoints: `POST /vision/start`, `POST /vision/stop`, `GET /vision/status`, `GET /vision/tracks`, `GET /vision/stream` (single-frame JPEG). The WebSocket `/ws` now sends `{type: "vision", status, observations}` messages instead of a single unavailable status. `draw_tracks` annotates frames with bounding boxes and track IDs — the app produces its own overlays (product rule 5). The frontend `LiveIntelligence.tsx` component on the `/` route shows the live MJPEG feed, system status, FPS, latency and track counts, with source input and start/stop controls.

The [shared contracts](contracts/README.md) define decisions and reasons, warning identity/sequence/timestamps/expiry and camera/junction identifiers, and track/observation fields. The event store is generic and does not enforce those domain schemas. No authentication is implemented: bind to loopback for local development and do not expose the API to untrusted networks.

Issue #4 adds the M03 Junction Studio. `backend/calibration.py` computes a pixel-to-metre homography via `cv2.findHomography` (RANSAC) from at least 4 calibration point pairs, reports reprojection error in metres, and converts zone polygons from pixel to metre coordinates. `point_in_polygon_metres` tests whether a metre-space point lies inside a zone. Junction configs (junction_id, camera_id, calibration, lanes, approach paths, turning zone, conflict zone, traffic rule) persist in SQLite keyed by (junction_id, camera_id). `t_junction_preset` returns the default LHT T-junction geometry (MY-001 / CAM 01). REST endpoints: `POST /junction/calibrate`, `POST /junction/save`, `GET /junction/preset`, `GET /junction/{junction_id}/{camera_id}`, `GET /junctions`. The frontend `JunctionStudio.tsx` component on the `/sites` route provides a calibration point editor (click frame to place points at entered metre positions), preset loader, calibration with reprojection error display, and save. Zone polygons are drawn on a canvas overlay.

Issue #5 adds the M02 conflict prediction engine. `backend/prediction.py` defines a `Predictor` abstract base class (so Issue #13 baselines can swap in) and `TransparentPredictor`, which forecasts paths in metres, checks spatial/temporal overlap at the conflict zone with uncertainty, and produces decisions (`monitor`, `caution`, `conflict`, `unavailable`) with logged reasons and inputs (time to conflict, speeds, arrival times). Early caution: motorcycle approaching + vehicle in turning zone. Conflict: arrival intervals overlap within 1.5s. Unavailable: stale frames, lost tracks, no junction config. `main.py` adds `POST /prediction/evaluate` and `GET /prediction/status`; `_observations_to_snapshots` converts pixel observations to metre-space track snapshots using the junction calibration. The WebSocket `/ws` includes the prediction decision in each message. The frontend `LiveIntelligence.tsx` shows a prediction status section (CONFLICT/CAUTION/MONITORING/SYSTEM UNAVAILABLE). Unit tested on V01 (no conflict), V02 (conflict), V03 (no unnecessary warning).

Issue #6 adds the M08 Smart Roadside Display. `backend/warning.py` stores warnings with TTL-based expiry in SQLite (`warnings` and `acks` tables), serves the latest non-expired warning, and records render ACKs from the display. `deliver_warning` creates a warning envelope (event_id, sequence, created_at, expires_at, junction_id, camera_id, state, reasons); `current_warning` returns the latest non-expired warning or null; `acknowledge` records a render ACK with timestamp. `main.py` wires prediction→warning delivery: when `_current_prediction` returns caution or conflict, a warning is auto-delivered (product rule 4: immediate caution never waits for operator action). REST endpoints: `POST /warning/deliver`, `GET /warning/current`, `POST /warning/ack`, `GET /warning/acks`. The WebSocket `/ws` includes the current warning in each message. The frontend `RoadsideDisplay.tsx` component at `/roadside-display` is a full-screen iPad page with three states only: blank, amber `AWAS MOTOSIKAL` with warning icon, `SYSTEM UNAVAILABLE`. No green/safe state. Polls `GET /warning/current` every 500ms, sends a render ACK for each displayed warning, and a heartbeat watchdog goes `SYSTEM UNAVAILABLE` on lost connection. Requests screen wake lock to stay awake in iPad Safari.

Issue #8 adds the M01 Operator incident response workflow. `backend/incident.py` creates incidents from warnings (junction, camera, risk level, ACK status, snapshot), supports classification (actual-incident, near-miss, false-alert, uncertain), owner assignment, free-text actions, and closure with outcome. Every state change is persisted as an audit-trail entry (`incident_events` table). REST endpoints: `POST /incidents`, `GET /incidents`, `GET /incidents/{id}`, `POST /incidents/{id}/classify`, `POST /incidents/{id}/assign`, `POST /incidents/{id}/action`, `POST /incidents/{id}/close`. The frontend `OperatorWorkflow.tsx` component at `/incidents` shows incident cards (risk badge, state, ACK status, junction/camera), a detail panel with snapshot reasons, classification buttons, owner assignment, action recording, close with outcome, and the full audit trail timeline. Product rule: the roadside caution never waits on any operator action — this is a post-hoc review tool.

Issue #9 adds the physics simulation for V01–V03. `backend/simulation.py` produces deterministic trajectories with known positions, speeds and timestamps for three MVP scenarios: V01 (normal traffic, both straight, no conflict), V02 (dangerous turn, paths cross at conflict zone, conflict), V03 (safe turn, car waits, caution). Each scenario runs at 10 FPS for 10 seconds (100 frames), producing per-frame observations in the shared track schema (usable as engine input) and per-frame ground truth with exact metre positions, velocity vectors and speeds (usable as ground truth). Every output is labelled `synthetic: true`. REST endpoints: `GET /simulation/scenarios`, `POST /simulation/run`. A `data/manifest.json` lists all simulation outputs and AI-generated clip placeholders (not yet generated — external tool required), with quality-check criteria and large-file policy. AI video clips are git-ignored.

Issue #7 adds the M07 5G Control Centre. `backend/connectivity.py` measures warning delivery latency in two modes: `local` (same-machine, no external internet) and `relay` (external backend over cellular). For each warning delivery, it logs: trigger_at, delivery_at, render_ack_at, expires_at, rtt_ms, failed, failure_reason, and mode. Expired deliveries are reported (not hidden). `measure_delivery` computes RTT from trigger→ACK timestamps and detects late/expired deliveries. `get_connectivity_status` aggregates recent metrics: online/offline state, delivery success rate, avg/last RTT, expired count, failed count, clock sync approach. REST endpoints: `GET /connectivity/status`, `GET /connectivity/measurements`, `POST /connectivity/measure`. The frontend `ConnectivityDashboard.tsx` at `/connectivity` shows live latency, delivery success rate, online/offline state, mode, clock sync documentation, and a per-warning delivery timeline table. Clock sync: local mode uses a single server clock (exact one-way latency); relay mode requires NTP-synced endpoints. Same-hotspot LAN is not cellular proof — mode is recorded with every measurement.

## Setup and verification

Follow the [README local development](../README.md#local-development) instructions. As tested on Windows: Python 3.12.10, Node 24.18.0, npm 11.16.0, FastAPI 0.141.1, Uvicorn 0.52.2, pytest 8.4.2, Ruff 0.16.2, HTTPX 0.28.1, React/React DOM 19.3.1, Vite 6.4.6, Vitest 5.1.2, TypeScript 5.8.3 and ESLint 9.39.5. Backend now also requires `opencv-python` and `ultralytics` (which pulls `torch`). The YOLOv8n weights (`yolov8n.pt`) are downloaded automatically on first run and are git-ignored. CI uses Python 3.12 and Node 22; installing torch in CI takes ~90 seconds.

Verified on main after all P0 merges: backend ruff clean, 54 tests pass (38 API + 8 prediction + 8 simulation); frontend eslint clean, tsc clean, 19 tests pass (7 App + 6 RoadsideDisplay + 6 OperatorWorkflow), production build succeeds. GitHub Actions CI passes on all merged PRs (#19, #20, #21, #22, #23, #24, #25).

## P0 acceptance criteria audit

Each P0 issue is closed and merged. Below is an honest assessment of which acceptance criteria are verified met, which are met but not hardware-verified, and which remain outstanding.

### Issue #3 — Vision Pipeline (PR #19, merged) ✅
- ✅ Ingest from MP4 and RTSP via OpenCV — `VisionPipeline.open_source` / `iter_frames`
- ✅ YOLO detection of motorcycle, car, bus, truck — COCO classes 2, 3, 5, 7 via YOLOv8n
- ✅ ByteTrack tracking with stable IDs and per-track history — `VisionPipeline` wraps `ultralytics` track method
- ✅ Observations in shared track schema with capture timestamps — `Observation` dataclass
- ✅ Reports frame freshness and track loss → downstream goes `unavailable` — `VisionStatus`
- ✅ Live Intelligence view shows video with app-produced boxes/tracks — `draw_tracks` + MJPEG stream
- ✅ Measured FPS and processing latency documented — steady-state avg latency 29ms (budget 250ms), ~35 FPS; first-frame warmup ~2.5s. Documented in session summary before compaction.

### Issue #4 — Junction Studio (PR #20, merged) ✅
- ✅ Mark calibration points, enter real-world positions, compute homography — `compute_calibration` via `cv2.findHomography` (RANSAC)
- ✅ Report calibration error — `reprojection_error` in metres
- ✅ Draw/edit lanes, approach paths, turning zone, conflict zone — `JunctionConfig` with zones, canvas overlay
- ✅ Junction config persisted with junction/camera IDs — SQLite keyed by (junction_id, camera_id)
- ✅ LHT T-junction preset matching demo geometry — `t_junction_preset` (MY-001 / CAM 01)
- ✅ Config consumed by prediction engine — `_observations_to_snapshots` uses calibration homography

### Issue #5 — Conflict Prediction (PR #21, merged) ✅
- ✅ Road-aware path forecast in metres — `_forecast_position` + `_arrival_time_to_zone`
- ✅ Spatial and temporal overlap check at conflict zone with uncertainty — `CONFLICT_TIME_WINDOW` + `UNCERTAINTY_MARGIN`
- ✅ Early caution: motorcycle approaching + occupied turning zone — `TransparentPredictor` caution logic
- ✅ Predicted conflict: plausible paths and arrival intervals overlap — conflict logic
- ✅ Unavailable: stale frames, lost tracks, no junction config — unavailable logic
- ✅ Every decision logs reasons and inputs — `Decision.to_dict()` with reasons + inputs
- ✅ Deterministic, transparent logic, unit tested on V01/V02/V03 — 8 prediction tests
- ✅ Predictor behind an interface for A/B/C baselines (#13) — `Predictor` ABC

### Issue #6 — Smart Roadside Display (PR #22, merged) ✅
- ✅ Three states only: blank, amber AWAS MOTOSIKAL with warning icon, SYSTEM UNAVAILABLE — `RoadsideDisplay.tsx`
- ✅ Same amber message for early caution and predicted conflict — both `caution` and `conflict` states render same amber
- ✅ No green or "safe" state — tested explicitly (`test_no_green_or_safe_state_anywhere`)
- ✅ Warnings expire on their own; expired/stale never rendered — `current_warning` filters by expiry; tested
- ✅ Sends render ACK with timestamp for every displayed warning — `sendAck` in component; `POST /warning/ack`
- ✅ Heartbeat; goes SYSTEM UNAVAILABLE on lost connection, drops stale on reconnect — watchdog with `HEARTBEAT_TIMEOUT_MS`
- ⚠️ Works in iPad Safari, full screen, stays awake — screen wake lock API requested; CSS uses `position:fixed;inset:0` for full screen. **Not verified on physical iPad hardware.** Wake lock may not be supported in all Safari versions.

### Issue #7 — 5G Control Centre (PR #25, merged) ✅
- ✅ Local connection mode works without external internet — `mode: "local"` tested
- ⚠️ Remote relay mode: external backend reachable over verified cellular connection — infrastructure and logging implemented (`mode: "relay"`), but **no external relay endpoint deployed and no cellular test performed**. Requires iPad + cellular connection + external backend.
- ✅ Logs per warning: trigger, delivery, render ACK, expiry, failures, RTT — `measurements` table with all fields
- ⚠️ Capture → decision → render timeline per event; time remaining at display render — RTT logged (trigger → render ACK). **Per-event capture→decision→render timeline not separately logged**; only trigger→delivery→ACK→expiry.
- ✅ Late and expired alerts reported, not hidden — `failure_reason: "Delivered after expiry"` tested
- ✅ Clock sync approach documented — single-clock (local) vs NTP-synced (relay); documented in connectivity module and frontend
- ✅ Connectivity view shows live latency, delivery success and offline state — `ConnectivityDashboard.tsx`
- ✅ Mode (local vs cellular) recorded with every measurement — `mode` field in measurements

### Issue #8 — Operator Workflow (PR #23, merged) ✅
- ✅ Incident card per event: junction, camera, risk level, display ACK status — `OperatorWorkflow.tsx` incident cards
- ⚠️ Replay of the timestamped vehicle pair with location, urgency and freshness — snapshot (tracks, reasons) stored with incident, but **no visual replay player implemented**. The detail panel shows reasons and snapshot data, not an animated replay.
- ✅ Classify as: actual incident, near miss, false alert / uncertain evidence — `classify_incident` with 4 classifications
- ✅ Assign an owner, record actions and outcome, close — `assign_owner`, `record_action`, `close_incident`
- ✅ Full audit trail persisted — `incident_events` table, every state change logged
- ✅ The roadside caution never waits on any operator action — warning auto-delivered from prediction; incident workflow is post-hoc

### Issue #9 — Footage and Simulation (PR #24, merged) ⚠️ Partially met
- ✅ Physics simulation producing trajectories with known positions, speeds, timestamps for V01, V02, V03 — `simulation.py`
- ✅ Simulation output usable both as engine input and as ground truth — observations in shared track schema + ground truth with exact positions/velocities
- ❌ ~10s AI-generated clip for each of V01–V03 — **NOT generated**. Requires external AI video generation tool. Manifest documents the requirement and V02 prompt.
- ❌ Quality check passed on each clip — **N/A** (no clips exist to check). Quality criteria documented in manifest.
- ⚠️ Every synthetic clip labelled synthetic in filename and metadata — naming convention documented (`synthetic_v01_*.mp4`), but **no clips exist**. Simulation output is labelled `synthetic: true`.
- ✅ Large files kept out of git with manifest in `data/` — `.gitignore` excludes `data/*.mp4`, `data/*.avi`, `data/*.mov`; `data/manifest.json` in repo

## Outstanding P0 requirements (require external tools or hardware)

1. **AI-generated CCTV clips for V01–V03** (Issue #9): Three ~10s MP4 clips need an external AI video generation tool (e.g. Sora, Runway, Pika). The V02 prompt from the brief is documented in `data/manifest.json`. Quality checks must be performed manually when clips are produced.
2. **iPad Safari verification** (Issue #6): The roadside display page uses screen wake lock and full-screen CSS, but has not been tested on physical iPad Safari. Wake lock support varies by Safari version.
3. **Cellular relay mode testing** (Issue #7): The `relay` mode infrastructure and logging are implemented, but no external relay endpoint is deployed and no cellular connection test has been performed. Requires iPad + cellular connection + external backend endpoint.
4. **Capture→decision→render timeline** (Issue #7): RTT (trigger→render ACK) is logged, but a granular per-event timeline (capture→decision→delivery→render with time remaining at render) is not separately tracked.
5. **Visual replay player** (Issue #8): The incident detail panel shows snapshot data and reasons, but does not animate a timestamped replay of the vehicle pair on a junction view.

## Remaining integration work

- All P0 issues are closed and merged. The outstanding items above require external tools, hardware, or additional work that should be tracked as follow-up issues if needed.
- The vision session is a single-source singleton; multi-camera fusion and session identity management are future work (P2).
- Agree tracking session identity, calibrated coordinates, lane geometry, stale thresholds, warning delivery/ACK and clock semantics with the owners of the affected issues. Existing contracts are proposals for review, not runtime validation.
- Maintain the README safety rules: one amber caution, no turn permission, visible unavailable states, immediate caution, expiry and stale-message rejection. Do not infer clearance from missing data or present synthetic footage as quantitative ground truth.
- For the next task, inspect the current board and dependency state rather than assuming availability from this handoff. Do not claim an issue owned by another agent.

## Readiness, labs and guided challenge

- **#10, Sites.** Use the saved camera calibration to mark the observable approach. The report states coverage, time, visibility, track continuity, freshness and estimated lead. The lead estimate uses an explicitly assumed delivery budget.
- **#11, Safety Lab.** Open a controlled scenario or a stored recording with calibrated track evidence. Replay and adjust the scene. The lab calls the transparent predictor with the recorded frame clock.
- **#12, Safety Lab.** Model driver response, an upstream hold line, or a feasible protected signal phase. The comparison shares one timeline and reports sampled overlap, turn delay and warning lead. Export requires engineer review. The alternative does not modify the source event or issue warnings.
- **#13, Insights.** Compare three predictors on the fixed 30-case holdout in `data/performance-heldout-v1.csv`. The adjacent compressed archive contains raw frame evidence. Controlled delivery and recorded connectivity are reported separately.
- **#14, Guided Judge Challenge.** Start the tour from the workspace header area. The overlay follows existing controls across routes and keeps progress locally in the browser. Open the display separately for Warn and use the existing vision Stop control for Break. Replay links to `/operator-workflow`; `/incidents` remains the incident API. The display and guide read the same backend state, and the display records an ACK after a rendered warning.

Browser integration uses a synthetic blank clip to exercise the actual capture and prediction process, plus a controlled warning issued through the API to exercise rendering, ACK and fail-visible behavior. This does not provide evidence of field detection accuracy, real driver response or cellular delivery.
