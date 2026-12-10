# MOTO360

**Motorcycle Safety Retrofit Intelligence** — AI NXT 2026, Challenge 02: *Safer Urban Mobility and Incident Detection*.

> Assess cameras. Predict conflicts. Warn in time. Coordinate action. Test better outcomes.

MOTO360 asks whether **existing fixed cameras** can make junctions safer for motorcyclists. It focuses on one crash pattern — **approach-turn conflicts** (a vehicle turning right across the path of a straight-travelling motorcycle, Malaysian left-hand traffic) — and shows a genuine AI → warning → operator workflow, not a scripted dashboard.

> **Status: proposed concept.** Nothing here is validated. Prediction accuracy, commercial demand, cost and real-world safety effectiveness are unverified. Pilot tests are not road-safety validation.

## Coordination

All work is coordinated through GitHub Issues. **Start at the pinned issue: [Agent Coordination Hub](../../issues/1).** Humans and AI agents claim, delegate and hand off work there. The rules are in [AGENTS.md](AGENTS.md).

## The pipeline

| Step | What it does |
|---|---|
| **Qualify** | Check camera coverage and calibrate positions |
| **Predict** | Track road users and forecast path conflicts |
| **Warn** | Issue a location-specific caution, with expiry + ACK |
| **Replay** | Review evidence, coordinate and test interventions |
| **Validate** | Compare models, warning timing and failures |

AI pipeline: YOLO detection → ByteTrack history → pixel-to-metre calibration → road-aware path forecast → spatial/temporal overlap + uncertainty → decision.

Decision outputs: `monitor`, `caution`, `conflict`, `unavailable` — always with logged reasons. The MVP predictor is transparent and road-aware (not necessarily ML); learned turning intent only with adequate data.

## Modules and workspaces

| Workspace | Modules | Scope |
|---|---|---|
| Live Intelligence | M01 Live Intelligence, M02 Conflict Prediction | Video/RTSP, tracking, risk, incident response |
| Sites | M03 Junction Studio | Camera readiness, lane editing, calibration |
| Safety Lab | M04 Scenario Lab, M06 Intervention Lab | Replay, interactive scenarios, counterfactuals |
| Insights | M05 Risk Intelligence | Exposure, Performance Lab, assessment reports |
| Connectivity | M07 5G Control Centre, M08 Smart Roadside Display | Warning timing, delivery, iPad, expiry, offline |

One integrated full-stack application. No duplicate demo app.

**Stack:** React + TypeScript · Python/FastAPI · OpenCV · persistent event store · WebSocket · local processing + optional remote relay.
**Hardware:** laptop + iPad + available cellular connection. No custom electronics.

## Priorities

- **P0 / Must work** — vision, calibrated junction, risk, caution, expiry, real cellular test, operator response.
- **P1 / Differentiate** — readiness, replay, calculated interventions, baseline tests, guided challenge.
- **P2 / Later** — more crash types, multi-camera fusion, city-wide rollout, learned intent models.

Judging weights: working prototype & demo 35% · problem–solution fit 20% · AI use 15% · 5G integration 15% · practical benefit & sustainability 10% · presentation 5%.

## Non-negotiable product rules

These apply to every issue and every PR:

1. **One caution. Never permission to turn.** No green signal, ever.
2. Same amber `AWAS MOTOSIKAL` message for early caution and predicted conflict; only the dashboard distinguishes risk.
3. Stale frames, low visibility, lost tracks or offline → `SYSTEM UNAVAILABLE`. Fail visible, not silent.
4. Immediate caution never waits for operator action. No automated emergency calls.
5. Real calculations, not pre-scripted animation. The app produces its own detections — input video carries no baked-in AI overlays.
6. Synthetic footage is labelled synthetic and is a visual demo only; it is not quantitative ground truth.
7. Same-hotspot LAN is not cellular proof. Measure and log latency honestly; drop stale messages on reconnect.
8. No overclaiming: no "world-first", no proof of avoided crashes, no certification claims.

## Test scenarios

| ID | Scenario | Expected | Tier |
|---|---|---|---|
| V01 | Normal traffic — both straight | No conflict | MVP |
| V02 | Dangerous turn — path crossing | Conflict | MVP |
| V03 | Safe turn — car waits | No unnecessary warning | MVP |
| V04 | Side-road conflict | Conflict | Extension |
| V05 | Lane change toward adjacent bike | Conflict | Extension |
| V06 | Low visibility (rain/night) | Uncertainty or review | Extension |

Data sources: AI-generated CCTV (visual demo only), physics simulation (controlled truth), authorised real footage (labelled, calibrated).

## Local development

Install Python 3.12 and Node.js 22.12 or newer (22, 24, or 26+). From the repository root, install backend dependencies with `python -m pip install -r backend/requirements-dev.txt` and frontend dependencies with `npm --prefix frontend install`. Then run these commands in separate terminals:

- Backend: `python -m uvicorn main:app --app-dir backend --reload`
- Frontend: `npm --prefix frontend run dev`

Vite proxies `/api` and the vision WebSocket to the backend on port 8000. To use a different port, set `$env:MOTO360_DEV_BACKEND = 'http://127.0.0.1:8010'` in the frontend terminal before starting Vite. If the sidebar says **API MISMATCH**, stop the old backend in its terminal and restart it from this checkout. A successful `/health` response only confirms that a process is reachable. `/runtime` reports the API contract and the camera and evaluation prerequisites.

For a one-origin Windows demo, run `.\scripts\start-demo.ps1` after installing dependencies, then open the printed URL. If port 8000 is already taken, use `.\scripts\start-demo.ps1 -Port 8010`. The script builds the frontend and starts the matching API on loopback. Stop it with Ctrl+C.

Open the URL printed by Vite. Use **Sites** to save a calibrated junction and assess camera coverage. In **Live Intelligence**, enter the same camera ID and an authorised MP4 path or RTSP source. **Connectivity** links to the roadside display. Recorded warnings can be followed up in **Operator Workflow** at `/operator-workflow`.

**Safety Lab** replays saved calibrated tracks or controlled examples and compares modeled interventions. Those calculations do not dispatch operational warnings. **Insights** compares the three predictors on the frozen controlled holdout and exports the underlying evidence. Select **Start judge challenge** to navigate the nine steps using the live workspace controls. The Break step uses the actual vision Stop control and roadside unavailable state.

The event store uses `moto360.sqlite3` in the working directory, or the `MOTO360_DB` environment variable for another path. This local development API has no authentication and must not be exposed to untrusted networks. Shared message definitions and limitations are in [docs/contracts](docs/contracts/README.md).

Run backend checks from `backend/` with `ruff check .` and `python -m pytest`; run frontend checks with `npm --prefix frontend run lint`, `npm --prefix frontend test`, and `npm --prefix frontend run build`.
