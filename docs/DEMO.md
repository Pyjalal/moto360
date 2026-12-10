# Demo run-of-show

A 2-minute live demo on a laptop, with an optional iPad as the roadside sign and a phone as the helmet relay. Everything on screen is computed live; the vehicles are simulated and labelled **synthetic**.

## Start the synthetic fallback

After installation, use the Windows launcher described below. Open `/live-demo` at the printed laptop URL, then pair a display in the Live Demo controls. Use this when no calibrated camera footage is available.

If an MP4 is still open, select a scenario and choose **Stop camera and start scenario**. For a live RTSP camera, stop the source in **Live Intelligence** first.

For an isolated rehearsal, set `$env:MOTO360_DB = Join-Path $env:TEMP 'moto360-rehearsal.sqlite3'` before starting. Leave the existing database intact.

### iPad as the roadside sign (optional)

Use the guarded Windows launcher below. Put the iPad on a trusted private demo Wi-Fi or hotspot with the laptop. Find the laptop’s address with `ipconfig`, pair a named display on the laptop, enter the laptop address in the pairing controls, and copy the issued display URL. Keep the URL private. Only the paired display surface is accessible remotely in the guarded launcher.

Same-hotspot LAN is **not** cellular proof. Say so. The Connectivity page records the mode as `local`.

### Phone as the helmet relay (optional)

The existing `/companion/` app remains available on the laptop for operational warning integration. Its operational feed excludes synthetic and recorded demonstration warnings. Physical helmet and phone testing requires separate hardware and connectivity.

## Script

| Step | Do | Say | If it fails |
|---|---|---|---|
| 1 | Live Demo, press **V01 Normal traffic** | "A car goes straight past. The engine stays on monitoring. No false alert." | Press it again; each run uses new speeds |
| 2 | Press **V02 Dangerous turn** | "Now the car turns across the rider. Watch the decision: caution, then conflict, with its reasons. Lead time about three seconds." | Refresh the page; check the status pill says ONLINE |
| 3 | Point at the iPad or the mirror panel | "The same decision lights the roadside sign for the driver and the helmet for the rider. One amber message. Never a green light." | Use the mirror panel on the laptop |
| 4 | Drag **Car crosses** to 1.5 s after, press V02 | "Nothing is scripted. Change the timing and the engine recalculates." | Skip |
| 5 | Press **V03 Car waits** | "A car waiting in the pocket still gets a caution. We prefer a cautious warning to a missed one." | Skip |
| 6 | Open **Connectivity** | "Every warning is logged from creation to the display's acknowledgement. This is loopback or LAN, not 5G; the cellular hop is still to be measured." | Show Insights instead |
| 7 | Open **Operator Workflow** | "The conflict opened an incident for review. The operator classifies it; the warning never waits for them." | Skip |
| 8 | Open **Safety Lab**, then **Insights** | "The same engine replays scenes and compares interventions; Insights compares three models on a frozen holdout." | Use the deck slide |
| 9 | Press **Stop** in Live Demo | "With no data, the system says unavailable. It never says safe." | |

## What is and is not real

- **Real:** the prediction engine, warning store with expiry, display acknowledgement, latency log, incident workflow, and the UI. All run live.
- **Simulated:** the vehicles. Positions come from a physics model with detection noise and missed frames.
- **Separate checks:** success with the synthetic runner does not establish that a particular camera clip yields a conflict, or verify 5G or physical helmet hardware.

Do not say the system has prevented a crash, that it is validated, or that it is a world first.

## Windows camera walkthrough

```powershell
python -m pip install -r backend/requirements-dev.txt
npm --prefix frontend ci
.\scripts\start-demo.ps1 -Port 8010
```

Stop the previous backend in its terminal with Ctrl+C if it holds the desired port. Using 8010 keeps the demo separate from an old process on 8000. For an authorised tablet on a trusted LAN, append `-DisplayLan`. The page and API share one origin. Stop this application with Ctrl+C before rebuilding or switching checkouts. YOLO weights may need to load on the first run.

1. Put an authorised MP4 in `data/` or use **Browse MP4** on the laptop. Do not commit it.
2. In **Sites**, load or define the junction, inspect a camera still, and save the actual calibration and conflict geometry for that camera ID.
3. In **Live Intelligence**, select the clip, enter the same camera ID, select **Demonstration MP4**, and press **Start**. It loops by default. Inspect the solid measured trails, dashed predictions and orange conflict zone. An uncalibrated clip remains viewable while prediction is unavailable.
4. Open **Show Roadside Display**. Name and pair the display. The preview and issued standalone link read the same warning state. The standalone browser can ACK; the preview cannot. If the predictor never issues a caution or conflict for this clip, describe that outcome and use the labelled synthetic Live Demo as the demonstration fallback.
5. Pause, seek, resume and stop. A previous segment's warning cannot survive a pause or seek. Continue with Replay, Intervention Lab and Insights using the guided challenge.

Same-hotspot LAN and browser render ACKs are software evidence. They do not establish cellular delivery or validation on a physical display or helmet.
