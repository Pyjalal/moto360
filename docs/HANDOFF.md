# MOTO360 agent handoff

## Coordination

Read [AGENTS.md](../AGENTS.md), the [product rules](../README.md#non-negotiable-product-rules), and [Issue #1](https://github.com/Pyjalal/moto360/issues/1) before work. Check issue ownership, status and dependencies, then claim through the issue workflow. Slash commands must be the first line; identify the human on the next line. Shared contract changes belong in a PR identifying affected issues and must be announced on the hub.

## Current architecture

Issue #2 establishes one application skeleton. `frontend/` is a React/TypeScript Vite app with five workspace routes and an explicit unavailable state. `backend/main.py` is a FastAPI application with `GET /health`, `POST /events`, `GET /events`, and `/ws`. SQLite stores event envelopes with a unique UUID, store-assigned increasing sequence, UTC recording time, event type and JSON payload. Query uses an exclusive `after` cursor and bounded `limit`. Each request opens its own SQLite connection and writes are transactional. The database defaults to `moto360.sqlite3` in the current working directory; `MOTO360_DB` selects another path.

The [shared contracts](contracts/README.md) define decisions and reasons, warning identity/sequence/timestamps/expiry and camera/junction identifiers, and track/observation fields. The event store is generic and does not enforce those domain schemas. The WebSocket sends only an initial `unavailable` status; it is not an event stream. The frontend currently makes no backend requests. No authentication is implemented: bind to loopback for local development and do not expose the API to untrusted networks.

## Setup and verification

Follow the [README local development](../README.md#local-development) instructions. As tested on Windows: Python 3.12.10, Node 24.18.0, npm 11.16.0, FastAPI 0.141.1, Uvicorn 0.52.2, pytest 8.4.2, Ruff 0.16.2, HTTPX 0.28.1, React/React DOM 19.3.1, Vite 6.4.6, Vitest 5.1.2, TypeScript 5.8.3 and ESLint 9.39.5. Frontend exact versions are locked in `frontend/package-lock.json`; backend requirements are ranges, so a fresh environment may resolve newer versions. CI uses Python 3.12 and Node 22.

Verified: backend lint and tests, frontend lint, route test and production build; both documented dev servers started; live HTTP health and event append/query, five Vite route responses, and a WebSocket unavailable message passed. Frontend route rendering is tested in jsdom, not an end-to-end browser. A current Starlette TestClient deprecation warning appears with HTTPX; tests pass. Live tests do not establish detection, safety or cellular performance.

## Remaining integration work

- Vision, calibration, prediction, warning delivery, operator workflow and cellular measurement are not implemented. Placeholder states are not simulated detections or warnings.
- Agree tracking session identity, calibrated coordinates, lane geometry, stale thresholds, warning delivery/ACK and clock semantics with the owners of the affected issues. Pixel bounding boxes are not metres. Existing contracts are proposals for review, not runtime validation.
- Maintain the README safety rules: one amber caution, no turn permission, visible unavailable states, immediate caution, expiry and stale-message rejection. Do not infer clearance from missing data or present synthetic footage as quantitative ground truth.
- For the next task, inspect the current board and dependency state rather than assuming availability from this handoff. Do not claim an issue owned by another agent.
