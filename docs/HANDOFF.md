# MOTO360 agent handoff

## Coordination

Read [AGENTS.md](../AGENTS.md), the [product rules](../README.md#non-negotiable-product-rules), and [Issue #1](https://github.com/Pyjalal/moto360/issues/1) before work. Check issue ownership, status and dependencies, then claim through the issue workflow. Slash commands must be the first line; identify the human on the next line. Shared contract changes belong in a PR identifying affected issues and must be announced on the hub.

## Current architecture

Issue #2 establishes one application skeleton. `frontend/` is a React/TypeScript Vite app with five workspace routes and an explicit unavailable state. `backend/main.py` is a FastAPI application with `GET /health`, `POST /events`, `GET /events`, and `/ws`. SQLite stores event envelopes with a unique UUID, store-assigned increasing sequence, UTC recording time, event type and JSON payload. Query uses an exclusive `after` cursor and bounded `limit`. Each request opens its own SQLite connection and writes are transactional. The database defaults to `moto360.sqlite3` in the current working directory; `MOTO360_DB` selects another path.

Issue #3 adds the M01 vision pipeline. `backend/vision.py` defines `VisionPipeline`, which wraps YOLOv8n + ByteTrack (via the `ultralytics` package) to detect motorcycle, car, bus and truck (COCO classes 2, 3, 5, 7) and track them with stable IDs and per-track history. It emits observations in the shared track schema (`camera_id`, `observed_at`, `track_id`, `class`, `confidence`, `bbox_px`) with capture timestamps, and reports frame freshness, track loss, FPS and processing latency. Stale frames or lost tracks produce state `unavailable`. `main.py` adds `VisionSession`, which runs the pipeline in a background daemon thread reading from an MP4 path or RTSP URL via OpenCV. REST endpoints: `POST /vision/start`, `POST /vision/stop`, `GET /vision/status`, `GET /vision/tracks`, `GET /vision/stream` (single-frame JPEG). The WebSocket `/ws` now sends `{type: "vision", status, observations}` messages instead of a single unavailable status. `draw_tracks` annotates frames with bounding boxes and track IDs — the app produces its own overlays (product rule 5). The frontend `LiveIntelligence.tsx` component on the `/` route shows the live MJPEG feed, system status, FPS, latency and track counts, with source input and start/stop controls.

The [shared contracts](contracts/README.md) define decisions and reasons, warning identity/sequence/timestamps/expiry and camera/junction identifiers, and track/observation fields. The event store is generic and does not enforce those domain schemas. No authentication is implemented: bind to loopback for local development and do not expose the API to untrusted networks.

## Setup and verification

Follow the [README local development](../README.md#local-development) instructions. As tested on Windows: Python 3.12.10, Node 24.18.0, npm 11.16.0, FastAPI 0.141.1, Uvicorn 0.52.2, pytest 8.4.2, Ruff 0.16.2, HTTPX 0.28.1, React/React DOM 19.3.1, Vite 6.4.6, Vitest 5.1.2, TypeScript 5.8.3 and ESLint 9.39.5. Backend now also requires `opencv-python` and `ultralytics` (which pulls `torch`). The YOLOv8n weights (`yolov8n.pt`) are downloaded automatically on first run and are git-ignored. CI uses Python 3.12 and Node 22; installing torch in CI takes ~90 seconds.

Verified after Issue #3: backend lint and 7 tests (ruff clean, pytest), frontend lint and 3 tests (eslint clean, vitest, production build). Live end-to-end: health, vision start/stop with synthetic MP4, MJPEG stream returns valid JPEG, status transitions unavailable → monitor with measured FPS and latency. Measured on demo laptop (CPU-only, YOLOv8n): steady-state avg latency 29 ms (budget 250 ms), steady-state FPS 35, first-frame warmup ~2.5 s. No real-traffic detections were measured on synthetic rectangles; real footage is required for detection validation. Live tests do not establish safety or cellular performance.

## Remaining integration work

- Calibration, prediction, warning delivery, operator workflow and cellular measurement are not implemented. The vision pipeline produces pixel-space observations only; pixel bounding boxes are not metres (calibration is Issue #4).
- The vision session is a single-source singleton; multi-camera fusion and session identity management are future work (P2).
- Agree tracking session identity, calibrated coordinates, lane geometry, stale thresholds, warning delivery/ACK and clock semantics with the owners of the affected issues. Existing contracts are proposals for review, not runtime validation.
- Maintain the README safety rules: one amber caution, no turn permission, visible unavailable states, immediate caution, expiry and stale-message rejection. Do not infer clearance from missing data or present synthetic footage as quantitative ground truth.
- For the next task, inspect the current board and dependency state rather than assuming availability from this handoff. Do not claim an issue owned by another agent.
